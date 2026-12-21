"""Property templates, ported from the MVP (index.html).

Everything here is JSON-serialisable so it can live in Hotel.config.
Months are 1-based (Jan = 1). Days of week follow JS: Sun = 0 .. Sat = 6.
Season rules are [month, from_day, to_day, uplift]; first match wins.
"""

from datetime import date, timedelta


def _range(a: str, b: str, name: str, w: float) -> list:
    out, d, end = [], date.fromisoformat(a), date.fromisoformat(b)
    while d <= end:
        out.append([d.isoformat(), name, w])
        d += timedelta(days=1)
    return out


def _aravali_events():
    e = [[k, "Wedding date", 0.16] for k in ["2026-11-21", "2026-11-22", "2026-11-26", "2026-12-04", "2026-12-05", "2026-12-11", "2027-01-22", "2027-02-05", "2027-02-10"]]
    e += _range("2026-12-21", "2026-12-30", "Shilpgram Utsav", 0.08)
    e += [["2026-12-24", "Christmas Eve", 0.12], ["2026-12-25", "Christmas", 0.16], ["2026-12-31", "New Year's Eve", 0.34], ["2027-01-01", "New Year", 0.14],
          ["2027-01-24", "Republic Day long weekend", 0.12], ["2027-01-25", "Republic Day long weekend", 0.14], ["2027-01-26", "Republic Day", 0.1], ["2027-02-14", "Valentine's Day", 0.1]]
    return e


def _marina_events():
    e = [[k, "Destination wedding", 0.12] for k in ["2026-11-28", "2026-12-12", "2027-01-30"]]
    e += _range("2026-12-27", "2026-12-29", "Music festival weekend", 0.15)
    e += _range("2027-02-06", "2027-02-09", "Goa Carnival", 0.12)
    e += [["2026-12-24", "Christmas Eve", 0.14], ["2026-12-25", "Christmas", 0.18], ["2026-12-31", "New Year's Eve", 0.36], ["2027-01-01", "New Year", 0.16],
          ["2027-01-25", "Republic Day long weekend", 0.12], ["2027-01-26", "Republic Day", 0.1], ["2027-02-14", "Valentine's Day", 0.12]]
    return e


def _skyline_events():
    e = _range("2026-11-24", "2026-11-26", "Tech conference at exhibition centre", 0.18)
    e += _range("2027-01-19", "2027-01-21", "Startup summit", 0.2)
    e += _range("2027-02-09", "2027-02-11", "Aerospace trade show", 0.2)
    e += [["2026-12-25", "Christmas", -0.1], ["2027-01-26", "Republic Day", -0.12]]
    return e


def _skyline_hist():
    e = [["2026-09-14", "Ganesh Chaturthi", -0.15]]
    e += _range("2026-09-22", "2026-09-24", "Industry expo", 0.22)
    e += _range("2026-10-13", "2026-10-15", "Tech conference", 0.2)
    e += _range("2026-10-19", "2026-10-21", "Dussehra holidays", -0.2)
    e += _range("2026-11-06", "2026-11-10", "Diwali week", -0.25)
    return e


