# Revenue Desk: end-to-end roadmap

Goal: every screen and button in Revenue Desk runs on **real data from our own hotels**,
with **no demo or sample data anywhere**.

> **Status (21 Dec 2026), sprint 1 done:** demo engine, seed users, sample banner and Roadmap tab removed; first admin by CLI; settings tables (room types, channels with commission, budget, events, competitors), audit log, Alembic, encrypted credentials; STAAH clients (web session for tests, Partner API ready for its URLs) and sync (setup, rates & inventory, bookings + day-wise detail, history, nightly snapshot) with a worker; Today, Rate calendar, night drawer, Pace & pickup, Channel mix, Portfolio and 3 reports (flash, pickup, cancellations) run on synced data; Leak, Compset, Group, Reputation and OTA content show "not live yet". **Next:** first real sync against a STAAH session to verify the parsers (`app.cli probe`), then Phase 2 rate shop.

This is an internal product. Our data comes from four places:

1. **STAAH (channel manager), the main source.** Many of our hotels already use STAAH. STAAH Max has a built-in **Third Party Partner API** (client ID/secret, 30-minute tokens, IP allow-list, no OTP) that reads and updates availability, rates and restrictions and pulls bookings, per property or for a whole group. It is not enabled for our login yet; enabling it is the main ask to STAAH. The web app's internal endpoints (15 calls seen, 5 needed) are mapped too, but they need a person's login + OTP, so they are only for short tests. Details: [STAAH_API_MAP.md](STAAH_API_MAP.md). Hotels not on STAAH use the fallbacks below (emails, imports).
2. **Our own OTA price scrapers** in `D:\mobile_scraper`, plus the hotel/compset lists in `urls\*.yaml` (the first hotel in each group is OWN, the rest are competitors). STAAH does not give compset prices or what guests see on each OTA, so these stay:
   - `mmt_endpoint`: **pure HTTP API client** for MMT (curl_cffi with the app's TLS fingerprint, guest requests, residential proxy). No emulator, no Frida, no login. **This is the compset and parity engine and runs on the server.**
   - `agoda_endpoint`: Agoda collector (native session based today, see 4.1).
   - `mmt_go` / `mobile-scraping`: emulator/app based MMT tools. Kept only as a cross-check of guest vs logged-in app price, not needed for the product.
3. **The hotels' reservation inboxes**: fallback for hotels not on STAAH (every OTA booking, change and cancellation arrives there as an email).
4. **People at the hotel**: night audit (actual occupancy and revenue), budgets, events, channel commission terms.

---

## 0. Rules for the whole build

| Rule | What it means in code |
|---|---|
| No invented numbers | The sample-data engine (`engine/core.py` generator, `hotel_templates.py`, `seed_demo`) is deleted. Every number on screen comes from a DB row with a `source` and a `captured_at`. |
| Empty, not fake | When data is missing, the screen shows an empty state that says what is missing and how to fix it (for example "No reservations yet. Connect the reservations inbox in Data sources"). It never shows zeros that look real. |
| Every number explains itself | Hovering a number (or the night drawer) shows where it came from: "MMT scrape 06:12", "Booking.com email #4821", "Night audit by Ravi". |
| Estimates are labelled | Anything modelled (forecast, displacement, compset occupancy proxy) carries an "estimate" pill and a method note. |
| Freshness is visible | Each hotel shows data health: last STAAH sync, last rate shop, last night audit (and last email for non-STAAH hotels). Stale data (over 26 hours) turns the badge red and blocks automatic recommendations. |
| Read-only on STAAH until write is approved | The sync only **reads** from STAAH (Partner API credentials of a user with view access only). Until we deliberately switch on updates (a user with update access), a person applies rate changes in STAAH, and the app marks them live only after it reads them back from STAAH (section 5). |
| Today is the real date | `RD_BUSINESS_DATE` is removed. "Today" = current date in the hotel's timezone (`Asia/Kolkata` default, per hotel setting). |

---

## 1. Where each piece of data comes from

| Data | Source | Accuracy | Phase |
|---|---|---|---|
| Reservations: new, modified, cancelled; channel, stay dates, rooms, value | **STAAH bookings list** (endpoint 2 in the API map), synced every 10 minutes | Exact for everything that passes through STAAH | 1 |
| Per-night rate, room type and rate plan of each booking | **STAAH booking detail** (endpoint 3), fetched for new and modified bookings | Exact | 1 |
| Booking history for STLY, booking curve, cancellation rates | **STAAH bookings list** pulled back 12 to 24 months by booking-date windows, once | Exact for STAAH channels | 1 |
| Our current rate (BAR) per room / rate plan / night | **STAAH rates & inventory** (endpoint 1) | Exact: it is what STAAH sends to every channel | 1 |
| Rooms left, total rooms, min stay, CTA/CTD, stop sell | **STAAH rates & inventory** (endpoint 1) | Exact | 1 |
| Room types, packages, connected channels | **STAAH room types + channels** (endpoints 4, 5) | Exact | 1 |
| Pushing rates and restrictions | Now: **rate tasks** done by a person **once in STAAH** (STAAH sends to all channels), confirmed by re-reading STAAH. Next month: **one-click apply** through STAAH's official rate-update API | Verified from STAAH | 3 |
| Compset rates | `mmt_endpoint` API client on the server (`urls\*.yaml` groups), daily for 90 nights; Agoda added per 4.1 | Exact public (guest) price | 2 |
| Price guests see on each OTA (parity) | Same scrapers, OWN hotel row, per channel (MMT, Agoda; Booking.com and direct website in phase 2b). STAAH knows only the rate we send, not OTA-side discounts | Exact public price | 2 |
| Walk-in, phone, corporate bookings | STAAH bookings if the PMS (e.g. WINHMS) passes them through STAAH (to confirm per hotel); otherwise the front desk "Add booking" form | Exact / as good as staff discipline | 1 / 3 |
| Rooms sold and revenue per night (actuals) | Nightly **night audit** form, **pre-filled from STAAH bookings**; staff confirm or correct in under a minute | Exact, the hotel's own count | 3 |
| Commission terms | Channel contract form per hotel (commission %, GST rule); STAAH bookings usually carry commission 0 | Exact | 0 |
| Reviews | Our review scrapers (MMT, Agoda, Booking.com) + Google Business Profile API; STAAH ReviewMinder API if we get it | Exact | 5 |
| Listing content | Scraper reads our own listing on each OTA; rule engine scores it | Exact | 5 |
| Events and holidays | Curated city event calendar + India public holiday list + auto-detected compset price spikes (STAAH events data imported too) | Good | 0 / 3 |
| Budget | Monthly budget form (occupancy, ADR) per hotel | Exact | 0 |
| Hotels not on STAAH | Reservation emails (4.3), extranet exports (4.4), manual bookings | High | later |

What we will **not** have, and how each screen handles it:

- **Compset occupancy** (needs STR). The compset index shows ARI (rate index, real) and replaces MPI/RGI with an "availability index" built from how many competitors are sold out on each night (from the scrape). Labelled as a proxy.
- **Instant rate push before the official API.** Until then a person enters the change in STAAH; the app confirms it within the next sync (10 to 30 minutes).
- **Compset rates from STAAH.** STAAH's rate shopper (RatesTalk) was under maintenance with no restoration date when checked, so compset stays on our scrapers.

---

## 2. Target architecture

```
                                    Server (VPS / cloud)
                                    ┌───────────────────────────────────────────────────┐
 STAAH max-api ◀── view-only user ─ │ STAAH sync worker                                 │
 (internal now, official API        │  - bookings every 10 min, details for new/changed │
  next month)                       │  - rates & inventory: 0-30 nights every 30 min,   │
                                    │    31-365 nights every 4 h                        │
                                    │  - room types, channels: daily                    │
                                    │                                                   │
 MMT API  ◀── residential proxy ─── │ Rate-shop worker                                  │
 (guest, app TLS fingerprint)       │  - imports mmt_endpoint/mmt_scraper.py as a lib   │
                                    │  - 90-night compset + own price, BLOCKED_UNTIL    │
 Agoda    ◀── residential proxy ─── │  - Agoda once an HTTP-only path is verified (4.1) │
                                    │                                                   │
 Reservation inbox (IMAP) ────────▶ │ Worker (APScheduler or RQ + Redis)                │
 (only hotels not on STAAH)         │  - nightly: snapshots, forecast, recommendations, │
                                    │    leak analysis, rate-task verification          │
                                    │  - scheduled reports (email / WhatsApp)           │
                                    │                                                   │
 Staff in browser (React) ◀───────▶ │ FastAPI (api)                                     │
  - night audit, rate tasks,        │                                                   │
    group quotes, replies           │ PostgreSQL                                        │
                                    └───────────────────────────────────────────────────┘
          ▲
          │ POST /api/ingest/* (API key), only for anything that still needs a phone
 Windows box (optional): Agoda native collector until 4.1 step 4 is done
```

- **STAAH sync runs on the server** through a `StaahClient` interface with two implementations: `StaahPartnerClient` (the Third Party Partner API: production) and `StaahWebClient` (internal endpoints with a pasted session token: short tests only, until the Partner API is enabled). Everything above the client (tables, jobs, pages) stays the same when we switch.
- **MMT rate shop runs entirely on the server.** `mmt_endpoint` is a standalone HTTP client (curl_cffi + PyYAML; no phone, emulator, Frida or login), so the worker imports it directly. Server needs: Python 3.12, `curl_cffi` 0.17.x (pinned, fingerprint behaviour changes between releases), and the residential **India** proxy with a sticky session from the existing `.ENV` (`Login`, `Password`, `Proxy_Host`, `Proxy_Port` or `MMT_PROXY_URL`), moved into server secrets.
- Its built-in safety stays as is: one worker, 3 s + jitter between requests, no retry on 429, `BLOCKED_UNTIL.json` cooldown (429: Retry-After or 1 h; 403: 24 h), API drift check (`priced_ratio`, exit code 3). The worker records these as run status (`blocked`, `drift_suspected`) and shows them on Data sources. It never retries early or rotates identities to get around a block.
- The **daily canary** (`--canary`) runs before the big job; on drift the job is skipped and an alert is raised (runbook section 15).
- The **Windows box** is only needed for scrapers that still depend on a phone session (Agoda native today). They post into the same ingest API. Once Agoda has an HTTP-only path, the Windows box is not part of production.
- **PostgreSQL** replaces SQLite. Schema changes go through **Alembic** migrations.
- **Worker** runs scheduled jobs. Start with APScheduler inside a separate process; move to RQ/Celery only if jobs get heavy.

---

## 3. Data model (new and changed tables)

Existing and kept: `organizations`, `users`, `hotels`, `rate_changes` (renamed to `rate_log`), `reviews`, `ota_items` (rebuilt from audits).
Removed: `hotels.config` sample blob, `rate_overrides` (replaced by `rate_plan_days` + `rate_tasks`), `group_quote` JSON (replaced by `group_quotes`).

| Table | Key columns | Filled by |
|---|---|---|
| `hotels` | name, city, timezone, currency, star, google_place_id, floor, ceiling, direct_website_url, staah_max_id, staah_property_id, pms_name | Settings, STAAH |
| `staah_connections` | hotel_id, mode (web / official), credentials_ref (encrypted), last_sync_bookings, last_sync_ari, last_error, status | Data sources |
| `ari_days` | hotel_id, staah_room_id, rate_plan_id, stay_date, rate, avail, total_rooms, min_stay, max_stay, cta, ctd, stop_sell, synced_at | STAAH sync |
| `room_types` | hotel_id, staah_room_id, parent_staah_room_id (packages), name, count, base (bool), diff_to_base, active | STAAH sync, Settings |
| `channels` | hotel_id, staah_channel_id, name (MMT, Goibibo, Booking.com, Agoda, Expedia, Direct, Phone/Walk-in, Corporate, Travel agent), commission_pct, gst_on_commission (bool), extranet_url, ota_property_id | STAAH sync, Settings |
| `competitors` | hotel_id, name, mmt_id, agoda_id, booking_url, google_place_id, review_score, active | Settings, imported from `urls\*.yaml` |
| `budgets` | hotel_id, month, occ, adr | Budget form |
| `events` | city / hotel_id, date_from, date_to, name, impact (low/med/high), source (manual, holiday list, auto-spike) | Events page, holiday import, detector |
| `rate_shop` | hotel_id, subject (own / competitor_id), channel, stay_date, los=1, occupancy, price (before tax), taxes, total, sold_out, availability_reason, status, captured_at, run_id | Rate-shop worker |
| `rate_shop_runs` | id, source (mmt_endpoint, agoda), started_at, finished_at, status (ok / partial / blocked / drift_suspected / failed), nights, rows, priced_ratio, http_requests, blocked_until, error | Rate-shop worker |
| `rate_plan_days` | hotel_id, stay_date, room_type_id, bar (our intended rate), min_stay, closed, set_by, set_at | Rate calendar |
| `rate_tasks` | hotel_id, stay_date, channel, action (set rate / set min stay / close), from_value, to_value, status (open, done-by-staff, verified, mismatch, expired), created_by, done_by, verified_at, verified_value | Recommendations, staff, verifier |
| `reservations` | hotel_id, staah_booking_id, channel, channel_ref, pos, booked_at, modified_at, arrival, departure, rooms, room_type_id, rate_plan_id, adults, children, total_amount, taxes, currency, commission, payment_type, status (confirmed / modified / cancelled / no-show), cancelled_at, source (staah / email / import / manual) | STAAH sync, email parser, import, front desk. **No guest name, phone or email stored.** |
| `reservation_nights` | reservation_id, stay_date, room_type_id, rooms, revenue | Derived from reservations (one row per night) |
| `night_audits` | hotel_id, date, rooms_occupied, room_revenue, out_of_order, comp_rooms, no_shows, entered_by | Night audit form |
| `otb_snapshots` | hotel_id, snapshot_date, stay_date, rooms, revenue | Nightly job (this is what makes pickup and STLY possible) |
| `forecasts` | hotel_id, made_on, stay_date, demand_rooms, method, inputs_json | Nightly job |
| `recommendations` | hotel_id, made_on, stay_date, rec_bar, current_bar, median, factors_json, status (open / accepted / dismissed / superseded) | Nightly + after each rate shop |
| `group_quotes` | hotel_id, name, arrival, nights, rooms, rate, fnb_per_rn, status (draft / sent / won / lost), result_json, created_by | Group quote page |
| `inbox_connections` | hotel_id, kind (imap / gmail_oauth / forward_address), address, secret_ref, last_polled_at, last_error | Data sources page |
| `inbound_emails` | hotel_id, message_id, from, subject, received_at, parser, parse_status, reservation_id, error | Email worker |
| `imports` | hotel_id, kind (reservations / history / night audits), file_name, mapping_json, rows_ok, rows_failed, uploaded_by | Import wizard |
| `review_sources` + `reviews` (extended) | channel, external_id, url, rating, text, author, posted_at, reply_status (none / drafted / approved / posted / verified), reply_text, reply_posted_at | Review scraper, AI drafts, staff |
| `listing_audits` | hotel_id, channel, captured_at, photo_count, room_types_listed, amenities_json, description, policies_json, score | Listing scraper |
| `ota_items` | hotel_id, channel, rule_id, label, status (open / done / auto-resolved), last_checked | Rule engine + staff |
| `report_schedules` | hotel_id, report, cron, recipients, channel (email / whatsapp), active | Reports page |
| `report_runs` | schedule_id, ran_at, status, file_url, error | Worker |
| `alerts` | hotel_id, kind, stay_date, message, status, created_at | Jobs |
| `audit_log` | org_id, user_id, action, entity, before, after, at | Every write |

---

## 4. Ingestion pipelines

### 4.0 STAAH sync (phase 1)

Details of every call: [STAAH_API_MAP.md](STAAH_API_MAP.md).

**Connection (Data sources > STAAH):**
- **Production (Partner API):** STAAH enables the Third Party Partner API (and Support Booking) for each property or for the group. We generate client ID + secret for a user with **view access only** to Availability and Bookings, and approve our server's fixed IP. The secret is stored encrypted; the worker gets a token (30 min, extended on use) and never needs a person.
- **Before that (interim web path):** an admin logs in to STAAH **on STAAH's own website** (an account that sees the whole group), then pastes the session headers — `Authorization`, and `propid` / `propertyAuthKey` if present — under **All hotels → Connect STAAH**. The token is shared; each hotel adds its own `propid`. It stops working when the session ends; the page shows that clearly and a fresh session can be pasted.
- **The in-app email/password login cannot work and was removed.** STAAH's login (`admin/auth/login`, `auth/login`) needs a Google reCAPTCHA token bound to STAAH's own domain, so a login from Revenue Desk's server is always rejected. Revenue Desk never sends a STAAH username/password/captcha; we do not implement, automate or bypass the captcha. Confirmed endpoints (from the STAAH Max web bundle): property list via `admin/search/property-status` (POST, returns `data.data.items[]` of `{id, name}`), "open property" via `admin/auth/redirect-max-url` / `properties/{id}/redirect-url` (returns a browser `redirect_url`, not a server token).
- **One pasted *superadmin* session cannot read every property server-side by itself.** `legacy/passthrough` needs each property's own `token` + `propertyKey` + `propid`, and a superadmin token is refused; "opening" a property is a browser SSO redirect, so no server token is produced. The working web path is therefore: paste a session whose token + per-hotel `propid` call `properties/{maxId}/legacy/passthrough` directly (propid captured from a logged-in request or filled by Discover). The Partner API (group credentials, one token for every hotel) is the clean production answer.
- With Partner API **group** credentials one token covers every hotel of the group (ARI read and booking pull).
- One superadmin-level user can reach many properties; the hotel's `staah_max_id` picks the property.

**Jobs:**

| Job | Call | Schedule | Writes |
|---|---|---|---|
| Bookings (incremental) | Bookings list, booking-date window = yesterday to today, all statuses | Every 10 min | `reservations` (upsert by `staah_booking_id`; status and `modified_at` changes become modifications/cancellations) |
| Modified bookings | Bookings list, last 7 days by booking date, compare `bm_lastupdated` | Nightly 02:00 | Catches late modifications and cancellations |
| Booking detail | Booking detail for every new or changed booking | Right after the incremental job | `reservation_nights` (per-night revenue, room type, rate plan), taxes, payment type |
| Rates & inventory | Rates & inventory, 14 days per call | Nights 0 to 30 every 30 min; 31 to 365 every 4 h | `ari_days` |
| Setup | Room types, channels | Daily, and when a hotel is added | `room_types`, `channels` |
| History backfill | Bookings list by month, 24 months back, then details | Once per hotel, paced | `reservations`, `reservation_nights` |

**Rules:**
- Paced and gentle: one property at a time, about 1 request per second, back off on errors, stop and alert on 401/403 (session or permission problem) instead of retrying.
- Personal data in STAAH responses (guest name, phone, email, card fields) is dropped before saving.
- A booking counts in on-the-books from its STAAH status; cancellations remove its nights from OTB on the cancel date (that is what pickup and cancellation reports need).
- `ari_days` gives a cross-check: `total_rooms − avail` per night should match rooms sold from bookings plus blocks. Big gaps raise a data-health warning.

**Done when:** for 7 days, every booking in the STAAH bookings page appears in Revenue Desk within 15 minutes with the right nights and value, and the rate calendar shows the same rates and restrictions as the STAAH calendar.

### 4.1 Rate shop (phase 2)

**Engine:** `mmt_endpoint/mmt_scraper.py`. It already does what a rate shop needs: reads `urls\*.yaml`, keeps group and OWN/competitor roles, `--days N` for consecutive 1-night stays (max 30 per run), resolves missing hotel IDs safely, resumes from `progress.sqlite3`, and writes per row: price before tax, taxes/fees, total, `sold_out` (only when the API says `hotel.soldOut=true`), availability reason, and a status (`ok`, `sold_out`, `price_unavailable`, `not_returned`, `unresolved_hotel_id`, `blocked`, `rate_limited`, ...). Missing prices stay blank, never zero.

**Work:**
1. **Make it importable.** Refactor `mmt_scraper.py` so the core is a function, e.g. `run(jobs, checkin, days, proxy_url, state_dir) -> result rows + summary`, with the CLI as a thin wrapper. Keep `test_mmt_scraper.py` green and add a test for the library call. Hard-coded `D:\chuscraper\...` paths become config.
2. **Jobs come from the DB, not YAML files.** The worker builds the job list from `hotels` (OWN MMT hotel ID) + `competitors` (MMT `topHtlId`, city/locus from the stored listing URL). The YAML files are imported once (Settings > Compset > Import YAML).
3. **Schedule** (per OWN hotel):
   - 05:15 IST canary; on drift, skip and alert.
   - 05:30: nights 0 to 29 for OWN + compset (one request per hotel per night).
   - Nights 30 to 89: a third of them each day, so every night is refreshed every 3 days.
   - 12:00 and 18:00: nights 0 to 6 again (short-lead nights move fastest).
   - Targeted single-night requests for rate-task verification (section 5) and "Refresh now".
   - Budget: 6 hotels per group × 30 nights ≈ 180 requests ≈ 12 to 15 min at the built-in pacing, per OWN hotel per day, plus the rolling 30 to 89 block. The scheduler totals requests per day across all hotels, keeps them under a configured cap and spreads groups across the day. One worker at a time (as today): runs queue, they do not run in parallel.
4. **Agoda:** `agoda_endpoint` today is a bounded native collector for one property (Aavri) that needs a phone session; its own docs say it is not yet a general production scraper.
   - Phase 2: MMT only for compset. Agoda parity for OWN hotels from the existing collector on the Windows box, posting to `/api/ingest/rates`, only when a session is available.
   - Phase 2b: verify an HTTP-only Agoda path (the web room-grid endpoint is documented in `agoda_endpoint/API_DISCOVERY.md`), make it a library like MMT and move it to the server. After that the Windows box is not needed.
5. **Guest vs logged-in price:** `mmt_endpoint` returns the **guest** price. Logged-in app prices can include member discounts and differ (seen with `mmt_go`). The app stores and labels it as "MMT public price". Compset and parity use the same guest view for every hotel, so comparisons stay fair. A weekly cross-check against `mmt_go` on 5 hotels flags if the gap changes.
6. **Phase 2b also:** Booking.com and direct website price for OWN hotels only (parity), via an HTTP or Playwright page scrape on the server.

**Done when:** Compset & parity shows real MMT rates for every live OWN hotel and its compset each morning, with run time and `priced_ratio`; a blocked or drift run shows as blocked/drift with the cooldown end time, never as zeros.

### 4.2 Reservations from email (fallback for hotels not on STAAH)

**Connection options** (Data sources page, per hotel):
- **IMAP** (host, user, app password) of the reservations mailbox. Works with Gmail (app password) and most hosts. Poll every 5 minutes.
- **Forward address**: each hotel gets `bookings+<hotel-key>@<our-domain>`; the hotel adds a Gmail filter that forwards OTA mails there. Inbound via a mailbox we own (IMAP) or an inbound email service.
- Gmail OAuth (read-only, label-scoped) later if IMAP is not allowed.

**Parsers** (`backend/app/ingest/email/`), one per sender, each with fixture tests built from real redacted emails:

| Sender | Emails to parse |
|---|---|
| MakeMyTrip / Goibibo (InGo-MMT) | New booking, modification, cancellation, no-show |
| Booking.com | New reservation, modification, cancellation (Booking.com often hides details behind an extranet link: parse what the email gives, store `needs_detail` and pick up the rest from the weekly export import) |
| Agoda YCS | Booking confirmed, amended, cancelled |
| Expedia | New, changed, cancelled |
| Booking engine / payment gateway (direct website) | Payment / booking confirmation |

Each parsed email upserts a `reservations` row keyed by (hotel, channel, channel_ref). Modifications update it; cancellations set status and `cancelled_at`. Unparseable emails land in an **Inbox review** list on the Data sources page with "assign manually" and become test fixtures.

**Done when:** 7 consecutive days where every OTA booking in the extranets appears in the app within 10 minutes (checked against the extranet reservation list).

### 4.3 File import (fallback)

Import wizard (Data sources > Import): upload CSV/XLSX → pick type (reservations, night audits) → map columns once (mapping saved per hotel + channel + file layout) → preview → import. Used for:
- **History backfill for hotels not on STAAH:** 12 to 24 months of reservations from each extranet's export (STAAH hotels get history from 4.0).
- **Weekly reconciliation:** a weekly export from Booking.com to fill fields its emails do not include.
- Any hotel that does have a PMS can upload its export the same way.

### 4.4 Front desk and night audit (phase 3)

- **Add booking** form (walk-in, phone, corporate, travel agent, group block) for bookings that do not reach STAAH: dates, rooms, room type, rate, channel. Also used to enter a won group quote as a block.
- **Night audit** (one screen, daily, by 01:00): rooms occupied, room revenue, out-of-order rooms, comps, no-shows. The app pre-fills from reservations and shows the difference; staff confirm or correct.
  - Night audit numbers are the **actuals** for past nights (occupancy, ADR, RevPAR). Reservations are the source for future nights.
  - A missing audit raises an alert at 10:00 the next day.

### 4.5 Nightly snapshot (phase 1)

At 23:55 hotel time the worker writes `otb_snapshots` (rooms and revenue on the books per stay date for the next 365 nights). From this:
- **Pickup** = OTB today − OTB in the snapshot 1 / 7 days ago.
- **STLY** = OTB for the same stay date (+364 days alignment, same weekday) in the snapshot taken 364 days ago. Until we have a year of snapshots, STLY is rebuilt from STAAH booking history (`booked_at <= same day last year` and not cancelled by then; this works from day one because 4.0 backfills 24 months). If history is missing for a channel, STLY shows "partial" with the channels it covers.

### 4.6 Reviews and listing content (phase 5)

- A review worker on the server fetches our own reviews on MMT (extend `mmt_endpoint` with the reviews endpoint: same client, proxy and pacing), Agoda and Booking.com every 30 to 60 minutes.
- Google: Business Profile API with the owner's OAuth grant (reviews + official replies). Without the grant, Places API gives only 5 recent reviews, so the grant is the plan.
- Listing scraper (weekly): our listing on each OTA → photo count per room type, amenities, description, policies, check-in times, room sizes → `listing_audits`.

### 4.7 Events and holidays (phase 0 + 3)

- Events page per city: name, dates, impact. Staff curate. Import a yearly India public holiday list per state.
- Auto-detector (phase 3): when the compset median for a night is 20%+ above its usual weekday level for that month, create a "Possible event" suggestion for staff to name or dismiss.

---

## 5. Rate changes: rate tasks now, one click after the official API

STAAH is the channel manager, so a rate changed **once in STAAH** reaches every connected channel. The app's job is to tell a person exactly what to enter and then prove it happened.

**Now (internal endpoints, read-only):**
1. Someone accepts a recommendation or sets a rate (calendar drawer, Apply all, Today page).
2. The app writes `rate_plan_days` (our intended BAR per room type; packages follow STAAH's own `addition` / `multiply` rules for derived plans) and creates **one rate task per night batch**: "STAAH: set Deluxe base rate to ₹8,799 for 21, 22, 23 Nov; Super Deluxe ₹10,299 ...", with a link to the STAAH calendar or Bulk Update.
3. **Rate tasks** tab (badge = open tasks): open / done / verified / mismatch, age, who did it.
4. **Verification:** after "Mark done" the STAAH sync re-reads rates & inventory for those nights. When STAAH shows the expected rate (and restriction), the task is **verified** and the night is **live**. Otherwise **mismatch** with the value STAAH shows.
5. Optional second check: the next MMT scrape shows whether the public price moved as expected (catches OTA-side promotions eating the change).
6. Restrictions (min stay, CTA/CTD, stop sell) work the same way and verify exactly, because STAAH returns them.
7. Every change goes to `rate_log` with who, when, from, to and why. Changes made directly in STAAH by anyone are also picked up by the sync and logged as "changed in STAAH".

**After the official API (next month):** "Apply" sends the change through STAAH's rate-update API, then the same read-back verifies it. Rate tasks remain only for hotels not on STAAH.

---

## 6. Engines

### 6.1 Demand forecast (phase 3)

For each future night: `forecast rooms = OTB + expected pickup`, where expected pickup comes from the hotel's own booking curve:
- From history (imports + snapshots): for this weekday type and season, what share of final rooms was on the books at this many days before arrival. `final ≈ OTB / share_at_lead`. Blend with last year's actual for the same night when it exists.
- **Cold start** (less than 60 days of reservation data): use the compset as the demand signal. Demand index = compset median vs its 28-day typical level for that weekday, plus the share of competitors sold out. Forecast is then labelled "estimate, low confidence".
- Event and holiday impact from the events table adds a multiplier learned per hotel once there is history.
- Cap at physical rooms (room count − out of order).

### 6.2 Rate recommendation (phase 3)

Keeps the MVP formula, now on real inputs:

`recommended BAR = compset median (rate shop) × position factor (our review score rank in the set) × demand factor (forecast occupancy) × pace factor (OTB vs STLY)`, rounded to ₹x99, clamped to the owner's floor and ceiling.

- Recompute after each rate shop and each nightly snapshot.
- Flag a night when the gap to the current BAR is 5% or more.
- Impact estimate uses the hotel's own price response once there is history. Until then, the MVP's simple rule, labelled estimate.
- Not produced for a night when its rate shop is older than 26 hours or fewer than 3 competitors returned prices; the calendar shows why.

### 6.3 Other calculations

| Calculation | Inputs | Notes |
|---|---|---|
| Parity | `rate_shop` own rows per channel vs direct website price | Issue = any OTA public price below direct for the same night and room. |
| Channel net ADR | reservations by channel × `channels.commission_pct` × GST rule (18% on commission when room ≤ ₹7,500, claimable above) | GST rule kept as a setting so it can change with law. |
| Displacement (group quote) | forecast, current/recommended BAR, group rooms, rate, F&B margin (setting, default 35%) | Same as MVP. |
| Money left on table | for each past night: our actual (night audit) + our rate that night (rate_plan_days / rate shop own) + compset median then + sell-out timing (reservations `booked_at`) | "Sold too cheap" = we sold out ≥ 5 days before arrival at a rate 5%+ below the recommendation that night. "Priced too high" = 15%+ unsold while 5%+ above recommendation and compset had availability. Parity loss = OTA bookings on nights with a parity issue × (OTA cost − direct cost). Group loss = displacement of past groups. |
| Compset index | our ADR vs compset median (ARI, real); availability index from compset sold-out share | MPI/RGI only if an STR-type benchmark is ever bought. |

---

## 7. Page by page

Each entry: what it shows, where every number comes from, what the buttons do, what an empty hotel shows, and when it counts as done.

### Navigation and shell
- Hotel switcher, role-based nav, badges: calendar = open recommendations next 30 nights, compset = parity issues next 14 nights, reputation = reviews awaiting reply, rate tasks = open tasks.
- Top bar shows real date, hotel timezone and a **data health chip** (green / amber / red) linking to Data sources. The "Sample data" banner is removed.

### 7.1 All hotels (portfolio)
- **Shows:** per hotel occupancy next 7 nights (OTB), money left on table last 90 days, open price alerts, estimated upside, parity issues, reviews waiting, data health.
- **Source:** `reservation_nights`, `recommendations`, leak job output, `rate_shop`, `reviews`, health table.
- **Actions:** Open hotel; Add hotel (admin) opens a setup wizard (section 7.15), not a template.
- **Empty:** a new hotel row shows "Setup 2/6 done" with the missing steps.
- **Done when:** totals reconcile with the sum of each hotel's Today page.

### 7.2 Today
- **KPIs:** occupancy, ADR, RevPAR month to date from **night audits**; vs STLY (snapshots / history) and vs budget (`budgets`); month forecast vs budget (actuals so far + forecast × current BAR for the rest, after expected cancellations); pickup last 24 h / 7 days (snapshots).
- **Actions list** (ranked by money): underpriced nights, overpriced soft nights, parity issues, group quotes waiting, restrictions to set, open rate tasks older than 4 hours, reviews waiting, missing night audit, stale rate shop. Each button opens the right page filtered.
- **Next 14 nights table:** OTB/rooms, forecast, current BAR, recommendation; clicking a night opens the drawer.
- **Next month pace:** OTB vs STLY.
- **Empty:** KPI cards say "Needs night audits" / "Needs budget"; actions still work on whatever data exists.
- **Done when:** every number matches a hand check against the night audit sheet and the STAAH bookings page for one week.

### 7.3 Money left on the table
- **Shows:** last 90 days total and the four leak types, worst 10 nights with the story, by-month chart.
- **Source:** nightly leak job (section 6.3) over night audits, rate log, rate shop history, reservations, group quotes.
- **Empty:** needs at least 14 days of rate shop + night audits; shows "Collecting: 6 of 14 days".
- **Done when:** for 5 sampled nights a revenue manager agrees with the story and the rates shown.

### 7.4 Rate calendar + night drawer
- **Calendar cells:** forecast or OTB colour, our BAR (from STAAH), rooms left (STAAH), recommendation arrow, event dot, restriction tags (from STAAH), parity tag, live/pending state from rate tasks.
- **Drawer:** on the books / forecast / STLY / pickup; the recommendation breakdown (median, position, demand, pace, floor/ceiling) with each input's timestamp; room types with OTB per type and BAR per type; compset prices that night (with scrape time); our price per channel (parity); rate history of that night (rate_log).
- **Actions:** set BAR (creates rate tasks), accept recommendation, set/clear min stay, close out, "Apply all recommendations next 30 nights" (one task batch), dismiss a recommendation with a reason.
- **Empty:** without rate shop, no recommendation ("No compset prices yet"); without reservations, OTB cells say "–".
- **Done when:** a change made here appears as a rate task, is entered in STAAH, and shows as verified after the next STAAH sync.

### 7.5 Rate tasks (new tab)
- **Shows:** open / done / verified / mismatch tasks (grouped by STAAH batch; by channel only for non-STAAH hotels); age; who did it.
- **Actions:** open STAAH calendar / bulk update, mark done, mark not possible (reason), re-verify now (triggers a STAAH read).
- **Done when:** 2 weeks with no task older than 24 hours unverified without a reason.

### 7.6 Pace & pickup
- **Monthly pace table:** OTB, STLY, pace %, forecast, budget, forecast vs budget, revenue forecast (snapshots, forecasts, budgets).
- **60-night chart:** OTB vs STLY vs forecast, event markers.
- **Daily pickup chart:** new room nights and cancellations per day for 14 days (reservations by `booked_at` / `cancelled_at`).
- **Booking window:** share of bookings by lead time, last 90 days (reservations).
- **Done when:** pickup for a day equals the bookings received that day in STAAH minus cancellations.

### 7.7 Compset & parity
- **Market position chart:** our BAR, recommendation, compset median, compset low–high band, 14 nights.
- **Rate shop table:** our rate and each competitor's per night, review scores, median, our rank; sold-out cells shown as "Sold out"; each column header shows scrape time.
- **Parity table:** our price on Direct, MMT, Goibibo, Booking.com, Agoda per night; red where an OTA undercuts direct; each red cell can create a "fix parity" task with the likely cause (member discount, promotion).
- **Controls:** date range (next 14 / 30 / 90), channel, refresh now (queued on the rate-shop worker, respects pacing and cooldowns).
- **Done when:** 10 random cells match a manual check on the OTA app within the scrape's tolerance.

### 7.8 Channel mix
- **Shows (last 30 days or chosen range):** room nights, share, gross ADR, commission, GST on commission, total cost %, net ADR per channel; KPIs: commission + GST total, low-fee share, what moving 5% from the biggest OTA to direct is worth.
- **Source:** STAAH reservations by channel (with POS, e.g. Agoda YCS, Goibibo-MakeMyTrip, website) + channel contract settings. STAAH's channel insight report is used as a cross-check.
- **Done when:** commission totals match the OTA invoices for one month within 2%.

### 7.9 Group quote
- **Form:** group name, arrival, nights, rooms, rate, F&B per room night.
- **Output:** per night regular demand (forecast), rooms left, guests displaced, their rate, lost revenue; verdict (accept / counter / decline) and break-even rate.
- **Actions:** save quote, mark sent / won / lost; **won** creates a group block (counts in OTB) and a task to block the rooms in STAAH (or STAAH's group booking appears through the sync).
- **List:** all quotes with status; win rate.
- **Done when:** a won quote shows in OTB on the calendar and in the pickup chart.

### 7.10 Reports
Every report is generated from the DB, can be viewed, exported (CSV, Excel via openpyxl, PDF via server-side HTML-to-PDF), and scheduled.

| Report | Built from |
|---|---|
| Daily flash | Yesterday's night audit, MTD audits, budgets, pickup, next 7 nights, rate log, reviews, alerts |
| Pickup report | Snapshots for the next 30 nights |
| Pace & forecast | Snapshots, forecasts, budgets per month |
| Monthly owner report | Night audits for the month, reservations by room type and channel, commission, leaks, reviews, outlook |
| Cancellations & no-shows | Reservations status by channel, night audit no-shows |
| Compset index | Our ADR (audits) vs compset median (rate shop); availability index |
| Rate change log | `rate_log` + rate task status |
| Schedule & recipients | `report_schedules` (editable: report, time, recipients, email / WhatsApp) |

- **Delivery:** email through SMTP (Google Workspace / SES) with PDF attached; WhatsApp through the WhatsApp Business Cloud API (template messages with a PDF link) once a business number is approved.
- **Done when:** the owner receives the daily flash at 08:00 for 7 days and its numbers match the Today page.

### 7.11 Reputation
- **Inbox:** all new reviews from MMT, Agoda, Booking.com, Google, newest first, with rating and source link.
- **AI drafts:** Claude API drafts a reply in the hotel's voice (settings: signature, tone, things never to promise). Rules from the MVP: 4–5 stars with no complaint can be auto-approved (if the hotel enables it); 1–3 stars and any refund / billing / cleanliness / safety / staff complaint always go to a manager.
- **Posting:** Google replies post through the Business Profile API. MMT / Agoda / Booking.com: "Copy reply + open extranet review page", then "Mark posted"; the next review scrape verifies the reply is visible.
- **Themes:** topic and sentiment tagging of every review (Claude), counted for the last 90 days.
- **Scores vs compset:** review scores scraped for us and competitors; reply rate and reply time computed from scraped data.
- **Done when:** every review is in the inbox within an hour of appearing on the OTA.

### 7.12 OTA content
- **Shows:** a score per channel and a checklist generated by rules over the latest `listing_audits` (e.g. fewer than 8 photos for a room type, missing room size, no breakfast timing, description mentions a facility the hotel marked as closed, missing check-in time, no "pay at hotel" when competitors have it).
- **Actions:** mark done, dismiss with reason; the weekly re-scrape auto-resolves items that are now fixed.
- **Done when:** a fixed item turns green on the next scrape without anyone ticking it.

### 7.13 Data sources (replaces the Roadmap tab inside the app)
Per hotel:
- STAAH: connection mode (web / official), last bookings sync, last rates & inventory sync, nights covered, errors, token expiry; "Sync now".
- Rate shop: last run per source, nights covered, rows, blocked/cooldown state, next run; "Request refresh".
- Reservation inbox (hotels not on STAAH): connection status, last email, parse success rate, **unparsed emails** to fix.
- Imports: upload wizard and history.
- Night audit: last 14 days complete / missing.
- Reviews and listings: last scrape per channel.
- Setup checklist with progress.

### 7.14 Night audit and Add booking (new, under Operations)
- Night audit form (section 4.4) with the pre-filled comparison.
- Add / edit / cancel a manual booking.
- Reservations list with search and filters (channel, status, dates) so staff can correct parsed data.

### 7.15 Hotel settings (expanded) and setup wizard
Tabs: Profile (name, city, timezone, currency, Google place, STAAH property), Room types (imported from STAAH), Channels & commission (channel list from STAAH, commission typed in), Compset (import from `urls\*.yaml`, add OTA IDs), Budget (12 months), Events, Pricing rules (floor, ceiling, ₹x99 rounding, room type differences, auto-approve threshold for GM), Review reply voice.
New hotel wizard walks these in order and ends on Data sources.

### 7.16 Team & access
Already real. Add: invite by email with a set-password link (needs SMTP), password reset, approval rule (GM changes over 15% need revenue manager approval: task status "awaiting approval"), audit log viewer for admins.

---

## 8. Phases

Rough sizes assume one full-stack developer plus scraper support; adjust after phase 1.

### Phase 0: Remove demo, build the foundations (1.5 to 2 weeks)
- Delete sample engine parts: generator in `engine/core.py`, `hotel_templates.py`, `seed_demo`, templates endpoint, the "Sample data" banner, the Roadmap tab, `RD_BUSINESS_DATE`. Keep the formulas (move to `engine/pricing.py`, `engine/displacement.py`).
- PostgreSQL + Alembic; tables from section 3 for settings (hotels, room types, channels, competitors, budgets, events).
- Hotel settings tabs + setup wizard; YAML compset import from `urls\*.yaml`.
- Empty states on every page; data health chip; audit log.
- Worker process skeleton with scheduled jobs; first admin created by a CLI command, not a seed.
- **Exit:** a fresh database has no hotels; an admin can set up a real hotel fully; every page renders with honest empty states.

### Phase 1: STAAH sync live (2 weeks)
- `StaahClient` interface; `StaahPartnerClient` (token, ARI read, booking pull) once credentials exist; `StaahWebClient` with a pasted session token for testing before that; encrypted credentials; fixed server IP for the allow-list.
- Jobs: incremental bookings, booking details, nightly modified-bookings sweep, rates & inventory, setup (room types, channels), 24-month history backfill.
- Tables: `staah_connections`, `ari_days`, `reservations`, `reservation_nights`, `otb_snapshots`; nightly snapshot; pickup and STLY.
- Pages on real data: Today (OTB, pickup, next 14 nights), Rate calendar (BAR, rooms left, restrictions), Pace & pickup, Channel mix, Cancellations report, Pickup report, Data sources STAAH panel.
- **Exit:** 4.0 acceptance (7 days of bookings within 15 minutes; calendar matches STAAH).

### Phase 2: Rate shop live (1.5 to 2 weeks)
- Refactor `mmt_endpoint/mmt_scraper.py` into an importable library (CLI kept); proxy settings into server secrets.
- Rate-shop worker on the server: canary, schedule, daily request cap, cooldown handling, `rate_shop` + `rate_shop_runs` tables.
- YAML compset import into the DB (cross-check against the compset list in STAAH RatesTalk).
- Compset & parity page, compset part of the calendar drawer, parity actions on Today.
- Ingest API (`/api/ingest/rates`) for the Agoda native collector while it still needs a phone.
- Phase 2b: HTTP-only Agoda path; Booking.com + direct website own-price scrape.
- **Exit:** 7 days of uninterrupted daily MMT rate shop for all live hotels, run from the server; parity issues match manual checks.

### Phase 3: Forecast, recommendations, rate tasks, night audit (2.5 to 3 weeks)
- Night audit pre-filled from STAAH bookings; front desk booking form for bookings that do not reach STAAH; Daily flash report.
- Booking-curve forecast from STAAH history; event detector.
- Recommendations job; calendar recommendations; drawer breakdown with timestamps.
- Rate tasks tab (STAAH batches), verification by STAAH read-back, rate log (including changes made directly in STAAH), restrictions; Apply all.
- Group quote with saved quotes and won-block reservations.
- **Exit:** for 2 weeks, every accepted change is verified in STAAH within the day, and night audits reconcile with STAAH bookings.

### Phase 3b: One-click apply through the Partner API (about 1 week)
- Credentials for a user with update access; "Apply" sends rate and restriction changes through the Partner API update endpoint, then the read-back verifies them; approval rules (GM over 15% needs revenue manager) enforced before sending.
- Rate tasks kept only for hotels not on STAAH.
- **Exit:** every accepted change goes live from Revenue Desk and is verified within minutes; internal web endpoints no longer used anywhere.

### Phase 4: Money left on table, owner report, compset index (1.5 weeks)
- Leak job and page; monthly owner report; compset index with ARI and availability index; pace & forecast report.
- **Exit:** owner report for the first full month signed off by the revenue manager.

### Phase 5: Reputation and OTA content (2.5 weeks)
- Review scrapers (MMT, Agoda, Booking.com), Google Business Profile OAuth, AI drafts and themes, posting workflow and verification.
- Listing scraper, rules engine, auto-resolving checklist.
- **Exit:** every new review in the inbox within an hour; weekly content score per channel.

### Phase 6: Delivery and alerts (1 week)
- SMTP + PDF/Excel exports, report schedules, WhatsApp Cloud API, alert rules (price moved 10% from recommendation, 1–3 star review, missing night audit, stale rate shop, scraper blocked).
- Invites and password reset by email.
- **Exit:** scheduled reports arrive for 7 days with no manual step.

### Phase 7: Production hardening (1 week, then ongoing)
- Deploy: API + worker + Postgres on a VPS (Docker Compose), HTTPS, daily DB backups with restore test, Sentry error tracking, uptime checks, log retention.
- Security: strong `RD_JWT_SECRET`, secrets in env/vault (IMAP passwords encrypted at rest), rate limiting on login, per-org data isolation tests, ingest API key rotation, proxy credentials only in server secrets.
- Scraper operations: dashboard of block/cooldown events, request budgets per OTA account, runbook links (`mmt_endpoint/MAINTENANCE_AND_INCIDENT_RUNBOOK.md`, `agoda_endpoint/OPERATIONS.md`).
- Optional, by decision only: extranet automation for rate tasks.

---

## 9. API surface to add (summary)

```
POST /api/ingest/rates              external collectors (Agoda native while needed) → rate_shop rows (API key)
POST /api/ingest/health             external collectors → run status, cooldowns
GET  /api/hotels/{id}/rate-shop/runs        run history, priced_ratio, blocked_until
POST /api/hotels/{id}/rate-shop/refresh     queue a refresh (nights, channels)

GET/PUT  /api/hotels/{id}/staah                connection (mode, credentials); POST /api/hotels/{id}/staah/sync (now)
GET      /api/hotels/{id}/staah/status         last syncs, nights covered, errors, token expiry
GET/PUT  /api/hotels/{id}/settings/{profile|room-types|channels|compset|budget|events|pricing|voice}
POST     /api/hotels/{id}/compset/import-yaml
GET/POST /api/hotels/{id}/reservations       PATCH/DELETE /api/hotels/{id}/reservations/{rid}
GET/POST /api/hotels/{id}/night-audits
POST     /api/hotels/{id}/imports            (upload, mapping, preview, commit)
GET/PUT  /api/hotels/{id}/inbox              connection; GET unparsed emails; POST assign
GET      /api/hotels/{id}/rate-tasks         PATCH /api/hotels/{id}/rate-tasks/{tid}
POST     /api/hotels/{id}/days/{date}/rate   (now creates rate_plan_days + tasks)
GET/POST /api/hotels/{id}/group-quotes       PATCH status
GET/POST /api/hotels/{id}/report-schedules   GET /api/hotels/{id}/reports/{r}/export?fmt=pdf|xlsx|csv
POST     /api/hotels/{id}/reviews/{rid}/draft | approve | mark-posted
GET      /api/hotels/{id}/data-health
```

Existing read endpoints (today, calendar, pace, compset, channels, leak, group, reports, reputation, ota) keep their response shapes so the React pages change little; only their data source changes from the generator to the DB.

---

## 10. Decisions and inputs needed from us

1. **Pilot hotels:** which 2 to 3 STAAH hotels go live first (The Lagoona Resort, Lonavala is mapped already).
2. **Ask STAAH to enable the Third Party Partner API** (and **Support Booking**) for the pilot properties, or for the whole group (one credential for all hotels). It already exists inside STAAH Max (`/hotel/partner-api-access`); it covers ARI read, ARI write and booking pull. Ask also: exact endpoint docs/PDF, any cost, booking-pull history limit, and whether a ReviewMinder API exists.
3. **Server with a fixed IP** to put on STAAH's approved IP list, and a STAAH user with view-only access for the credentials (a second user with update access later, for one-click apply).
4. **Walk-ins in STAAH:** confirm per hotel whether PMS (e.g. WINHMS) bookings reach STAAH; if not, who enters them in Revenue Desk.
5. **Who does the night audit** at each hotel, and by what time.
6. **Who enters rate tasks in STAAH** until the official API, and the maximum acceptable delay.
7. **Scraper capacity:** residential India proxy plan for the server (bandwidth, sticky sessions), the daily request cap per OTA, and whether Agoda parity is needed early or can wait for the HTTP-only path.
8. **Google Business Profile access** from each owner (for reviews and replies), unless the ReviewMinder API covers it.
9. **Server:** where the API, worker and Postgres run (VPS provider), and the email domain for sending reports.
10. **WhatsApp:** whether to register a WhatsApp Business number.
11. **Hotels not on STAAH:** whether to support them now (emails + exports) or later.
