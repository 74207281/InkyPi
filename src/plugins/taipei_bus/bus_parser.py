"""Pure helpers for the Taipei City and New Taipei City bus open data feeds (臺北市公車動態資訊).

The Taipei City Government publishes, for each of the two cities, keyless, gzip-compressed JSON snapshots:

    GetEstimateTime.gz  live ETA per (route, stop), refreshed every ~20 s
    GetStop.gz          every stop of every route (name, direction, sequence, location)
    GetRoute.gz         route list (name, departure / destination terminals)

Each file is ``{"EssentialInfo": {..., "UpdateTime": "2026/12/03 15:08:00"}, "BusInfo": [...]}``.

EstimateTime is in seconds; negative values are status codes:
    -1 尚未發車  -2 交管不停靠  -3 末班車已過  -4 今日未營運

Everything here is free of network access so it can be unit tested.
"""
import gzip
import json
import re

from plugins.taipei_bus import tdx_parser

FEED_BASE = "https://tcgbusfs.blob.core.windows.net/"
# entry "source" -> (feed folder, label on the display). Taipei entries have no source.
CITY_FEEDS = {
    "": ("blobbus", "台北"),
    "NewTaipei": ("ntpcbus", "新北"),
}


def feed_url(source, name):
    return f"{FEED_BASE}{CITY_FEEDS[source][0]}/{name}.gz"


def source_of(entry):
    return entry.get("source") or ""


def is_tdx(entry):
    return source_of(entry) in tdx_parser.SOURCES


def source_label(source):
    return (CITY_FEEDS.get(source) or tdx_parser.SOURCES[source])[1]


STATUS_TEXT = {
    -1: "尚未發車",
    -2: "交管不停靠",
    -3: "末班已過",
    -4: "今日未營運",
}

ARRIVING_SECONDS = 60       # under this: 進站中
APPROACHING_SECONDS = 180   # under this: 將到站


def decode_feed(raw):
    """bytes (gzip or plain) -> (records list, update time string or None)."""
    if raw[:2] == b"\x1f\x8b":
        raw = gzip.decompress(raw)
    try:
        data = json.loads(raw.decode("utf-8-sig"))
    except ValueError:
        raise RuntimeError("Taipei bus data feed returned an unrecognised response.")
    if not isinstance(data, dict) or not isinstance(data.get("BusInfo"), list):
        raise RuntimeError("Taipei bus data feed returned an unrecognised response.")
    update_time = (data.get("EssentialInfo") or {}).get("UpdateTime")
    return data["BusInfo"], update_time


def _int(value, default=None):
    try:
        return int(str(value).strip())
    except (TypeError, ValueError):
        return default


def build_estimate_index(records):
    """{(route_id, stop_id): seconds} from GetEstimateTime records."""
    index = {}
    for r in records:
        route_id, stop_id, seconds = _int(r.get("RouteID")), _int(r.get("StopID")), _int(r.get("EstimateTime"))
        if route_id is None or stop_id is None or seconds is None:
            continue
        index[(route_id, stop_id)] = seconds
    return index


def format_eta(seconds):
    """Seconds / status code -> (display text, state).

    state is one of: arriving, approaching, minutes, inactive, unknown.
    """
    if seconds is None:
        return "--", "unknown"
    if seconds < 0:
        return STATUS_TEXT.get(seconds, "--"), "inactive"
    if seconds < ARRIVING_SECONDS:
        return "進站中", "arriving"
    if seconds < APPROACHING_SECONDS:
        return "將到站", "approaching"
    return f"{seconds // 60} 分", "minutes"


def _sort_key(row):
    s = row["seconds"]
    if s is None:
        return (2, 0)
    if s < 0:
        return (1, -s)  # inactive after live buses, grouped by status
    return (0, s)


def build_rows(entries, estimates, sort_by_eta=True):
    """Combine saved watch entries with live ETAs.

    entries: list of dicts saved by the settings page
        {routeId, routeName, stopId, stopName, goBack, dest}
        plus "source" (a CITY_FEEDS or tdx_parser.SOURCES key) for buses outside Taipei City
    estimates: {(route_id, stop_id): seconds} for Taipei, {(source, (route_id, stop_id)): seconds} for
        New Taipei, {(source, tdx_parser.pair_of(entry)): seconds} for TDX
    """
    rows = []
    for e in entries:
        source = source_of(e)
        if is_tdx(e):
            key = tdx_parser.pair_of(e)
        else:
            key = (_int(e.get("routeId")), _int(e.get("stopId")))
        seconds = estimates.get((source, key) if source else key)
        text, state = format_eta(seconds)
        rows.append({
            "route": str(e.get("routeName") or "").strip() or "?",
            "stop": str(e.get("stopName") or "").strip(),
            "source": source_label(source),
            "dest": str(e.get("dest") or "").strip(),
            "seconds": seconds,
            "eta": text,
            "state": state,
        })
    if sort_by_eta:
        rows.sort(key=_sort_key)
    return rows


