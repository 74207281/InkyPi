"""Pure helpers for TDX bus data (Keelung city buses and highway buses). No network access."""
import re

# source -> (TDX path suffix, label on the display)
SOURCES = {
    "Keelung": ("City/Keelung", "基隆"),
    "InterCity": ("InterCity", "公路"),
}

# TDX StopStatus -> the status codes bus_parser.format_eta understands
STATUS_CODES = {1: -1, 2: -2, 3: -3, 4: -4}

MAX_AGE = 45 * 60       # a reading older than this is not shown
GONE_AFTER = 60         # a bus this long past its estimate has left

_UID = re.compile(r"^[A-Za-z0-9_-]+$")


def valid_uid(value):
    return isinstance(value, str) and bool(_UID.match(value))


def pair_of(entry):
    return entry["routeId"], entry["stopId"], str(entry.get("goBack"))


def _name(value):
    return str((value or {}).get("Zh_tw") or "").strip()


def build_route_index(records):
    routes = {}
    for r in records:
        uid = r.get("RouteUID")
        if valid_uid(uid) and uid not in routes:
            routes[uid] = {
                "id": uid,
                "name": _name(r.get("RouteName")),
                "departure": str(r.get("DepartureStopNameZh") or "").strip(),
                "destination": str(r.get("DestinationStopNameZh") or "").strip(),
            }
    return routes


def route_stops(records):
    """StopOfRoute records of one route -> one item per sub-route and direction."""
    result, seen = [], set()
    for r in records:
        stops = [{"id": s.get("StopUID"), "name": _name(s.get("StopName")), "seq": s.get("StopSequence") or 0}
                 for s in r.get("Stops") or [] if valid_uid(s.get("StopUID"))]
        stops.sort(key=lambda s: s["seq"])
        direction = str(r.get("Direction"))
        key = (direction, tuple(s["id"] for s in stops))
        if not stops or key in seen:
            continue
        seen.add(key)
        result.append({"goBack": direction, "dest": stops[-1]["name"], "stops": stops,
                       "variant": _name(r.get("SubRouteName"))})
    result.sort(key=lambda d: (d["goBack"], d["variant"]))
    return result


def estimate_filter(pairs):
    """OData filter that returns only the watched stops, to keep responses small."""
    wanted = sorted({(route, stop) for route, stop, _ in pairs})
    return " or ".join(f"(RouteUID eq '{route}' and StopUID eq '{stop}')" for route, stop in wanted)


def _seconds(record):
    status = record.get("StopStatus")
    if status in STATUS_CODES:
        # With status 1 EstimateTime can be the time until departure, not arrival, so ignore it
        return STATUS_CODES[status]
    value = record.get("EstimateTime")
    return value if isinstance(value, int) and value >= 0 else None


def build_estimates(records, pairs):
    """{(route, stop, direction): seconds, status code or None} for every requested pair.

    TDX's Direction is the vehicle's, which can differ from the stop's, so it only decides
    between records when at least one matches.
    """
    result = {}
    for pair in pairs:
        route, stop, direction = pair
        rows = [r for r in records if r.get("RouteUID") == route and r.get("StopUID") == stop]
        rows = [r for r in rows if str(r.get("Direction")) == direction] or rows
        values = [v for v in map(_seconds, rows) if v is not None]
        live = [v for v in values if v >= 0]
        result[pair] = min(live) if live else max(values, default=None)
    return result


def age_estimate(seconds, age):
    """Count a reading down by its age (seconds); None once it says nothing useful."""
    if seconds is None or age > MAX_AGE:
        return None
    if seconds < 0:
        return seconds
    left = int(seconds - age)
    if left < -GONE_AFTER:
        return None
    return max(0, left)


def parse_time(value, default):
    """'06:30' -> minutes after midnight."""
    m = re.match(r"^(\d{1,2}):(\d{2})", str(value or ""))
    if not m or int(m.group(1)) > 23 or int(m.group(2)) > 59:
        return default
    return int(m.group(1)) * 60 + int(m.group(2))
