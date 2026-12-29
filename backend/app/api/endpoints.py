import hashlib
import json
import logging
import re
from fastapi import APIRouter, HTTPException, Depends
from fastapi.concurrency import run_in_threadpool
from sqlalchemy.orm import Session
from pydantic import BaseModel
from typing import Any, List, Dict, Literal, Optional
from app.agent.graph import app as agent_app
from app.services.finance import get_stock_history
from app.services.analysis import parse_report, response_text
from app.services.cache import CacheService, report_cache_key
from app.services import pending_analysis
from app import schemas, models
from app.db import get_db
from app.auth_utils import get_current_user
from app.services.finance import convert_chart_data
from app.services.gemini_resolver import KeyOwner, resolve_gemini_key
from langchain_google_genai import ChatGoogleGenerativeAI

logger = logging.getLogger(__name__)
router = APIRouter()

# --- Request Models ---
class QueryRequest(BaseModel):
    query: str
    force_regenerate: bool = False

class AnalysisResponse(BaseModel):
    id: Optional[int] = None
    company_name: str
    report_content: str
    chart_data: Optional[Dict[str, Any]] = None
    sentiment_score: Optional[int] = None

class ReportDeletion(BaseModel):
    status: Literal["deleted"]
    id: int


def analysis_marker(response: AnalysisResponse, currency: str) -> str:
    # Redis records freshness only. A stale marker cannot supply a deleted or replaced report.
    snapshot = json.dumps([currency, response.model_dump()], sort_keys=True)
    return hashlib.sha256(snapshot.encode()).hexdigest()


def saved_analysis(db: Session, owner_id: int, ticker: str) -> models.Report | None:
    return db.query(models.Report).filter(
        models.Report.owner_id == owner_id,
        models.Report.company_name == ticker,
    ).first()


def cached_analysis(
    db: Session, owner_id: int, ticker: str, currency: str
) -> AnalysisResponse | None:
    marker = CacheService.get(report_cache_key(owner_id, ticker))
    if not marker:
        return None
    saved = saved_analysis(db, owner_id, ticker)
    if not saved:
        return None
    response = AnalysisResponse.model_validate(saved, from_attributes=True)
    return response if marker == analysis_marker(response, currency) else None


def reports_for_currency(
    db: Session, reports: list[models.Report], currency: str
) -> list[schemas.ReportResponse]:
    responses = [schemas.ReportResponse.model_validate(report) for report in reports]
    # End the read transaction before a currency conversion can call a provider.
    db.rollback()
    rates: dict[tuple[str, str], float] = {}
    for response in responses:
        if response.chart_data:
            response.chart_data = convert_chart_data(response.chart_data, currency, rates)
    return responses


def provider_error(error: Exception) -> HTTPException:
    message = str(error).lower()
    if any(marker in message for marker in ("api_key_invalid", "api key not valid", "invalid api key")):
        return HTTPException(status_code=428, detail="Invalid Gemini key. Please provide a new API key.")
    if getattr(error, "code", None) == 429 or "resource_exhausted" in message or "quota exceeded" in message:
        return HTTPException(status_code=429, detail="Gemini usage limit reached. Please try again later.")
    logger.warning("Analysis provider failed (%s)", type(error).__name__)
    return HTTPException(status_code=500, detail="Analysis failed. Please try again.")


def resolve_ticker(query: str, api_key: str) -> str:
    """Uses Gemini to identify the exact stock ticker or return INVALID for gibberish."""
    try:
        # We use a fast, deterministic model for quick parsing
        llm = ChatGoogleGenerativeAI(model="gemini-2.5-flash", api_key=api_key, temperature=0.0)
        prompt = f"The user entered: '{query}'. Reply with ONLY the official, currently active stock ticker symbol (e.g., AAPL). For Indian stocks, append .NS or .BO (e.g., RELIANCE.NS, TATAMOTORS.NS). Be aware of recent corporate name changes (e.g., if they ask for Zomato, return ETERNAL.NS). If the company is not publicly traded, delisted, or the query is gibberish/irrelevant, reply with ONLY the exact word 'INVALID'. Do not include any other text."
        res = llm.invoke(prompt)
    except Exception as error:
        raise provider_error(error) from None

    ticker = response_text(res.content).upper()
    if not re.fullmatch(r"[A-Z0-9]+(?:[.&-][A-Z0-9]+)*", ticker):
        raise HTTPException(status_code=500, detail="Could not resolve the ticker. Please try again.")
    return ticker


def prepare_analysis(
    db: Session, owner_id: int, request_id: int, current_user: KeyOwner,
    request: QueryRequest, global_curr: str,
) -> AnalysisResponse | tuple[str, str]:
    api_key = resolve_gemini_key(current_user)
    if not api_key:
        raise HTTPException(status_code=428, detail="Bring Your Own Key (BYOK) required.")

    query_key = resolve_ticker(request.query.strip(), api_key)

    if query_key == "INVALID":
        raise HTTPException(status_code=400, detail="Could not identify a publicly traded company from that query.")

    if not request.force_regenerate:
        cached = cached_analysis(db, owner_id, query_key, global_curr)
        if cached:
            pending_analysis.discard(db, owner_id, request_id, cache_hit=True)
            return cached

    pending_analysis.claim(db, owner_id, request_id, query_key)
    return query_key, api_key


