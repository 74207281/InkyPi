"""Bus arrival board (公車到站時間): Taipei, New Taipei and Keelung city buses and highway buses.

Taipei and New Taipei: Taipei City Government open data (no API key), see bus_parser.py; Keelung and highway
buses come from TDX (API key, limited monthly points), see tdx_bus.py.
The settings page stores the watched (route, direction, stop) entries as a
JSON string in the `entries` setting; it looks routes and stops up through
`handle_api`, served by blueprints/plugin.py at /plugin/taipei_bus/api/<action>.
"""
import logging
import threading
import time
from datetime import datetime

import pytz

from plugins.base_plugin.base_plugin import BasePlugin
from plugins.taipei_bus import bus_parser, tdx_bus, tdx_parser
from utils.http_client import get_http_session

logger = logging.getLogger(__name__)

ESTIMATE_TTL = 20            # seconds; the feed itself updates about every 20 s
CATALOG_TTL = 12 * 3600      # stops / routes change rarely
REQUEST_TIMEOUT = 20
MAX_ROWS = 12
TDX_START, TDX_END = 6 * 60, 23 * 60     # default hours for TDX updates, minutes after midnight
NO_ENTRIES = "Add at least one bus route and stop."

_cache = {}
_cache_lock = threading.Lock()


def _fetch_feed(url, ttl):
    """Download and decode a feed, memoised for `ttl` seconds (shared by all instances)."""
    with _cache_lock:
        hit = _cache.get(url)
        if hit and time.time() - hit[0] < ttl:
            return hit[1]
    try:
        resp = get_http_session().get(url, timeout=REQUEST_TIMEOUT)
        resp.raise_for_status()
    except Exception as e:
        logger.error(f"Taipei bus feed request failed ({url}): {e}")
        raise RuntimeError("Could not reach the Taipei bus data service. Please try again later.")
    value = bus_parser.decode_feed(resp.content)
    with _cache_lock:
        _cache[url] = (time.time(), value)
    return value


def _catalog(source=""):
    if source not in bus_parser.CITY_FEEDS:
        raise ValueError(f"Unknown bus source: {source}")
    stops, _ = _fetch_feed(bus_parser.feed_url(source, "GetStop"), CATALOG_TTL)
    route_records, _ = _fetch_feed(bus_parser.feed_url(source, "GetRoute"), CATALOG_TTL)
    return stops, bus_parser.build_route_index(route_records)


def _load_estimates(entries, mode, start=TDX_START, end=TDX_END):
    """-> (estimates for build_rows, city feed update time, TDX data time, list of errors)"""
    estimates, update_time, tdx_time, errors = {}, None, "", []
    for source in sorted({bus_parser.source_of(e) for e in entries if not bus_parser.is_tdx(e)}):
        try:
            records, feed_time = _fetch_feed(bus_parser.feed_url(source, "GetEstimateTime"), ESTIMATE_TTL)
        except RuntimeError as e:
            errors.append(e)
            continue
        index = bus_parser.build_estimate_index(records)
        estimates.update({(source, key): v for key, v in index.items()} if source else index)
        # Report the older time when both cities are shown
        update_time = min(filter(None, (update_time, feed_time)), default=None)
    tdx_entries = [e for e in entries if bus_parser.is_tdx(e)]
    if tdx_entries:
        values, tdx_time, error = tdx_bus.estimates(tdx_entries, mode, start, end)
        estimates.update(values)
        if error:
            errors.append(error)
    return estimates, update_time, tdx_time, errors


class TaipeiBus(BasePlugin):
    def validate_settings(self, settings):
        if not bus_parser.parse_entries(settings.get("entries")):
            raise ValueError(NO_ENTRIES)

    def generate_settings_template(self):
        template_params = super().generate_settings_template()
        template_params['style_settings'] = True
        return template_params

    # ------------------------------------------------------------------
    # Lookup API for the settings (control) page
    # ------------------------------------------------------------------
    def handle_api(self, action, args):
        source = args.get("source") or ""
        uses_tdx = source in tdx_parser.SOURCES
        if uses_tdx and action == "routes":
            return {"routes": bus_parser.search_routes(tdx_bus.routes(source), args.get("q", ""))}
        if uses_tdx and action == "route_stops":
            return {"directions": tdx_bus.route_stops(source, args.get("routeId"))}
        if action == "routes":
            _, routes = _catalog(source)
            return {"routes": bus_parser.search_routes(routes, args.get("q", ""))}
        if action == "route_stops":
            stops, routes = _catalog(source)
            return {"directions": bus_parser.route_stops(stops, routes, args.get("routeId"))}
        if action == "stops":
            stops, routes = _catalog(source)
            return {"locations": bus_parser.search_stops(stops, routes, args.get("q", ""))}
        if action == "eta":
            entries = bus_parser.parse_entries(args.get("entries", "[]"))
            estimates, update_time, tdx_time, errors = _load_estimates(
                entries, "force" if args.get("live") == "1" else "cached")
            rows = bus_parser.build_rows(entries, estimates, sort_by_eta=False)
            return {"rows": rows, "updateTime": update_time, "tdxTime": tdx_time,
                    "error": str(errors[0]) if errors else None}
        raise ValueError(f"Unknown action: {action}")

    # ------------------------------------------------------------------
    # Rendering
    # ------------------------------------------------------------------
    def generate_image(self, settings, device_config):
        entries = bus_parser.parse_entries(settings.get("entries"))
        if not entries:
            raise RuntimeError(NO_ENTRIES)

        estimates, update_time, tdx_time, errors = _load_estimates(
            entries, "paced",
            tdx_parser.parse_time(settings.get("tdxStart"), TDX_START),
            tdx_parser.parse_time(settings.get("tdxEnd"), TDX_END))
        # One failing source shows "--"; with nothing at all to show, report why
        if errors and not update_time and not tdx_time:
            raise errors[0]
        template_params = self.build_template_params(
            settings, entries, estimates, update_time, device_config, tdx_time)

        dimensions = device_config.get_resolution()
        if device_config.get_config("orientation") == "vertical":
            dimensions = dimensions[::-1]
        return self.render_image(dimensions, "taipei_bus.html", "taipei_bus.css", template_params)

    def build_template_params(self, settings, entries, estimates, update_time, device_config, tdx_time=""):
        """Template parameters without network access (unit tested)."""
        sort_by_eta = settings.get("sortBy", "eta") != "list"
        rows = bus_parser.build_rows(entries, estimates, sort_by_eta=sort_by_eta)[:MAX_ROWS]

        stop_names = {r["stop"] for r in rows}
        single_stop = len(stop_names) == 1
        title = (settings.get("title") or "").strip()
        if not title:
            title = next(iter(stop_names)) if single_stop and rows[0]["stop"] else "公車到站"

        updated = bus_parser.format_update_time(update_time)
        if not updated:
            tz = pytz.timezone(device_config.get_config("timezone", default="Asia/Taipei") or "Asia/Taipei")
            updated = datetime.now(tz).strftime("%H:%M")

        sources = {r["source"] for r in rows}
        return {
            "title": title,
            "show_source": len(sources) > 1,
            "tdx_time": tdx_time,
            "rows": rows,
            "row_count": max(len(rows), 1),
            "show_stop": not single_stop,
            "updated": updated,
            "plugin_settings": settings,
        }
