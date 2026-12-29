"""Exercise the application's security boundaries with isolated credentials and services."""

import asyncio
import os
import secrets
import time
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import AsyncMock, Mock, patch

import jwt
from fastapi.testclient import TestClient


class SecurityTests(TestCase):
    def setUp(self) -> None:
        self.enterContext(patch.dict(os.environ, {
            "DATABASE_URL": "sqlite:///:memory:",
            "TAVILY_API_KEY": "fixture",
        }, clear=True))
        self.enterContext(patch("dotenv.load_dotenv", return_value=False))
        self.enterContext(patch("socket.socket.connect", side_effect=AssertionError("Unexpected network")))
        self.enterContext(patch("redis.from_url"))
        from app import main

        self.main = main
        self.client = TestClient(main.app)
        self.addCleanup(self.client.close)
        self.db = Mock()
        self.enterContext(patch.dict(main.app.dependency_overrides, {
            main.auth.get_db: lambda: self.db,
        }))

    def test_password_routes_require_signing_key_before_writes(self) -> None:
        auth = self.main.auth
        account = {"email": "fixture@example.invalid", "password": "fixture"}
        form = {"username": account["email"], "password": account["password"]}
        with patch.object(auth, "SECRET_KEY", " "):
            self.assertEqual(self.client.post("/api/auth/register", json=account).status_code, 503)
            self.assertEqual(self.client.post("/api/auth/token", data=form).status_code, 503)
            self.db.query.assert_not_called()
            self.db.commit.assert_not_called()
        with patch.object(auth, "SECRET_KEY", secrets.token_urlsafe(32)):
            lookup = self.db.query.return_value.filter.return_value.first
            lookup.return_value = None
            registered = self.client.post("/api/auth/register", json=account)
            self.assertEqual(registered.status_code, 200)
            user = self.db.add.call_args.args[0]
            lookup.return_value = user
            logged_in = self.client.post("/api/auth/token", data=form)
            self.assertEqual(logged_in.status_code, 200)
            self.assertEqual(logged_in.json()["token_type"], "bearer")
            user.hashed_password = "oauth_managed"
            self.assertEqual(self.client.post("/api/auth/token", data=form).status_code, 400)

    def test_admin_key_requires_full_address(self) -> None:
        from app.services import gemini_resolver as resolver

        self.enterContext(patch.object(resolver, "ADMIN_EMAIL", "other@example.invalid, Fixture@gmail.com, bare"))
        self.enterContext(patch.object(resolver, "SERVER_GOOGLE_API_KEY", "fixture-key"))
        self.enterContext(patch.object(resolver, "get_user_gemini_key", return_value=None))
        user = SimpleNamespace(email="fixture@gmail.com", supabase_uid="fixture")
        self.assertEqual(resolver.resolve_gemini_key(user), "fixture-key")
        for address in ("fixture@example.invalid", "bare@example.invalid", "bare"):
            user.email = address
            self.assertIsNone(resolver.resolve_gemini_key(user))

    def test_report_authentication_boundary(self) -> None:
        from app import auth_utils

        secret = secrets.token_urlsafe(32)
        self.enterContext(patch.object(auth_utils, "SECRET_KEY", secret))
        claims = {"aud": "authenticated", "email": "fixture@example.invalid",
                  "sub": "fixture", "exp": int(time.time()) + 300}
        self.assertEqual(self.client.get("/api/reports").status_code, 401)
        for changes in ({"aud": "other"}, {"exp": 1}, {"email": ""}):
            token = jwt.encode({**claims, **changes}, secret, algorithm="HS256")
            response = self.client.get("/api/reports", headers={"Authorization": f"Bearer {token}"})
            self.assertEqual(response.status_code, 401)
        self.db.query.assert_not_called()
        self.db.query.return_value.filter.return_value.first.return_value = SimpleNamespace(id=1)
        self.db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []
        token = jwt.encode(claims, secret, algorithm="HS256")
        response = self.client.get("/api/reports", headers={"Authorization": f"Bearer {token}"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), [])

    def test_key_storage_uses_authenticated_owner_and_private_responses(self) -> None:
        from cryptography.fernet import Fernet
        from app.api import user_keys
        from app.services import encryption, gemini_resolver, supabase_client

        user = SimpleNamespace(supabase_uid="fixture", email="fixture@example.invalid")
        self.main.app.dependency_overrides[user_keys.get_current_user] = lambda: user
        self.enterContext(patch.object(gemini_resolver, "ADMIN_EMAIL", None))
        self.enterContext(patch.object(encryption, "_fernet", Fernet(Fernet.generate_key())))
        admin = self.enterContext(patch.object(supabase_client, "get_supabase")).return_value.auth.admin
        path = "/api/user/gemini-key"
        marker = secrets.token_urlsafe(24)
        saved = self.client.post(path, json={"api_key": marker})
        self.assertEqual(saved.status_code, 200)
        self.assertEqual(saved.json(), {"status": "success"})
        owner, changes = admin.update_user_by_id.call_args.args
        self.assertEqual(owner, user.supabase_uid)
        encrypted = changes["user_metadata"]["encrypted_gemini_key"]
        self.assertNotEqual(encrypted, marker)
        self.assertEqual(encryption.decrypt_key(encrypted), marker)
        admin.get_user_by_id.return_value = SimpleNamespace(user=SimpleNamespace(**changes))
        self.assertEqual(self.client.get(path + "/status").json(), {"hasKey": True})
        admin.get_user_by_id.assert_called_once_with(user.supabase_uid)
        self.assertEqual(self.client.delete(path).json(), {"status": "deleted"})
        admin.update_user_by_id.assert_called_with(user.supabase_uid, {
            "user_metadata": {"encrypted_gemini_key": None},
        })

    def test_redis_startup_does_not_log_credentials(self) -> None:
        async def startup() -> None:
            async with self.main.lifespan(self.main.app):
                return

        url = "redis://fixture:synthetic-marker@cache.invalid:6379"
        self.enterContext(patch.dict(os.environ, {"REDIS_URL": url}))
        self.enterContext(patch.object(self.main.models.Base.metadata, "create_all"))
        self.enterContext(patch.object(self.main.aioredis, "from_url", return_value=AsyncMock()))
        for error in (None, RuntimeError(url)):
            output = StringIO()
            with patch.object(self.main.FastAPILimiter, "init", side_effect=error) as init:
                with redirect_stdout(output), redirect_stderr(output):
                    asyncio.run(startup())
                init.assert_awaited_once()
            self.assertIn("Redis", output.getvalue())
            self.assertNotIn("synthetic-marker", output.getvalue())
            self.assertNotIn("cache.invalid", output.getvalue())

    def test_interrupted_lifespan_closes_both_redis_clients(self) -> None:
        from app.services import cache

        async def interrupted() -> None:
            async with self.main.lifespan(self.main.app):
                raise RuntimeError("fixture interruption")

        sync_client = self.enterContext(patch.object(cache, "r"))
        async_client = AsyncMock()
        self.enterContext(patch.object(self.main.models.Base.metadata, "create_all"))
        self.enterContext(patch.object(self.main.aioredis, "from_url", return_value=async_client))
        self.enterContext(patch.object(self.main.FastAPILimiter, "init", side_effect=RuntimeError("fixture")))
        with self.assertRaisesRegex(RuntimeError, "fixture interruption"):
            asyncio.run(interrupted())
        async_client.aclose.assert_awaited_once()
        sync_client.close.assert_called_once()

    def test_news_client_closes_on_success_and_fallback(self) -> None:
        from app.agent import tools

        client = self.enterContext(patch.object(tools, "TavilyClient")).return_value
        fallback = self.enterContext(patch.object(tools, "ddg_tool"))
        client.search.side_effect = [
            {"results": [{"content": "one"}, {"content": "two"}]},
            TimeoutError("fixture"),
        ]
        fallback.invoke.return_value = "alternate"
        self.assertEqual(tools.search_market_news.invoke({"query": "IBM"}), "one\ntwo")
        client.search.assert_called_once_with(query="IBM", search_depth="advanced", max_results=3)
        fallback.invoke.assert_not_called()
        self.assertEqual(tools.search_market_news.invoke({"query": "IBM"}), "alternate")
        fallback.invoke.assert_called_once_with("IBM")
        self.assertEqual(client.close.call_count, 2)

    def test_cors_preflight(self) -> None:
        for origin in self.main.origins + ["https://unlisted.invalid"]:
            response = self.client.options("/api/reports", headers={
                "Origin": origin,
                "Access-Control-Request-Method": "GET",
                "Access-Control-Request-Headers": "authorization",
            })
            if origin in self.main.origins:
                self.assertEqual(response.status_code, 200)
                self.assertEqual(response.headers["access-control-allow-origin"], origin)
            else:
                self.assertEqual(response.status_code, 400)
                self.assertNotIn("access-control-allow-origin", response.headers)

    def test_provider_errors_remain_private(self) -> None:
        from app.agent import tools
        from app.services import finance, supabase_client

        marker = "synthetic-provider-marker"
        output = StringIO()
        self.enterContext(patch.dict(os.environ, {"ALPACA_API_KEY": marker, "ALPACA_SECRET_KEY": marker}))
        client = self.enterContext(patch.object(supabase_client, "get_supabase")).return_value
        client.auth.admin.get_user_by_id.side_effect = RuntimeError(marker)
        client.auth.admin.update_user_by_id.side_effect = RuntimeError(marker)
        with redirect_stdout(output), redirect_stderr(output):
            self.assertIsNone(supabase_client.get_user_gemini_key("fixture"))
            with self.assertRaises(ValueError) as failure:
                supabase_client.set_user_gemini_key("fixture", marker)
            self.assertNotIn(marker, str(failure.exception))
            self.assertFalse(supabase_client.delete_user_gemini_key("fixture"))
            with patch("requests.get", side_effect=[
                SimpleNamespace(status_code=500, text=marker), RuntimeError(marker),
                SimpleNamespace(status_code=500, text=marker),
            ]) as request:
                for _ in range(2):
                    result = tools.fetch_stock_data.invoke({"ticker": "IBM"})
                    self.assertIn("error", result)
                    self.assertNotIn(marker, str(result))
                self.assertIsNone(finance.get_stock_history("IBM", "USD"))
                self.assertEqual(request.call_count, 3)
                for call in request.call_args_list:
                    connect, read = call.kwargs["timeout"]
                    self.assertGreater(connect, 0)
                    self.assertGreater(read, 0)
        self.assertNotIn(marker, output.getvalue())
