"""Parsing helpers for Central Weather Administration (CWA) open data.

API docs: https://opendata.cwa.gov.tw/dist/opendata-swagger.html

These functions are pure (no network, no InkyPi imports) so they can be unit tested.

The township forecast datasets (F-D0047-xxx) use a PascalCase schema:

    records.Locations[].Location[] -> {LocationName, WeatherElement[]}
    WeatherElement -> {ElementName: "溫度", Time: [{DataTime | StartTime/EndTime,
                                                     ElementValue: [{"Temperature": "28"}]}]}

Older responses (and some other datasets, e.g. W-C0033-001) use camelCase keys with
elementValue items shaped like {"value": "...", "measures": "..."}. Every accessor here
accepts both forms.
"""

from datetime import datetime

# ElementValue keys used by the F-D0047 forecast elements
VALUE_KEYS = {
    "溫度": ("Temperature",),
    "體感溫度": ("ApparentTemperature",),
    "相對濕度": ("RelativeHumidity",),
    "3小時降雨機率": ("ProbabilityOfPrecipitation",),
    "12小時降雨機率": ("ProbabilityOfPrecipitation",),
    "天氣現象": ("Weather",),
    "天氣預報綜合描述": ("WeatherDescription",),
    "最高溫度": ("MaxTemperature",),
    "最低溫度": ("MinTemperature",),
    "平均溫度": ("Temperature",),
    "紫外線指數": ("UVIndex",),
    "風速": ("WindSpeed",),
}


def pick(d, *keys, default=None):
    """Return the first present, non-None value among keys (tolerates both key casings)."""
    if not isinstance(d, dict):
        return default
    for k in keys:
        if d.get(k) is not None:
            return d[k]
    return default


def to_float(value, min_valid=-90.0):
    """Convert a CWA value to float. CWA marks missing data as -99/-999, '-', or ''."""
    if value is None:
        return None
    try:
        f = float(str(value).strip())
    except (ValueError, TypeError):
        return None
    return None if f <= min_valid else f


def check_success(data, dataset_id):
    """CWA can answer HTTP 200 with {"success": "false"} (e.g. bad API key)."""
    if not isinstance(data, dict):
        raise RuntimeError(f"CWA dataset {dataset_id}: unexpected response")
    if str(data.get("success", "true")).lower() == "false":
        raise RuntimeError(f"CWA dataset {dataset_id} returned success=false: {data.get('message', '')}")
    return data


# ----------------------------------------------------------------------------
# Forecast (F-D0047-xxx)
# ----------------------------------------------------------------------------

def find_location(data, district=None):
    """Return the Location dict for a district (exact match first, then partial, then first)."""
    records = pick(data, "records", "Records", default={}) or {}
    loc_list = []
    for group in pick(records, "Locations", "locations", default=[]) or []:
        loc_list.extend(pick(group, "Location", "location", default=[]) or [])
    if not loc_list:
        return {}

    def name_of(loc):
        return pick(loc, "LocationName", "locationName", default="") or ""

    if district:
        for loc in loc_list:
            if name_of(loc) == district:
                return loc
        for loc in loc_list:
            name = name_of(loc)
            if name and (district in name or name in district):
                return loc
    return loc_list[0]


def element_slots(location):
    """Map ElementName -> list of time slots for a Location."""
    out = {}
    for el in pick(location, "WeatherElement", "weatherElement", default=[]) or []:
        name = pick(el, "ElementName", "elementName")
        if name:
            out[name] = pick(el, "Time", "time", default=[]) or []
    return out


def parse_time(value, tz):
    if not value:
        return None
    try:
        dt = datetime.fromisoformat(str(value).replace(" ", "T"))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = tz.localize(dt) if hasattr(tz, "localize") else dt.replace(tzinfo=tz)
    return dt.astimezone(tz)


def slot_values(slot):
    """Flatten a slot's ElementValue list into one dict.

    New schema: [{"Weather": "多雲", "WeatherCode": "04"}] -> merged as-is.
    Legacy schema: [{"value": "多雲", "measures": "..."}, {"value": "04", "measures": "...代碼"}]
    -> {"value": "多雲", "WeatherCode": "04"}.
    """
    items = pick(slot, "ElementValue", "elementValue", default=[]) or []
    if isinstance(items, dict):
        items = [items]
    vals = {}
    for i, item in enumerate(items):
        if not isinstance(item, dict):
            continue
        if "value" in item and set(item.keys()) <= {"value", "measures"}:
            measures = str(item.get("measures", ""))
            value = item.get("value")
            is_code = "代碼" in measures or "code" in measures.lower() or "單位" in measures
            if i > 0 and (is_code or str(value).isdigit()):
                vals.setdefault("WeatherCode", value)
            else:
                vals.setdefault("value", value)
        else:
            vals.update(item)
    return vals