def save_analysis(
    db: Session, owner_id: int, request_id: int, query_key: str, global_curr: str,
    report_text: str, sentiment_score: int,
) -> AnalysisResponse:
    try:
        chart_data = get_stock_history(query_key, global_curr)
    except Exception:
        logger.warning("Chart fetch failed")
        chart_data = None

    pending = pending_analysis.check_current(db, owner_id, request_id, query_key)
    db.delete(pending)
    db_report = saved_analysis(db, owner_id, query_key)
    if db_report:
        db_report.report_content = report_text
        db_report.chart_data = chart_data
        db_report.sentiment_score = sentiment_score
    else:
        db_report = models.Report(
            company_name=query_key,
            report_content=report_text,
            chart_data=chart_data,
            sentiment_score=sentiment_score,
            owner_id=owner_id
        )
        db.add(db_report)

    db.flush()
    response = AnalysisResponse(
        id=db_report.id,
        company_name=query_key,
        report_content=report_text,
        chart_data=chart_data,
        sentiment_score=sentiment_score,
    )
    marker = analysis_marker(response, global_curr)
    db.commit()
    CacheService.set(report_cache_key(owner_id, query_key), marker, expire_seconds=43200)
    return response


# --- Endpoints ---

@router.post("/analyze", response_model=AnalysisResponse, responses={
    409: {"description": "Analysis superseded by a newer generation, deletion or purge"},
})
async def analyze_company(
    request: QueryRequest,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
) -> AnalysisResponse:
    owner_id = current_user.id
    request_id = None
    try:
        if not request.query.strip():
            raise HTTPException(status_code=400, detail="Enter a company name or ticker.")

        global_curr = getattr(current_user, "global_currency", "USD")
        # Registration expires ORM attributes. Snapshot them so key lookup
        # doesn't hold a database connection during provider requests.
        owner = KeyOwner(current_user.email, getattr(current_user, "supabase_uid", None))
        request_id = await run_in_threadpool(pending_analysis.start, db, owner_id)
        prepared = await run_in_threadpool(
            prepare_analysis, db, owner_id, request_id, owner, request, global_curr
        )
        if isinstance(prepared, AnalysisResponse):
            request_id = None
            return prepared

        query_key, api_key = prepared
        initial_state = {
            "messages": [("user", f"Analyze this company/ticker: {query_key}")],
            "api_key": api_key,
            "global_currency": global_curr
        }
        try:
            result = await agent_app.ainvoke(initial_state)
        except Exception as error:
            raise provider_error(error) from None

        messages = result.get("messages")
        if not messages or getattr(messages[-1], "tool_calls", None):
            raise HTTPException(status_code=500, detail="The agent returned no final report.")
        report_text, sentiment_score = parse_report(messages[-1].content)

        response = await run_in_threadpool(
            save_analysis, db, owner_id, request_id, query_key, global_curr, report_text, sentiment_score
        )
        request_id = None
        return response

    except HTTPException:
        raise
    except Exception as error:
        await run_in_threadpool(db.rollback)
        logger.error("Analysis failed (%s)", type(error).__name__)
        raise HTTPException(status_code=500, detail="Analysis failed. Please try again.") from None
    finally:
        if request_id is not None:
            await run_in_threadpool(pending_analysis.discard, db, owner_id, request_id)


@router.get("/reports", response_model=List[schemas.ReportResponse])
def get_user_reports(
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Fetch all reports generated by the logged-in user."""
    reports = db.query(models.Report).filter(models.Report.owner_id == current_user.id).order_by(models.Report.created_at.desc()).all()
    
    user_currency = getattr(current_user, "global_currency", "USD")
    return reports_for_currency(db, reports, user_currency)


@router.delete("/reports/{report_id}", response_model=ReportDeletion)
def delete_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Delete a specific report."""
    pending_analysis.lock_owner(db, current_user.id)
    report = db.query(models.Report).filter(models.Report.id == report_id, models.Report.owner_id == current_user.id).first()
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
    
    cache_key = report_cache_key(current_user.id, report.company_name)
    pending_analysis.invalidate(db, current_user.id, report.company_name)
    db.delete(report)
    db.commit()
    CacheService.delete(cache_key)
    return {"status": "deleted", "id": report_id}

@router.get("/reports/{report_id}", response_model=schemas.ReportResponse)
def get_report(
    report_id: int,
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Fetch a single report by ID."""
    report = db.query(models.Report).filter(
        models.Report.id == report_id, 
        models.Report.owner_id == current_user.id
    ).first()
    
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
        
    user_currency = getattr(current_user, "global_currency", "USD")
    return reports_for_currency(db, [report], user_currency)[0]


@router.get("/reports/{report_id}/chart", response_model=Dict[str, Any])
def get_report_chart(
    report_id: int,
    timeframe: str = "3M",
    db: Session = Depends(get_db),
    current_user: models.User = Depends(get_current_user)
):
    """Fetch an on-demand chart for an existing report with a dynamically requested timeframe."""
    report = db.query(models.Report).filter(
        models.Report.id == report_id, 
        models.Report.owner_id == current_user.id
    ).first()
    
    if not report:
        raise HTTPException(status_code=404, detail="Report not found")
        
    global_curr = getattr(current_user, "global_currency", "USD")
    ticker = report.company_name
    db.rollback()
    chart_data = get_stock_history(ticker, global_curr, timeframe)
    
    if not chart_data:
        raise HTTPException(status_code=500, detail="Failed to fetch chart data from financial provider.")
        
    # Technically we don't *have* to persist toggled timeframe views to the DB, 
    # but we will just return it directly so the UI can swap it instantly.
    return chart_data
