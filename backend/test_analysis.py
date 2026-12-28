"""Exercise the analysis routes without provider, database or Redis access."""

import os
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, Mock, patch

from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.services.analysis import parse_report


class ReportParsingTests(TestCase):
    def test_text_blocks_and_zero_score(self) -> None:
        blocks = [
            {"type": "text", "text": '```json\n{"score":0,'},
            '"markdown":"First line\nSecond line"}\n```',
        ]
        self.assertEqual(parse_report(blocks), ("First line\nSecond line", 0))

    def test_sentiment_and_markdown_fallbacks(self) -> None:
        for invalid in ("-2", "101", "true", "null", '"unknown"', "1.5"):
            with self.subTest(score=invalid):
                self.assertEqual(parse_report('{"score":' + invalid + ',"markdown":"Memo"}'), ("Memo", 50))
        self.assertEqual(parse_report('{"score":"100","markdown":"Memo"}'), ("Memo", 100))
        self.assertEqual(parse_report("## Plain memo"), ("## Plain memo", 50))
        self.assertEqual(parse_report('{"score":12,"markdown":"The "bear" case"}'), ('The "bear" case', 12))


class AnalysisTests(TestCase):
    def setUp(self) -> None:
        self.enterContext(patch.dict(os.environ, {
            "DATABASE_URL": "sqlite:///:memory:",
            "TAVILY_API_KEY": "fixture-only",
        }, clear=True))
        self.enterContext(patch("dotenv.load_dotenv", return_value=False))
        self.enterContext(patch("redis.from_url"))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("Unexpected network access")))
        from app.api import endpoints, user_keys
        from app.services import supabase_client

        self.db = Mock()
        self.saved = SimpleNamespace(id=12, report_content="Previous report")
        self.db.query.return_value.filter.return_value.first.return_value = self.saved
        user = SimpleNamespace(id=1, supabase_uid="fixture", email="test@example.invalid", global_currency="EUR")
        app = FastAPI()
        app.include_router(endpoints.router, prefix="/api")
        app.include_router(user_keys.router, prefix="/api/user")
        app.dependency_overrides[endpoints.get_db] = lambda: self.db
        app.dependency_overrides[endpoints.get_current_user] = lambda: user
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.key = self.enterContext(patch.object(endpoints, "resolve_gemini_key", return_value="personal"))
        self.delete_key = self.enterContext(patch.object(supabase_client, "delete_user_gemini_key"))
        self.purge_key = self.enterContext(patch.object(user_keys, "delete_user_gemini_key"))
        self.ticker = self.enterContext(patch.object(endpoints, "ChatGoogleGenerativeAI")).return_value.invoke
        self.ticker.return_value.content = [{"type": "text", "text": " m&m.ns "}]
        self.cache = self.enterContext(patch.object(endpoints, "CacheService"))
        self.enterContext(patch.object(endpoints, "pending_analysis"))
        self.cache.get.return_value = None
        self.cache.get_daily_usage.return_value = 3
        self.history = self.enterContext(patch.object(endpoints, "get_stock_history", return_value=None))
        self.agent = self.enterContext(patch.object(endpoints.agent_app, "ainvoke", new_callable=AsyncMock))
        self.agent.return_value = {"messages": [SimpleNamespace(content='{"score":0,"markdown":"Memo"}')]}

    def test_validation_precedes_provider_calls(self) -> None:
        for body, status in (({}, 422), ({"query": None}, 422), ({"query": "  "}, 400)):
            self.assertEqual(self.client.post("/api/analyze", json=body).status_code, status)
        self.key.assert_not_called()
        self.key.return_value = None
        self.assertEqual(self.client.post("/api/analyze", json={"query": "IBM"}).status_code, 428)
        self.ticker.assert_not_called()

    def test_invalid_company_and_provider_errors(self) -> None:
        for ticker, status in (("INVALID", 400), ("", 500), ("Try IBM", 500)):
            self.ticker.return_value.content = ticker
            self.assertEqual(self.client.post("/api/analyze", json={"query": "IBM"}).status_code, status)
        for error, status in ((TimeoutError("private"), 500), (ValueError("API_KEY_INVALID"), 428),
                              (RuntimeError("RESOURCE_EXHAUSTED"), 429)):
            self.ticker.side_effect = error
            response = self.client.post("/api/analyze", json={"query": "IBM"})
            self.assertEqual(response.status_code, status)
            self.assertNotIn("private", response.text)
        self.agent.assert_not_awaited()
        self.delete_key.assert_not_called()

    def test_byok_generation_and_regeneration(self) -> None:
        for force in (False, True):
            self.cache.get.reset_mock()
            response = self.client.post("/api/analyze", json={"query": "  Mahindra  ", "force_regenerate": force})
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["sentiment_score"], 0)
            self.assertEqual(response.json()["id"], 12)
            self.assertEqual(self.cache.get.call_count, int(not force))
            self.assertIn("'Mahindra'", self.ticker.call_args.args[0])
            self.history.assert_called_with("M&M.NS", "EUR")
        self.cache.get_daily_usage.assert_not_called()
        self.cache.increment_daily_usage.assert_not_called()
        self.assertEqual(self.saved.report_content, "Memo")

    def test_failed_regeneration_keeps_previous_report(self) -> None:
        for content in ("", None, [], "{}", '{"markdown":""}', '{"markdown":null}', '{"score":50', "[]"):
            self.agent.return_value = {"messages": [SimpleNamespace(content=content)]}
            response = self.client.post("/api/analyze", json={"query": "IBM", "force_regenerate": True})
            self.assertEqual(response.status_code, 500)
        self.db.commit.assert_not_called()
        self.cache.set.assert_not_called()
        self.assertEqual(self.saved.report_content, "Previous report")

    def test_unrelated_error_does_not_invalidate_key(self) -> None:
        self.db.commit.side_effect = RuntimeError("private database quota exceeded")
        response = self.client.post("/api/analyze", json={"query": "IBM"})
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("private", response.text)
        self.delete_key.assert_not_called()
        self.cache.set.assert_not_called()

    def test_rejected_key_and_failed_purge(self) -> None:
        response = self.client.post("/api/user/gemini-key", json={"api_key": " "})
        self.assertEqual(response.status_code, 400)
        self.purge_key.return_value = False
        self.assertEqual(self.client.delete("/api/user/purge").status_code, 500)
        self.db.query.assert_not_called()
        self.db.commit.assert_not_called()

    def test_fx_failure_preserves_price_and_currency(self) -> None:
        from app.services import finance

        chart = {"currency": "USD", "history": [{"date": "2026-01-02", "price": 10}]}
        with patch.object(finance.CacheService, "get", return_value=None), patch("yfinance.Ticker") as ticker:
            ticker.return_value.history.return_value.empty = True
            self.assertEqual(finance.convert_chart_data(chart, "INR"), chart)
        with patch.object(finance, "get_conversion_rate", return_value=1.0):
            self.assertEqual(finance.convert_chart_data(chart, "EUR")["currency"], "EUR")
        with patch.object(finance, "get_conversion_rate", return_value=2.0):
            converted = finance.convert_chart_data(chart, "EUR")
            self.assertEqual(converted["history"][0]["price"], 20)
            self.assertEqual(chart["history"][0]["price"], 10)
