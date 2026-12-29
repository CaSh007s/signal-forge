import os
from collections.abc import AsyncIterator
from contextlib import AsyncExitStack, asynccontextmanager
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.concurrency import run_in_threadpool
from fastapi.middleware.cors import CORSMiddleware
from redis import asyncio as aioredis
from fastapi_limiter import FastAPILimiter
from app import models
from app.db import engine
from app.services.cache import CacheService
from app.api import endpoints, auth, reports, user_keys

# Load Env Vars
load_dotenv()

# Lifespan event to handle startup and shutdown tasks
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    async with AsyncExitStack() as resources:
        resources.push_async_callback(run_in_threadpool, CacheService.close)
        models.Base.metadata.create_all(bind=engine)
        print("✅ Database Tables Verified")

        redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
        try:
            redis = aioredis.from_url(redis_url, encoding="utf-8", decode_responses=True)
            resources.push_async_callback(redis.aclose)
            await FastAPILimiter.init(redis)
            print("✅ Redis Rate Limiter Initialized")
        except Exception:
            print("⚠️ Redis rate limiter initialization failed")

        yield

app = FastAPI(title="SignalForge API", version="0.1.0", lifespan=lifespan)

# CORS Settings
origins = [
    "http://localhost:3000",                      # For local development
    "https://signalforge-oo7s.vercel.app",          
]

# CORS Middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Connect Routes
app.include_router(auth.router, prefix="/api/auth", tags=["auth"])
app.include_router(user_keys.router, prefix="/api/user", tags=["user"])
app.include_router(endpoints.router, prefix="/api", tags=["agent"])
app.include_router(reports.router, prefix="/api/reports", tags=["reports"])

@app.get("/health")
async def health_check():
    return {"status": "ok", "service": "SignalForge Agent"}

@app.get("/")
def read_root():
    return {"status": "SignalForge Backend Running"}