def slot_value(slot, element_name):
    vals = slot_values(slot)
    keys = VALUE_KEYS.get(element_name, ()) + ("value",)
    found = pick(vals, *keys)
    if found is None and len(vals) == 1:
        found = next(iter(vals.values()))
    return found


def build_series(slots, element_name, tz):
    """Return [{start, end, value, code}] sorted by start time."""
    series = []
    for slot in slots or []:
        start = parse_time(pick(slot, "StartTime", "startTime", "DataTime", "dataTime"), tz)
        if start is None:
            continue
        end = parse_time(pick(slot, "EndTime", "endTime"), tz)
        vals = slot_values(slot)
        series.append({
            "start": start,
            "end": end,
            "value": slot_value(slot, element_name),
            "code": pick(vals, "WeatherCode"),
        })
    series.sort(key=lambda s: s["start"])
    return series


def value_at(series, dt):
    """The slot covering dt (start <= dt < end); otherwise the slot whose start is nearest."""
    if not series:
        return None
    for s in series:
        if s["end"] and s["start"] <= dt < s["end"]:
            return s
    return min(series, key=lambda s: abs(s["start"] - dt))


# ----------------------------------------------------------------------------
# Station observations (O-A0001-001 / O-A0003-001)
# ----------------------------------------------------------------------------

def parse_observations(*responses):
    """Map StationId -> flattened observation dict (invalid -99 values become None)."""
    out = {}
    for data in responses:
        if not data:
            continue
        records = pick(data, "records", "Records", default={}) or {}
        for st in pick(records, "Station", "station", default=[]) or []:
            sid = pick(st, "StationId", "stationId")
            el = pick(st, "WeatherElement", "weatherElement", default={}) or {}
            if not sid or not isinstance(el, dict):
                continue
            weather = el.get("Weather")
            if weather in (None, "", "-99", "-999", "X"):
                weather = None
            obs = {
                "station_id": sid,
                "station_name": pick(st, "StationName", "stationName", default=""),
                "obs_time": pick(pick(st, "ObsTime", default={}), "DateTime"),
                "weather": weather,
                "temperature": to_float(el.get("AirTemperature")),
                "humidity": to_float(el.get("RelativeHumidity"), min_valid=-1),
                "pressure": to_float(el.get("AirPressure"), min_valid=0),
                "wind_speed": to_float(el.get("WindSpeed"), min_valid=-1),
                "wind_direction": to_float(el.get("WindDirection"), min_valid=-1),
                "uv_index": to_float(el.get("UVIndex"), min_valid=-1),
                "visibility": el.get("VisibilityDescription") if el.get("VisibilityDescription") not in (None, "", "-99") else None,
            }
            # Prefer whichever response has a valid temperature for this station
            if sid not in out or (out[sid]["temperature"] is None and obs["temperature"] is not None):
                out[sid] = obs
    return out


def best_observation(observations, station_ids):
    """First station (in nearest-first order) that reports a valid air temperature."""
    for sid in station_ids:
        obs = observations.get(sid)
        if obs and obs["temperature"] is not None:
            return obs
    return None


# ----------------------------------------------------------------------------
# Weather warnings (W-C0033-001) - includes typhoon, heavy rain, wind, cold, fog...
# ----------------------------------------------------------------------------

def _normalize_tw(name):
    return (name or "").replace("台", "臺")


def parse_warnings(data, county, now):
    """Return active warnings for a county as [{"label": "大雨特報", "until": "05/12 20:00"}]."""
    records = pick(data, "records", "Records", default={}) or {}
    county_n = _normalize_tw(county)
    tz = now.tzinfo
    warnings, seen = [], set()
    for loc in pick(records, "location", "Location", default=[]) or []:
        name = _normalize_tw(pick(loc, "locationName", "LocationName", default=""))
        if county_n and name and county_n not in name and name not in county_n:
            continue
        conditions = pick(loc, "hazardConditions", "HazardConditions", default={}) or {}
        for hazard in pick(conditions, "hazards", "Hazards", default=[]) or []:
            info = pick(hazard, "info", "Info", default={}) or {}
            phenomena = pick(info, "phenomena", "Phenomena", default="") or ""
            significance = pick(info, "significance", "Significance", default="") or ""
            label = f"{phenomena}{significance}".strip()
            if not label:
                continue
            valid = pick(hazard, "validTime", "ValidTime", default={}) or {}
            start = parse_time(pick(valid, "startTime", "StartTime"), tz)
            end = parse_time(pick(valid, "endTime", "EndTime"), tz)
            if (end and end < now) or (start and start > now):
                continue
            if label in seen:
                continue
            seen.add(label)
            warnings.append({"label": label, "until": end.strftime("%m/%d %H:%M") if end else ""})
    return warnings
