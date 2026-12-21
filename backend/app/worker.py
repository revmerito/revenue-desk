"""Scheduled jobs for every connected hotel.

  python -m app.worker

Bookings every 15 minutes, rates & inventory every 60 minutes, setup once a day,
nightly on-the-books snapshot after 02:00 hotel time. One hotel at a time, read only.
"""

import logging
import time
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

from sqlalchemy import select

from .db import Base, SessionLocal, engine
from .models import Hotel, OtbSnapshot, StaahConnection
from .staah import sync

log = logging.getLogger("rd.worker")
EVERY = {"bookings": timedelta(minutes=15), "ari": timedelta(minutes=60), "setup": timedelta(hours=24)}
LAST = {"bookings": "last_bookings_at", "ari": "last_ari_at", "setup": "last_setup_at"}


def due(conn: StaahConnection, now: datetime) -> list[str]:
    out = []
    for kind in ("setup", "ari", "bookings"):
        last = getattr(conn, LAST[kind])
        if last is None or now - last >= EVERY[kind]:
            out.append(kind)
    return out


def tick():
    now = sync.utcnow()
    with SessionLocal() as db:
        # An expired session needs a person; the worker leaves it alone until it is reconnected.
        conns = list(db.scalars(select(StaahConnection).where(StaahConnection.status.in_(["new", "ok", "error"]))))
        for conn in conns:
            h = db.get(Hotel, conn.hotel_id)
            kinds = due(conn, now)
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