def parse_entries(value):
    """The settings page stores entries as a JSON string; tolerate a list too."""
    if isinstance(value, list):
        data = value
    else:
        try:
            data = json.loads(value or "[]")
        except ValueError:
            return []
    if not isinstance(data, list):
        return []
    return [e for e in data if isinstance(e, dict) and _valid_entry(e)]


def _valid_entry(e):
    source = source_of(e)
    if not isinstance(source, str) or (source not in CITY_FEEDS and source not in tdx_parser.SOURCES):
        return False
    if is_tdx(e):
        return (tdx_parser.valid_uid(e.get("routeId"))
                and tdx_parser.valid_uid(e.get("stopId")))
    return _int(e.get("routeId")) is not None and _int(e.get("stopId")) is not None


def format_update_time(value):
    """'2026/12/03 15:08:00' -> '15:08'."""
    m = re.search(r"(\d{1,2}):(\d{2})", str(value or ""))
    return f"{int(m.group(1)):02d}:{m.group(2)}" if m else ""


# ----------------------------------------------------------------------
# Catalog helpers used by the settings page (route / stop lookup)
# ----------------------------------------------------------------------

def build_route_index(route_records):
    """Deduplicate GetRoute records (one row per path variant) -> {route_id: info}."""
    routes = {}
    for r in route_records:
        rid = _int(r.get("Id"))
        if rid is None or rid in routes:
            continue
        routes[rid] = {
            "id": rid,
            "name": str(r.get("nameZh") or "").strip(),
            "departure": str(r.get("departureZh") or "").strip(),
            "destination": str(r.get("destinationZh") or "").strip(),
        }
    return routes


def direction_label(route, go_back):
    """去程 (0) heads to the destination terminal, 返程 (1) back to the departure terminal."""
    if not route:
        return ""
    return route["destination"] if str(go_back) == "0" else route["departure"]


def search_routes(routes, query, limit=30):
    q = normalize(query)
    if not q:
        return []
    matches = [r for r in routes.values() if q in normalize(r["name"])]
    # exact match first, then prefix match, then shortest name
    matches.sort(key=lambda r: (normalize(r["name"]) != q, not normalize(r["name"]).startswith(q),
                                len(r["name"]), r["name"]))
    return matches[:limit]


def route_stops(stop_records, routes, route_id):
    """Both directions of one route, stops in sequence order."""
    route_id = _int(route_id)
    route = routes.get(route_id)
    directions = {}
    for s in stop_records:
        if _int(s.get("routeId")) != route_id:
            continue
        go_back = str(s.get("goBack"))
        directions.setdefault(go_back, []).append({
            "id": _int(s.get("Id")),
            "name": str(s.get("nameZh") or "").strip(),
            "seq": _int(s.get("seqNo"), 0),
        })
    result = []
    for go_back in sorted(directions):
        stops = sorted(directions[go_back], key=lambda x: x["seq"])
        result.append({"goBack": go_back, "dest": direction_label(route, go_back), "stops": stops})
    return result


def normalize(name):
    return re.sub(r"\s+", "", str(name or "")).replace("臺", "台").lower()


def search_stops(stop_records, routes, query, limit=20):
    """Physical stops (grouped by stopLocationId) whose name contains `query`,
    each with every route/direction that serves it."""
    q = normalize(query)
    if not q:
        return []
    locations = {}
    for s in stop_records:
        name = str(s.get("nameZh") or "").strip()
        if q not in normalize(name):
            continue
        loc_id = _int(s.get("stopLocationId"))
        key = loc_id if loc_id is not None else f"{name}|{s.get('address')}"
        loc = locations.setdefault(key, {
            "name": name,
            "address": str(s.get("address") or "").strip(),
            "routes": [],
        })
        route = routes.get(_int(s.get("routeId")))
        if not route:
            continue
        loc["routes"].append({
            "routeId": route["id"],
            "routeName": route["name"],
            "stopId": _int(s.get("Id")),
            "stopName": name,
            "goBack": str(s.get("goBack")),
            "dest": direction_label(route, s.get("goBack")),
        })
    result = [loc for loc in locations.values() if loc["routes"]]
    for loc in result:
        loc["routes"].sort(key=lambda r: (_route_sort_key(r["routeName"]), r["goBack"]))
    result.sort(key=lambda loc: (normalize(loc["name"]) != q, len(loc["name"]), loc["name"], loc["address"]))
    return result[:limit]


def _route_sort_key(name):
    """Numeric route names first in numeric order ('5' < '15' < '307'), then the rest."""
    m = re.match(r"(\d+)", name)
    return (0, int(m.group(1)), name) if m else (1, 0, name)
