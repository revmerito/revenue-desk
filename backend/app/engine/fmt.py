import math
from datetime import date

DOW = ["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]
MON = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
MONTH_FULL = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def jr(x: float) -> int:
    """JS Math.round (half up), not Python's banker's rounding."""
    return int(math.floor(x + 0.5))


def x99(v: float) -> int:
    return jr(v / 100) * 100 - 1


def clamp(v, a, b):
    return max(a, min(b, v))


def js_dow(d: date) -> int:
    return (d.weekday() + 1) % 7


def fmt_d(d: date) -> str:
    return f"{DOW[js_dow(d)]} {d.day} {MON[d.month - 1]}"


def short_d(d: date) -> str:
    return f"{d.day} {MON[d.month - 1]}"


def _group_in(n: int) -> str:
    s = str(n)
    if len(s) <= 3:
        return s
    head, tail = s[:-3], s[-3:]
    parts = []
    while len(head) > 2:
        parts.insert(0, head[-2:])
        head = head[:-2]
    if head:
        parts.insert(0, head)
    return ",".join(parts) + "," + tail


def inr(n: float) -> str:
    return ("−" if n < 0 else "") + "₹" + _group_in(abs(jr(n)))


def lakh(n: float) -> str:
    return ("−" if n < 0 else "") + "₹" + f"{abs(n) / 1e5:.1f}" + "L"


def pct(n: float) -> str:
    return f"{jr(n * 100)}%"


def sgn(n: float) -> str:
    return "+" if n > 0 else ""


def ordn(n: int) -> str:
    return f"{n}{'st' if n == 1 else 'nd' if n == 2 else 'rd' if n == 3 else 'th'}"


def plural(n: int, one: str, many: str) -> str:
    return one if n == 1 else many
