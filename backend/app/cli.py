"""Admin commands.

  python -m app.cli create-admin --org "Revmerito Hotels" --name "Toufiq" --email you@example.com
  python -m app.cli sync --hotel 1 [--kinds setup,ari,bookings] [--history-months 24]
  python -m app.cli probe --hotel 1            # structure of STAAH answers, text values hidden
"""

import argparse
import getpass
import json
import sys
from datetime import timedelta
from pathlib import Path

from sqlalchemy import select

from .db import Base, SessionLocal, engine
from .models import Hotel, StaahConnection, User
from .services import create_org_with_admin


def create_admin(a):
    pw = a.password or getpass.getpass("Password (8+ characters): ")
    if len(pw) < 8:
        sys.exit("Password must be at least 8 characters")
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.email == a.email.lower())):
            sys.exit("A user with this email already exists")
        u = create_org_with_admin(db, a.org, a.name, a.email, pw)
        db.commit()
        print(f"Admin {u.email} created in organisation '{a.org}'")


def do_sync(a):
    from .staah import sync

    with SessionLocal() as db:
        h = db.get(Hotel, a.hotel) or sys.exit("No such hotel")
        kinds = a.kinds.split(",") + (["history"] if a.history_months else [])
        for r in sync.run(db, h, kinds, a.history_months):
            print(f"{r.kind:9} {r.status:6} rows={r.rows} calls={r.calls} {r.message or ''}")


def probe(a):
    """Saves the shape of each STAAH answer (keys, numbers, dates; no names, phones or emails) to fix parsers."""
    from .staah.sync import client_for, local_today
    from .staah.web import StaahWebClient, skeleton

    with SessionLocal() as db:
        h = db.get(Hotel, a.hotel) or sys.exit("No such hotel")
        conn = db.scalar(select(StaahConnection).where(StaahConnection.hotel_id == h.id)) or sys.exit("STAAH not connected")
        c = client_for(db, h, conn)
        if not isinstance(c, StaahWebClient):
            sys.exit("Probe works for the web session client")
        t = local_today(h)
        out = Path(a.out)
        out.mkdir(parents=True, exist_ok=True)
        calls = {
            "rooms": lambda: c._post(f"/properties/{c.max_id}/report-filters/rooms", {}),
            "channels": lambda: c._post(f"/properties/{c.max_id}/channels", {"include_mapping_summary": True}),
            "ari": lambda: c._passthrough({"module": "availabilityandrates", "mode": "getavailablity", "startdate": t.isoformat(),
                                          "property_startdate": t.isoformat(), "fromdeals": "yes", "rmdata": "", "tagarray": "",
                                          "readOnly": "Y", "dynamicRate": "N", "manualRooms": []}),
            "bookings": lambda: c._passthrough({"module": "bookings", "Action": "createSessionForBookings", "mode": "listdata",
                                               "searchchoice": "bookingdate", "searchBy": "All", "status": ["C", "M", "P", "CA", "D", "R"],
                                               "source": "All", "datefrom1": (t - timedelta(days=7)).strftime("%d-%b-%Y"),
                                               "dateto1": t.strftime("%d-%b-%Y"), "channel_flag": "Y", "roomtypes": [""], "PageNo": 1,
                                               "bookingId": "", "guestName": "", "promocode": ""}),
        }
        for name, fn in calls.items():
            try:
                (out / f"{name}.json").write_text(json.dumps(skeleton(fn()), indent=1, default=str), encoding="utf-8")
                print(f"{name}: saved")
            except Exception as e:
                print(f"{name}: {e}")
        c.close()


def main():
    p = argparse.ArgumentParser(prog="python -m app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("create-admin")
    s.add_argument("--org", required=True)
    s.add_argument("--name", required=True)
    s.add_argument("--email", required=True)
    s.add_argument("--password")
    s = sub.add_parser("sync")
    s.add_argument("--hotel", type=int, required=True)
    s.add_argument("--kinds", default="setup,ari,bookings")
    s.add_argument("--history-months", type=int, default=0)
    s = sub.add_parser("probe")
    s.add_argument("--hotel", type=int, required=True)
    s.add_argument("--out", default="probe")
    a = p.parse_args()
    Base.metadata.create_all(engine)
    {"create-admin": create_admin, "sync": do_sync, "probe": probe}[a.cmd](a)


if __name__ == "__main__":
    main()