TEMPLATES: dict[str, dict] = {
    "aravali": {
        "name": "Hotel Aravali Grand", "city": "Udaipur", "kind": "Heritage leisure hotel", "seed": 20261117, "score": 4.4,
        "roomtypes": [{"name": "Deluxe", "cap": 20, "diff": 0}, {"name": "Premium Lake View", "cap": 16, "diff": 1500}, {"name": "Heritage Suite", "cap": 6, "diff": 5500}],
        "floor": 4999, "ceil": 14999, "hi_days": [5, 6], "lo_days": [], "mlos_dow": 6,
        "comp": [{"name": "Moonstone Haveli", "base": 7200, "score": 4.6}, {"name": "Fateh Lakeside Inn", "base": 6000, "score": 4.1}, {"name": "Courtyard Nine", "base": 7800, "score": 4.5},
                 {"name": "Pichola Terrace Hotel", "base": 6700, "score": 4.2}, {"name": "Sajjan Garden Retreat", "base": 6400, "score": 4.3}],
        "budget": {"10": {"occ": 0.58, "adr": 5900}, "11": {"occ": 0.6, "adr": 5900}, "12": {"occ": 0.72, "adr": 7300}, "1": {"occ": 0.66, "adr": 6800}, "2": {"occ": 0.62, "adr": 6600}},
        "season": {"rules": [[12, 20, 31, 0.14], [12, 1, 19, 0.07], [1, 1, 4, 0.12], [1, 5, 31, 0.04], [2, 1, 29, 0.03]], "default": 0},
        "bar": {"lo": 5999, "hi": 6499, "month": {"8": 1, "9": 1, "10": 1, "11": 1, "12": 1.16, "1": 1.08, "2": 1.08},
                "peak": {"2026-12-31": 12999, "2026-12-24": 9499, "2026-12-25": 9499, "2026-12-26": 9499, "2026-12-27": 9499, "2026-12-28": 9499, "2026-12-29": 9499, "2026-12-30": 9499, "2027-01-01": 9499, "2027-01-02": 9499}},
        "events": _aravali_events(),
        "channels": [{"n": "MakeMyTrip", "share": 0.30, "adr": 6450, "comm": 0.20, "t": "Standalone hotel contract"}, {"n": "Booking.com", "share": 0.19, "adr": 6820, "comm": 0.15, "t": "Base commission"},
                     {"n": "Goibibo", "share": 0.10, "adr": 6300, "comm": 0.20, "t": "Same contract as MakeMyTrip"}, {"n": "Agoda", "share": 0.09, "adr": 6150, "comm": 0.15, "t": "Base commission"},
                     {"n": "Direct website", "share": 0.12, "adr": 6990, "comm": 0.02, "t": "Payment gateway fee"}, {"n": "Phone & walk-in", "share": 0.12, "adr": 6600, "comm": 0, "t": "No fee"},
                     {"n": "Travel agents", "share": 0.08, "adr": 5600, "comm": 0.10, "t": "Agent commission"}],
        "lead": [0.28, 0.19, 0.17, 0.18, 0.11, 0.07],
        "group": {"name": "Sharma wedding", "arr": "2026-12-04", "nights": 2, "rooms": 18, "rate": 5500, "fnb": 1800},
        "hist_season": [0, 0, 0, 0, 0, 0, 0, -0.14, -0.1, 0, 0.03, 0],
        "hist_events": [["2026-10-17", "Navratri weekend", 0.1], ["2026-10-20", "Dussehra", 0.12], ["2026-10-29", "Wedding date", 0.16], ["2026-11-06", "Diwali long weekend", 0.16],
                        ["2026-11-07", "Diwali long weekend", 0.26], ["2026-11-08", "Diwali", 0.22], ["2026-11-14", "Wedding date", 0.16]],
        "past_group": {"name": "Mehta wedding", "arr": "2026-11-06", "nights": 2, "rooms": 20, "rate": 5200}, "parity_bookings": 41,
        "themes": [["Location", 64, 4], ["Staff & service", 51, 9], ["View", 47, 2], ["Food & breakfast", 33, 8], ["Room cleanliness", 18, 14], ["Check-in speed", 6, 11], ["Wi-Fi", 3, 9]],
        "theme_note": "Cleanliness and check-in speed cost you the most. Fixing these is worth more than any price change.",
        "reviews": [
            {"src": "MakeMyTrip", "stars": 5, "name": "Ritika S.", "mins": 18, "text": "Sunset view from the room was beautiful. Breakfast spread was great and Mahesh at the front desk helped us book a boat ride.", "status": "auto", "reply": "Dear Ritika, thank you for staying with us. We're glad you enjoyed the sunset from your room and the breakfast. We'll pass your kind words on to Mahesh. We hope to welcome you back soon."},
            {"src": "Google", "stars": 2, "name": "Arjun M.", "mins": 60, "text": "Check-in took almost 40 minutes on a Saturday afternoon. Room was fine but the wait was frustrating after a long drive.", "status": "pending", "reply": "Dear Arjun, thank you for your feedback, and we're sorry about the long wait at check-in. That isn't the welcome we want after a long drive. We are adding a second desk on busy weekend afternoons, and we'd be glad to make your next arrival smoother."},
            {"src": "MakeMyTrip", "stars": 3, "name": "Neha & Karan", "mins": 180, "text": "Location is perfect. But the bathroom was not clean when we arrived and we had to call housekeeping twice.", "status": "pending", "flag": "Cleanliness", "reply": "Dear Neha and Karan, thank you for sharing this. We're sorry the bathroom wasn't ready on arrival. Our housekeeping manager is reviewing the room checks for your stay. We're glad you liked the location and hope to host you again."},
            {"src": "Booking.com", "stars": 5, "name": "Thomas W.", "mins": 300, "text": "Lovely heritage feel, very helpful staff, and the rooftop restaurant has the best view of the lake.", "status": "auto", "reply": "Dear Thomas, thank you for your lovely review. We're delighted you enjoyed the heritage feel and the view from our rooftop restaurant. We look forward to welcoming you back."},
            {"src": "MakeMyTrip", "stars": 1, "name": "Vikas G.", "mins": 1440, "text": "Booked with breakfast but was charged again at checkout. Want a refund.", "status": "pending", "flag": "Billing / refund", "reply": "Dear Vikas, we're sorry about the breakfast charge at checkout. Our accounts team is checking your booking and will contact you directly within 24 hours."}],
        "ota": [{"n": "MakeMyTrip", "score": 82, "items": [["Add 6 photos of the Heritage Suite", False], ["Turn on 'Pay at hotel' for the Deluxe room", False], ["Add couple-friendly and local ID policy", True], ["Fill in breakfast timings", True]]},
                {"n": "Booking.com", "score": 91, "items": [["Add the rooftop restaurant as a facility", False], ["Upload a lake-view photo as the main image", True]]},
                {"n": "Agoda", "score": 74, "items": [["Room size missing for 2 room types", False], ["Description still mentions a closed spa", False], ["Remove the member discount causing rate disparity", False]]},
                {"n": "Google Business Profile", "score": 88, "items": [["Post this month's offer", False], ["Answer 3 unanswered questions", False], ["Connect free booking links to the direct website", True]]}],
    },
    "marina": {
        "name": "Casa Marina Resort", "city": "Candolim, Goa", "kind": "Beach resort", "seed": 9031, "score": 4.5,
        "roomtypes": [{"name": "Garden Room", "cap": 30, "diff": 0}, {"name": "Pool View", "cap": 24, "diff": 2000}, {"name": "Sea View Suite", "cap": 10, "diff": 7000}],
        "floor": 5999, "ceil": 24999, "hi_days": [5, 6], "lo_days": [], "mlos_dow": 6,
        "comp": [{"name": "Baga Sands Resort", "base": 8200, "score": 4.3}, {"name": "Coco Palms Retreat", "base": 7400, "score": 4.0}, {"name": "Sinquerim Bay Hotel", "base": 9500, "score": 4.6},
                 {"name": "Calangute Shore Inn", "base": 6800, "score": 3.9}, {"name": "Fort View Resort", "base": 8800, "score": 4.4}],
        "budget": {"10": {"occ": 0.55, "adr": 7400}, "11": {"occ": 0.64, "adr": 7900}, "12": {"occ": 0.8, "adr": 12200}, "1": {"occ": 0.72, "adr": 9600}, "2": {"occ": 0.68, "adr": 9000}},
        "season": {"rules": [[12, 20, 31, 0.26], [12, 1, 19, 0.12], [1, 1, 4, 0.2], [1, 5, 31, 0.08], [2, 1, 29, 0.05]], "default": 0.02},
        "bar": {"lo": 6999, "hi": 8499, "month": {"8": 0.85, "9": 0.85, "10": 0.92, "11": 1, "12": 1.3, "1": 1.15, "2": 1.1},
                "peak": {"2026-12-31": 22999, "2026-12-30": 17999, "2027-01-01": 17999, "2026-12-24": 15999, "2026-12-25": 15999, "2026-12-26": 15999, "2026-12-27": 15999, "2026-12-28": 15999, "2026-12-29": 15999, "2027-01-02": 14999}},
        "events": _marina_events(),
        "channels": [{"n": "MakeMyTrip", "share": 0.26, "adr": 9200, "comm": 0.18, "t": "Negotiated contract"}, {"n": "Booking.com", "share": 0.22, "adr": 9900, "comm": 0.18, "t": "15% base + 3% Preferred Partner"},
                     {"n": "Goibibo", "share": 0.08, "adr": 8900, "comm": 0.18, "t": "Same contract as MakeMyTrip"}, {"n": "Agoda", "share": 0.12, "adr": 9100, "comm": 0.15, "t": "Base commission"},
                     {"n": "Expedia", "share": 0.06, "adr": 10400, "comm": 0.18, "t": "Base commission"}, {"n": "Direct website", "share": 0.14, "adr": 10200, "comm": 0.02, "t": "Payment gateway fee"},
                     {"n": "Phone & walk-in", "share": 0.04, "adr": 9500, "comm": 0, "t": "No fee"}, {"n": "Travel agents", "share": 0.08, "adr": 7800, "comm": 0.10, "t": "Agent commission"}],
        "lead": [0.12, 0.13, 0.17, 0.24, 0.2, 0.14],
        "group": {"name": "Kapoor destination wedding", "arr": "2026-12-12", "nights": 2, "rooms": 30, "rate": 9000, "fnb": 3500},
        "hist_season": [0, 0, 0, 0, 0, 0, 0, -0.28, -0.22, -0.05, 0.02, 0],
        "hist_events": [["2026-10-02", "Gandhi Jayanti long weekend", 0.2], ["2026-10-03", "Gandhi Jayanti long weekend", 0.2], ["2026-10-20", "Dussehra", 0.08],
                        ["2026-11-06", "Diwali long weekend", 0.18], ["2026-11-07", "Diwali long weekend", 0.28], ["2026-11-08", "Diwali", 0.22]],
        "past_group": {"name": "Fintech company offsite", "arr": "2026-11-06", "nights": 2, "rooms": 26, "rate": 7000}, "parity_bookings": 63,
        "themes": [["Beach access", 58, 3], ["Pool", 49, 6], ["Staff & service", 44, 7], ["Food & bar", 36, 12], ["Room condition", 21, 13], ["Noise at night", 2, 10], ["Parking", 4, 8]],
        "theme_note": "Room condition and noise from the bar after 11 pm cost you the most in reviews.",
        "reviews": [
            {"src": "Booking.com", "stars": 5, "name": "Anna K.", "mins": 40, "text": "Two minutes to the beach, great pool and the staff remembered our names by day two.", "status": "auto", "reply": "Dear Anna, thank you for staying with us. We're so glad you enjoyed the pool and the short walk to the beach, and we'll share your kind words with the team. We hope to see you again."},
            {"src": "Google", "stars": 2, "name": "Rahul D.", "mins": 120, "text": "Music from the bar went on past midnight. Couldn't sleep in the Pool View room.", "status": "pending", "reply": "Dear Rahul, thank you for telling us, and we're sorry the music kept you awake. We're moving bar music indoors after 11 pm. We hope you'll give us another chance for a quieter stay."},
            {"src": "MakeMyTrip", "stars": 3, "name": "Sneha P.", "mins": 1440, "text": "Nice resort but AC in our room was leaking water and it took a day to fix.", "status": "pending", "flag": "Room maintenance", "reply": "Dear Sneha, thank you for your feedback. We're sorry the AC in your room wasn't fixed sooner. Our maintenance team now checks every room's AC before arrival. We're glad you enjoyed the resort."},
            {"src": "Agoda", "stars": 4, "name": "Daniel M.", "mins": 1500, "text": "Good breakfast and friendly staff. Parking is tight on weekends.", "status": "auto", "reply": "Dear Daniel, thank you for staying with us. We're happy you enjoyed breakfast and our team. We've noted your parking feedback for busy weekends. Hope to welcome you back."}],
        "ota": [{"n": "MakeMyTrip", "score": 86, "items": [["Add the 'Sea View Suite' 360° tour", False], ["List the Christmas brunch package", False], ["Add pet policy", True]]},
                {"n": "Booking.com", "score": 93, "items": [["Mark 'beachfront' distance as 150 m", True], ["Add airport transfer price", False]]},
                {"n": "Agoda", "score": 79, "items": [["Upload 8 new pool photos", False], ["Fix wrong check-in time (shows 2 pm, actual 1 pm)", False]]},
                {"n": "Google Business Profile", "score": 90, "items": [["Post the New Year's Eve party offer", False], ["Answer 5 unanswered questions", False]]}],
    },
    "skyline": {
        "name": "Skyline Business Hotel", "city": "Whitefield, Bengaluru", "kind": "City business hotel", "seed": 5507, "score": 4.3,
        "roomtypes": [{"name": "Executive", "cap": 50, "diff": 0}, {"name": "Club Room", "cap": 30, "diff": 1800}, {"name": "Suite", "cap": 8, "diff": 6000}],
        "floor": 3999, "ceil": 13999, "hi_days": [1, 2, 3, 4], "lo_days": [6, 0], "mlos_dow": -1,
        "comp": [{"name": "Tech Park Residency", "base": 5600, "score": 4.2}, {"name": "Orion Suites Whitefield", "base": 6400, "score": 4.4}, {"name": "ITPL Grand", "base": 5200, "score": 3.9},
                 {"name": "Brookfield Inn", "base": 4800, "score": 4.0}, {"name": "Marathahalli Business Hotel", "base": 5000, "score": 4.1}],
        "budget": {"10": {"occ": 0.72, "adr": 5700}, "11": {"occ": 0.7, "adr": 5500}, "12": {"occ": 0.56, "adr": 5000}, "1": {"occ": 0.68, "adr": 5600}, "2": {"occ": 0.74, "adr": 5900}},
        "season": {"rules": [[12, 20, 31, -0.22], [12, 1, 19, 0.02], [1, 1, 3, -0.2], [1, 4, 31, 0.05], [2, 1, 29, 0.07]], "default": 0.04},
        "bar": {"lo": 4499, "hi": 5999, "month": {"11": 1, "12": 0.95, "1": 1.02, "2": 1.05}, "peak": {}},
        "events": _skyline_events(),
        "channels": [{"n": "Corporate contracts", "share": 0.30, "adr": 5200, "comm": 0, "t": "Negotiated rate, no fee"}, {"n": "MakeMyTrip (myBiz)", "share": 0.16, "adr": 5600, "comm": 0.18, "t": "Negotiated contract"},
                     {"n": "Booking.com", "share": 0.14, "adr": 5800, "comm": 0.15, "t": "Base commission"}, {"n": "Agoda", "share": 0.08, "adr": 5400, "comm": 0.15, "t": "Base commission"},
                     {"n": "Goibibo", "share": 0.06, "adr": 5500, "comm": 0.18, "t": "Same contract as MakeMyTrip"}, {"n": "Direct website", "share": 0.10, "adr": 5900, "comm": 0.02, "t": "Payment gateway fee"},
                     {"n": "Travel management companies", "share": 0.16, "adr": 5300, "comm": 0.08, "t": "TMC commission"}],
        "lead": [0.38, 0.24, 0.16, 0.12, 0.07, 0.03],
        "group": {"name": "Nexora Tech sales offsite", "arr": "2026-11-24", "nights": 3, "rooms": 40, "rate": 4500, "fnb": 1500},
        "hist_season": [0, 0, 0, 0, 0, 0, 0, 0.02, 0.04, 0.02, 0, 0],
        "hist_events": _skyline_hist(),
        "past_group": {"name": "Pharma sales conference", "arr": "2026-10-13", "nights": 3, "rooms": 45, "rate": 4200}, "parity_bookings": 38,
        "themes": [["Location for offices", 61, 3], ["Wi-Fi", 42, 9], ["Staff & service", 40, 6], ["Breakfast", 29, 7], ["Airport transfer", 5, 12], ["Room size", 8, 10], ["Gym", 6, 8]],
        "theme_note": "Airport transfers and room size get the most complaints. Corporate guests also mention Wi-Fi often, so keep it fast.",
        "reviews": [
            {"src": "Google", "stars": 5, "name": "Karthik R.", "mins": 25, "text": "Walking distance to my office in ITPL. Fast Wi-Fi and quiet rooms, perfect for a work week.", "status": "auto", "reply": "Dear Karthik, thank you for staying with us. We're glad the location, Wi-Fi and quiet rooms made your work week easier. We look forward to your next trip."},
            {"src": "MakeMyTrip", "stars": 2, "name": "Pooja S.", "mins": 120, "text": "Airport cab never showed up and I missed a meeting. Had to take an auto.", "status": "pending", "flag": "Service failure", "reply": "Dear Pooja, we're very sorry the airport transfer didn't arrive and that it cost you a meeting. Our front office manager is looking into what went wrong and will contact you directly."},
            {"src": "Booking.com", "stars": 4, "name": "James L.", "mins": 360, "text": "Clean and efficient. Club room was worth the upgrade for the lounge.", "status": "auto", "reply": "Dear James, thank you for your review. We're glad you enjoyed the Club Room and the lounge. Hope to host you again on your next visit."},
            {"src": "Agoda", "stars": 3, "name": "Arvind K.", "mins": 1440, "text": "Executive room is quite small for the price. Breakfast was good.", "status": "pending", "reply": "Dear Arvind, thank you for your feedback. We're sorry the Executive room felt small; for longer stays our Club Rooms offer more space. We're glad you enjoyed breakfast."}],
        "ota": [{"n": "MakeMyTrip (myBiz)", "score": 84, "items": [["Add GST invoice and corporate billing details", True], ["List meeting room capacity", False]]},
                {"n": "Booking.com", "score": 88, "items": [["Add 'Business centre' and desk to room facilities", False]]},
                {"n": "Agoda", "score": 76, "items": [["Room size missing for Executive room", False], ["Add airport transfer price", False]]},
                {"n": "Google Business Profile", "score": 92, "items": [["Add weekday corporate rate offer", False], ["Answer 2 unanswered questions", False]]}],
    },
}

TEMPLATE_LABELS = {"aravali": "Heritage leisure hotel", "marina": "Beach resort", "skyline": "City business hotel"}
