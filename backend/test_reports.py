"""Exercise mounted report routes with isolated SQL storage and an in-memory Redis double."""

import json
import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from threading import Event, get_ident
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, Mock, patch

from fastapi import Depends
from fastapi.testclient import TestClient
from redis.exceptions import ConnectionError as RedisUnavailable
from sqlalchemy import create_engine, event
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import StaticPool


class ReportTests(TestCase):
    def setUp(self) -> None:
        self.enterContext(patch.dict(os.environ, {
            "DATABASE_URL": "sqlite:///:memory:",
            "TAVILY_API_KEY": "fixture",
        }, clear=True))
        self.enterContext(patch("dotenv.load_dotenv", return_value=False))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("Unexpected network")))
        self.enterContext(patch("redis.from_url"))

        from app import models
        from app.api import endpoints, user_keys
        from app.db import get_db
        from app.main import app
        from app.services import cache

        engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(engine.dispose)
        models.Base.metadata.create_all(engine)
        self.sessions = sessionmaker(engine)
        with self.sessions.begin() as db:
            db.add_all(models.User(id=i, email=f"{i}@example.invalid") for i in (1, 2))

        def session() -> Iterator[Session]:
            with self.sessions() as db:
                yield db

        self.owner(1, "USD")
        self.enterContext(patch.dict(app.dependency_overrides, {
            get_db: session,
            endpoints.get_current_user: lambda: self.user,
        }))
        # Avoid the production lifespan, which creates tables and connects to Redis.
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.enterContext(patch.object(user_keys, "delete_user_gemini_key", return_value=True))
        self.enterContext(patch.object(endpoints, "resolve_gemini_key", return_value="fixture"))
        self.enterContext(patch.object(endpoints, "resolve_ticker", side_effect=lambda query, key: query))
        self.agent = self.enterContext(patch.object(endpoints.agent_app, "ainvoke", new_callable=AsyncMock))
        self.agent.return_value = {"messages": [SimpleNamespace(content="Original memo")]}
        self.enterContext(patch.object(endpoints, "get_stock_history", side_effect=self.history))
        self.enterContext(patch("app.services.finance.get_conversion_rate", return_value=2.0))
        self.entries: dict[str, str] = {}
        self.redis = Mock()
        self.redis.get.side_effect = self.entries.get
        self.redis.setex.side_effect = self.store
        self.redis.delete.side_effect = self.invalidate
        self.enterContext(patch.object(cache, "r", self.redis))

    def owner(self, user_id: int, currency: str) -> None:
        self.user = SimpleNamespace(id=user_id, email=f"{user_id}@example.invalid",
                                    global_currency=currency, supabase_uid=str(user_id))

    def store(self, key: str, ttl: int, data: str) -> None:
        self.assertEqual(ttl, 43200)
        self.entries[key] = data

    def invalidate(self, *keys: str) -> None:
        for key in keys:
            self.entries.pop(key, None)

    @staticmethod
    def history(ticker: str, currency: str, timeframe: str = "3M") -> dict:
        return {"symbol": ticker, "currency": currency, "history": [{"date": "2026-01-02", "price": 10}]}

    def analyze(self, ticker: str = "IBM", force: bool = False) -> dict:
        response = self.client.post("/api/analyze", json={"query": ticker, "force_regenerate": force})
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_analysis_keeps_provider_waits_off_loop_and_outside_transactions(self) -> None:
        from app.api import endpoints
        from app.db import get_db
        from app.models import User

        sessions: list[Session] = []
        provider_calls: list[tuple[int, bool]] = []
        transactions: list[int] = []
        loop_threads: list[int] = []

        def owner(db: Session = Depends(get_db)) -> User:
            sessions.append(db)
            return db.query(User).filter_by(id=1).one()

        def observe() -> None:
            provider_calls.append((get_ident(), sessions[-1].in_transaction()))

        def key(user: object) -> str:
            self.assertEqual(getattr(user, "email"), "1@example.invalid")
            observe()
            return "fixture"

        def ticker(query: str, api_key: str) -> str:
            observe()
            return query

        def history(symbol: str, currency: str) -> dict:
            observe()
            return self.history(symbol, currency)

        async def agent(state: dict) -> dict:
            loop_threads.append(get_ident())
            return {"messages": [SimpleNamespace(content="Memo")]}

        event.listen(self.sessions.kw["bind"], "begin", lambda conn: transactions.append(get_ident()))
        self.client.app.dependency_overrides[endpoints.get_current_user] = owner
        endpoints.resolve_gemini_key.side_effect = key
        endpoints.resolve_ticker.side_effect = ticker
        endpoints.get_stock_history.side_effect = history
        self.agent.side_effect = agent
        first = self.analyze()
        self.assertEqual(len(transactions), 3)
        self.assertEqual(len(provider_calls), 3)
        self.assertTrue(all(thread != loop_threads[0] for thread, _ in provider_calls))
        transactions.clear()
        self.assertEqual(self.analyze(), first)
        self.assertEqual(len(transactions), 2)
        self.assertEqual(len(provider_calls), 5)
        self.assertFalse(any(held for _, held in provider_calls))

    def test_archive_reuses_rate_only_within_request(self) -> None:
        from app.services import finance

        self.analyze("IBM")
        self.analyze("AMD")
        self.owner(1, "EUR")
        with patch.object(finance, "get_conversion_rate", side_effect=[2.0, 3.0]) as rate:
            for expected in (20, 30):
                reports = self.client.get("/api/reports").json()
                prices = [r["chart_data"]["history"][0]["price"] for r in reports]
                self.assertEqual(prices, [expected, expected])
            self.assertEqual(rate.call_count, 2)

    def test_same_ticker_isolated_by_owner_and_currency(self) -> None:
        self.entries["report:IBM"] = json.dumps({"id": 999, "report_content": "Legacy"})
        first = self.analyze()
        self.assertEqual(first["report_content"], "Original memo")
        self.assertEqual(self.analyze(), first)
        self.agent.assert_awaited_once()
        self.owner(2, "EUR")
        self.agent.return_value = {"messages": [SimpleNamespace(content="Second memo")]}
        second = self.analyze()
        self.assertNotEqual(first["id"], second["id"])
        self.assertEqual(second["chart_data"]["currency"], "EUR")
        self.assertEqual(second["report_content"], "Second memo")
        self.assertEqual(self.analyze(), second)
        for path in ("/api/reports", "/api/reports/"):
            self.assertEqual([r["id"] for r in self.client.get(path).json()], [second["id"]])
        path = f"/api/reports/{first['id']}"
        self.assertEqual(self.client.get(path).status_code, 404)
        self.assertEqual(self.client.get(path + "/chart").status_code, 404)
        self.assertEqual(self.client.delete(path).status_code, 404)
        self.owner(1, "USD")
        self.assertEqual(self.analyze(), first)
        self.assertEqual(self.agent.await_count, 2)
        self.assertIn("report:IBM", self.entries)
        self.assertNotIn("Original memo", str(self.entries))

    def test_read_only_conversion_and_regeneration(self) -> None:
        original = self.analyze()
        path = f"/api/reports/{original['id']}"
        self.owner(1, "EUR")
        with patch.object(Session, "commit", side_effect=AssertionError("GET attempted a commit")):
            detail = self.client.get(path).json()
            self.assertEqual(detail["chart_data"]["history"][0]["price"], 20)
            self.assertEqual(self.client.get("/api/reports").json(), [detail])
            self.assertEqual(self.client.get(path + "/chart?timeframe=1Y").json()["currency"], "EUR")
        self.owner(1, "USD")
        self.assertEqual(self.client.get(path).json()["chart_data"], original["chart_data"])
        self.owner(1, "EUR")
        changed = self.analyze()
        self.assertEqual(changed["chart_data"]["currency"], "EUR")
        self.assertEqual(changed["id"], original["id"])
        self.agent.return_value = {"messages": [SimpleNamespace(content="Regenerated memo")]}
        regenerated = self.analyze(force=True)
        self.assertEqual(regenerated["id"], original["id"])
        self.assertEqual(self.analyze(), regenerated)
        self.assertEqual(self.client.get(path).json()["report_content"], "Regenerated memo")
        self.assertEqual(self.agent.await_count, 3)

    def test_delete_and_purge_invalidate_only_current_owner(self) -> None:
        first = self.analyze()
        self.owner(2, "USD")
        second = self.analyze()
        self.analyze("AMD")
        deleted = self.client.delete(f"/api/reports/{second['id']}")
        self.assertEqual(deleted.status_code, 200)
        self.assertEqual(deleted.json(), {"status": "deleted", "id": second["id"]})
        self.assertEqual(len(self.entries), 2)
        self.analyze()
        self.assertEqual(len(self.entries), 3)
        self.assertEqual(self.client.delete("/api/user/purge").status_code, 200)
        self.assertEqual(len(self.entries), 1)
        self.assertEqual(self.client.get("/api/reports").json(), [])
        self.owner(1, "USD")
        self.assertEqual(self.analyze(), first)
        self.assertEqual(self.agent.await_count, 4)

    def test_stale_marker_and_redis_outage(self) -> None:
        original = self.analyze()
        self.redis.delete.side_effect = RedisUnavailable("fixture")
        self.assertEqual(self.client.delete("/api/user/purge").status_code, 200)
        self.assertEqual(len(self.entries), 1)
        self.agent.return_value = {"messages": [SimpleNamespace(content="New memo")]}
        self.redis.setex.side_effect = RedisUnavailable("fixture")
        fresh = self.analyze()
        self.assertNotEqual(fresh["report_content"], original["report_content"])
        self.assertEqual(self.client.get("/api/reports").json()[0]["report_content"], "New memo")
        self.analyze()
        self.assertEqual(self.agent.await_count, 3)
        self.redis.get.side_effect = RedisUnavailable("fixture")
        self.assertEqual(self.analyze(), fresh)
        self.assertEqual(self.agent.await_count, 4)

    def test_failed_commit_preserves_saved_report_and_marker(self) -> None:
        original = self.analyze()
        self.agent.return_value = {"messages": [SimpleNamespace(content="Uncommitted")]}
        commit = Session.commit
        failed = False

        def fail_report_commit(db: Session) -> None:
            nonlocal failed
            if self.agent.await_count == 2 and not failed:
                failed = True
                raise RuntimeError("fixture")
            commit(db)

        with patch.object(Session, "commit", fail_report_commit):
            response = self.client.post("/api/analyze", json={"query": "IBM", "force_regenerate": True})
        self.assertEqual(response.status_code, 500)
        self.assertTrue(failed)
        self.redis.setex.assert_called_once()
        self.assertEqual(self.analyze(), original)
        self.assertEqual(self.agent.await_count, 2)

    @contextmanager
    def paused_analysis(self, expected: int = 409, force: bool = True) -> Iterator[None]:
        from app.models import PendingAnalysis

        started, resume = Event(), Event()

        def delayed(state: dict) -> dict:
            started.set()
            if not resume.wait(10):
                raise TimeoutError("Test did not release agent")
            return {"messages": [SimpleNamespace(content="Late result")]}

        with ThreadPoolExecutor(max_workers=1) as worker:
            self.agent.side_effect = delayed
            late = worker.submit(self.client.post, "/api/analyze", json={
                "query": "IBM", "force_regenerate": force,
            })
            try:
                self.assertTrue(started.wait(10))
                self.agent.side_effect = None
                self.agent.return_value = {"messages": [SimpleNamespace(content="New result")]}
                yield
            finally:
                resume.set()
            self.assertEqual(late.result().status_code, expected)
        with self.sessions() as db:
            self.assertEqual(db.query(PendingAnalysis).count(), 0)

    def test_overlapping_regeneration(self) -> None:
        original = self.analyze()
        with self.paused_analysis():
            newer = self.analyze(force=True)
        self.assertEqual(newer["id"], original["id"])
        self.assertEqual(self.analyze(), newer)
        self.assertEqual(self.agent.await_count, 3)

    def test_failed_newer_generation_retains_previous_report(self) -> None:
        original = self.analyze()
        with self.paused_analysis():
            self.agent.side_effect = TimeoutError("fixture")
            response = self.client.post("/api/analyze", json={"query": "IBM", "force_regenerate": True})
            self.assertEqual(response.status_code, 500)
        self.assertEqual(self.analyze(), original)
        self.redis.setex.assert_called_once()

    def test_concurrent_misses_without_redis(self) -> None:
        self.redis.get.side_effect = self.redis.setex.side_effect = RedisUnavailable("fixture")
        with self.paused_analysis(force=False):
            newer = self.analyze()
        reports = self.client.get("/api/reports").json()
        self.assertEqual([report["id"] for report in reports], [newer["id"]])
        self.assertEqual(reports[0]["report_content"], "New result")

    def test_delete_and_empty_purge_cancel_pending_writes(self) -> None:
        original = self.analyze()
        with self.paused_analysis():
            self.assertEqual(self.client.delete(f"/api/reports/{original['id']}").status_code, 200)
        self.assertEqual(self.client.get("/api/reports").json(), [])
        self.assertEqual(self.entries, {})
        with self.paused_analysis(force=False):
            self.assertEqual(self.client.delete("/api/user/purge").status_code, 200)
        self.assertEqual(self.client.get("/api/reports").json(), [])
        self.assertEqual(self.entries, {})

    def test_unrelated_generations_and_hits_do_not_cancel(self) -> None:
        original = self.analyze()
        with self.paused_analysis(expected=200):
            self.assertEqual(self.analyze(), original)
            self.analyze("AMD", force=True)
            self.owner(2, "USD")
            self.analyze(force=True)
            self.owner(1, "USD")
        self.assertEqual(self.analyze()["report_content"], "Late result")
        self.assertEqual(self.agent.await_count, 4)

    def test_schema_and_collection_routes(self) -> None:
        schema = self.client.get("/openapi.json").json()
        self.assertIn("409", schema["paths"]["/api/analyze"]["post"]["responses"])
        path = schema["paths"]["/api/reports/{report_id}"]
        self.assertIn("200", path["delete"]["responses"])
        self.assertNotIn("204", path["delete"]["responses"])
        self.assertIn("application/json", path["delete"]["responses"]["200"]["content"])
        self.assertTrue(path["get"]["operationId"].startswith("get_report_"))
        for ticker in ("IBM", "AMD"):
            response = self.client.post("/api/reports/", json={
                "company_name": ticker, "report_content": "Manual", "owner_id": 2,
            })
            self.assertEqual(response.status_code, 200)
            self.assertEqual(response.json()["owner_id"], 1)
        self.assertEqual(len(self.client.get("/api/reports/?skip=1&limit=1").json()), 1)
        self.assertEqual(len(self.client.get("/api/reports").json()), 2)
