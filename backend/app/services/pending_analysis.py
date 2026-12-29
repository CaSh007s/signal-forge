"""Short SQL transactions coordinate analysis across workers, independent of Redis."""

import logging
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import delete
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.models import PendingAnalysis, User

logger = logging.getLogger(__name__)


def lock_owner(db: Session, owner_id: int) -> None:
    # SQLite ignores SELECT FOR UPDATE. Reserve its writer before reading pending work.
    if db.get_bind().dialect.name == "sqlite":
        connection = db.connection()
        if not connection.connection.driver_connection.in_transaction:
            connection.exec_driver_sql("BEGIN IMMEDIATE")
        return
    db.query(User.id).filter(User.id == owner_id).with_for_update().one()


def start(db: Session, owner_id: int) -> int:
    lock_owner(db, owner_id)
    # Reclaim abandoned requests after a worker crash on the next visit by this owner.
    db.execute(delete(PendingAnalysis).where(
        PendingAnalysis.owner_id == owner_id,
        PendingAnalysis.started_at < datetime.utcnow() - timedelta(days=1),
    ))
    pending = PendingAnalysis(owner_id=owner_id)
    db.add(pending)
    db.flush()
    request_id = pending.id
    db.commit()
    return request_id


def invalidate(db: Session, owner_id: int, ticker: str, before: int | None = None) -> None:
    # An older request may still be resolving a company name to a ticker.
    query = db.query(PendingAnalysis).filter_by(owner_id=owner_id)
    if before is not None:
        query = query.filter(PendingAnalysis.id < before)
    for pending in query:
        if ticker not in pending.excluded_tickers:
            pending.excluded_tickers = [*pending.excluded_tickers, ticker]


def check_current(db: Session, owner_id: int, request_id: int, ticker: str) -> PendingAnalysis:
    lock_owner(db, owner_id)
    pending = db.query(PendingAnalysis).filter_by(owner_id=owner_id, id=request_id).first()
    if pending is None or ticker in pending.excluded_tickers:
        raise HTTPException(status_code=409, detail="Analysis superseded. Refresh your archive.")
    return pending


def claim(db: Session, owner_id: int, request_id: int, ticker: str) -> None:
    check_current(db, owner_id, request_id, ticker)
    invalidate(db, owner_id, ticker, before=request_id)
    db.commit()


def purge(db: Session, owner_id: int) -> None:
    lock_owner(db, owner_id)
    db.execute(delete(PendingAnalysis).where(PendingAnalysis.owner_id == owner_id))


def discard(db: Session, owner_id: int, request_id: int, *, cache_hit: bool = False) -> None:
    try:
        # A successful cache read can share its transaction with cleanup.
        if not cache_hit:
            db.rollback()
        lock_owner(db, owner_id)
        db.execute(delete(PendingAnalysis).where(
            PendingAnalysis.id == request_id, PendingAnalysis.owner_id == owner_id,
        ))
        db.commit()
    except SQLAlchemyError:
        db.rollback()
        logger.warning("Pending analysis cleanup failed")
