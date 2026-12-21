"""Scheduled jobs for every connected hotel.

  python -m app.worker

Bookings every 15 minutes, rates & inventory every 60 minutes, setup and a 180-day booking
sweep (catches later cancellations) once a day, nightly on-the-books snapshot after 02:00
hotel time. Intervals count from the last attempt, so a failing job is not retried every
minute against a live channel manager. One hotel at a time, read only.
"""

import logging
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from .db import Base, SessionLocal, engine
from .models import Hotel, OtbSnapshot, StaahConnection, SyncRun
from .staah import sync

log = logging.getLogger("rd.worker")
EVERY = {"setup": timedelta(hours=24), "ari": timedelta(minutes=60), "bookings": timedelta(minutes=15), "sweep": timedelta(hours=24)}


def due(db, hotel_id: int, now: datetime) -> list[str]:
    """Jobs whose last attempt (ok or failed) is older than their interval."""
    out = []
    for kind, every in EVERY.items():
        last = db.scalar(select(SyncRun.started_at).where(SyncRun.hotel_id == hotel_id, SyncRun.kind == kind)
                         .order_by(SyncRun.id.desc()).limit(1))
        if last is None or now - last >= every:
            out.append(kind)
    return out


def tick():
    now = sync.utcnow()
    with SessionLocal() as db:
        # An expired session needs a person; the worker leaves it alone until it is reconnected.
        conns = list(db.scalars(select(StaahConnection).where(StaahConnection.status.in_(["new", "ok", "error"]))))
        for conn in conns:
            h = db.get(Hotel, conn.hotel_id)
            kinds = due(db, h.id, now)
            today = sync.local_today(h)
            hour = datetime.now(ZoneInfo(h.timezone or "Asia/Kolkata")).hour
            if hour >= 2 and not db.scalar(select(OtbSnapshot.id).where(OtbSnapshot.hotel_id == h.id, OtbSnapshot.snapshot_date == today).limit(1)):
                kinds.append("snapshot")
            if kinds:
                for r in sync.run(db, h, kinds):
                    log.info("hotel %s %s %s rows=%s %s", h.id, r.kind, r.status, r.rows, r.message or "")


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    Base.metadata.create_all(engine)
    log.info("worker started")
    while True:
        try:
            tick()
        except Exception:
            log.exception("tick failed")
        time.sleep(60)


if __name__ == "__main__":
    main()
