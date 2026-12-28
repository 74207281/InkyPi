"""TDX lookups for the bus plugin, cached so the free monthly points last."""
import json
import logging
import os
import threading
import time
from datetime import datetime

from plugins.taipei_bus import tdx_parser
from utils.tdx_client import TAIPEI, TdxError, get_tdx_client, is_configured

logger = logging.getLogger(__name__)

MIN_REFRESH = 55                    # seconds before the same stops are asked for again
CATALOG_TTL = 14 * 24 * 3600        # routes and stops change rarely
CATALOG_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))),
                            "config", "tdx_catalog.json")

_lock = threading.Lock()
_fetch_lock = threading.Lock()      # the display and settings page must not pay for the same update twice
_catalog = None
_live = {}      # (source, pair) -> (seconds, fetched at)


def _suffix(source):
    if source not in tdx_parser.SOURCES:
        raise ValueError(f"Unknown bus source: {source}")
    return tdx_parser.SOURCES[source][0]


def _cached_catalog(key, load):
    """load() memoised on disk, so a restart does not cost points. Falls back to an old copy."""
    global _catalog
    with _lock:
        if _catalog is None:
            try:
                with open(CATALOG_FILE, encoding="utf-8") as f:
                    data = json.load(f)
                _catalog = data if isinstance(data, dict) else {}
            except (OSError, ValueError):
                _catalog = {}
        hit = _catalog.get(key)
    if hit and time.time() - hit[0] < CATALOG_TTL:
        return hit[1]
    try:
        value = load()
    except TdxError:
        if hit:
            return hit[1]
        raise
    if value:
        with _lock:
            _catalog[key] = [time.time(), value]
            tmp = CATALOG_FILE + ".tmp"
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(_catalog, f, ensure_ascii=False)
                os.replace(tmp, CATALOG_FILE)
            except OSError as e:
                logger.warning(f"Could not save the TDX route cache: {e}")
    return value


def routes(source):
    path = f"Bus/Route/{_suffix(source)}"
    return _cached_catalog(f"routes:{source}", lambda: tdx_parser.build_route_index(get_tdx_client().get(
        path, {"$select": "RouteUID,RouteName,DepartureStopNameZh,DestinationStopNameZh"})))


def route_stops(source, route_uid):
    path = f"Bus/StopOfRoute/{_suffix(source)}"
    if not tdx_parser.valid_uid(route_uid):
        raise ValueError("Invalid route.")
    return _cached_catalog(f"stops:{source}:{route_uid}", lambda: tdx_parser.route_stops(get_tdx_client().get(
        path, {"$select": "RouteUID,SubRouteName,Direction,Stops", "$filter": f"RouteUID eq '{route_uid}'"})))


def _fetched_at(source, pairs):
    return min(_live.get((source, p), (None, 0))[1] for p in pairs)


def _fetch(source, pairs):
    records = get_tdx_client().get(f"Bus/EstimatedTimeOfArrival/{_suffix(source)}", {
        "$select": "RouteUID,StopUID,Direction,EstimateTime,StopStatus",
        "$filter": tdx_parser.estimate_filter(pairs)})
    now = time.time()
    for pair, seconds in tdx_parser.build_estimates(records, pairs).items():
        _live[(source, pair)] = (seconds, now)


def estimates(entries, mode, start=0, end=0):
    """Arrival times for TDX entries -> ({(source, pair): seconds}, 'HH:MM' data time, error or None).

    mode: "paced"   update if the monthly points allow, within the hours start-end (display)
          "force"   update now unless the data is under a minute old (settings page button)
          "cached"  never call TDX (settings page load)
    One call covers every watched stop of a source.
    """
    by_source = {}
    for e in entries:
        by_source.setdefault(e["source"], set()).add(tdx_parser.pair_of(e))
    error = None
    if mode != "cached" and not is_configured():
        error = TdxError("TDX API key is not set. Add TDX_CLIENT_ID and TDX_CLIENT_SECRET on the API Keys page.")
    elif mode != "cached":
        # Oldest first, so sources take turns when only one call is allowed
        with _fetch_lock:
            for source in sorted(by_source, key=lambda s: _fetched_at(s, by_source[s])):
                if time.time() - _fetched_at(source, by_source[source]) < MIN_REFRESH:
                    continue
                if mode == "paced" and not get_tdx_client().may_poll(start, end):
                    continue
                try:
                    _fetch(source, by_source[source])
                except TdxError as e:
                    logger.error(f"TDX update failed for {source}: {e}")
                    error = e

    now, result, times = time.time(), {}, []
    for source, pairs in by_source.items():
        for pair in pairs:
            seconds, fetched = _live.get((source, pair), (None, 0))
            result[(source, pair)] = tdx_parser.age_estimate(seconds, now - fetched)
            if fetched:
                times.append(fetched)
    # Several sources can differ in age; report the oldest
    updated = datetime.fromtimestamp(min(times), TAIPEI).strftime("%H:%M") if times else ""
    return result, updated, error
