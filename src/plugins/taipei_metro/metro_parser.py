"""Pure helpers for the Taipei Metro (臺北捷運) TrackInfo API.

The service at https://api.metro.taipei/metroapi/TrackInfo.asmx is a SOAP
endpoint, but it writes its payload as raw JSON *before* an empty SOAP
envelope, e.g.

    [{"TrainNumber": "", "StationName": "台北車站", "DestinationName": "南港展覽館站",
      "CountDown": "01:25", "NowDateTime": "2026-12-03 15:00:00"}, ...]<?xml ...><soap:Envelope>...

On failure the JSON is a bare string such as "您的帳號或密碼錯誤!".
Everything here is free of network access so it can be unit tested.
"""
import json
import re
from xml.sax.saxutils import escape

TRACK_INFO_URL = "https://api.metro.taipei/metroapi/TrackInfo.asmx"
SOAP_ACTION = '"http://tempuri.org/getTrackInfo"'

ARRIVING_WORDS = ("進站", "到站", "抵達")


def build_request_body(username, password):
    return (
        '<?xml version="1.0" encoding="utf-8"?>'
        '<soap:Envelope xmlns:xsi="http://www.w3.org/2001/XMLSchema-instance" '
        'xmlns:xsd="http://www.w3.org/2001/XMLSchema" '
        'xmlns:soap="http://schemas.xmlsoap.org/soap/envelope/">'
        '<soap:Body><getTrackInfo xmlns="http://tempuri.org/">'
        f'<userName>{escape(username)}</userName>'
        f'<passWord>{escape(password)}</passWord>'
        '</getTrackInfo></soap:Body></soap:Envelope>'
    )


def parse_response(text):
    """Return the list of train records in a TrackInfo response body.

    Raises RuntimeError with a user-facing message when the service reports an
    error (a JSON string) or the body cannot be understood.
    """
    text = (text or "").lstrip("﻿").strip()
    start = min((i for i in (text.find("["), text.find("{"), text.find('"')) if i >= 0), default=-1)
    if start < 0:
        raise RuntimeError("Taipei Metro API returned an empty or unrecognised response.")
    try:
        data, _ = json.JSONDecoder().raw_decode(text[start:])
    except ValueError:
        raise RuntimeError("Taipei Metro API returned an unrecognised response.")

    if isinstance(data, str):
        raise RuntimeError(f"Taipei Metro API error: {data}")
    if isinstance(data, dict):
        # tolerate a wrapper object such as {"Data": [...]}
        lists = [v for v in data.values() if isinstance(v, list)]
        if not lists:
            raise RuntimeError("Taipei Metro API returned an unrecognised response.")
        data = lists[0]
    return [r for r in data if isinstance(r, dict)]


def _get(record, key):
    """Case-insensitive field lookup."""
    if key in record:
        return record[key]
    lower = key.lower()
    for k, v in record.items():
        if k.lower() == lower:
            return v
    return None


def normalize_station(name):
    """'台北車站' / '臺北車站' / '台北車站站' / ' 南港展覽館站 ' -> comparable key."""
    name = re.sub(r"\s+", "", str(name or "")).replace("臺", "台")
    if name.endswith("站") and len(name) > 1:
        name = name[:-1]
    return name


def display_station(name):
    """Strip a trailing 站 for display, except for names like 台北車站 where it is part of the name."""
    name = str(name or "").strip()
    if name.endswith("站") and not name.endswith("車站") and len(name) > 1:
        return name[:-1]
    return name


def countdown_seconds(value):
    """'01:25' -> 85, '列車進站' -> 0, unknown -> None."""
    value = str(value or "").strip()
    if any(w in value for w in ARRIVING_WORDS):
        return 0
    m = re.fullmatch(r"(\d{1,2}):(\d{2})(?::(\d{2}))?", value)
    if not m:
        return None
    if m.group(3) is not None:  # HH:MM:SS
        return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + int(m.group(3))
    return int(m.group(1)) * 60 + int(m.group(2))


def format_countdown(seconds, raw):
    if seconds is None:
        return str(raw or "").strip() or "--"
    if seconds == 0:
        return "進站中"
    minutes, secs = divmod(seconds, 60)
    return f"{minutes}:{secs:02d}"


def station_names(records):
    return sorted({str(_get(r, "StationName") or "").strip() for r in records} - {""})


def trains_for_station(records, station, max_rows=6):
    """Upcoming trains at `station`, soonest first.

    Returns (rows, data_time) where each row is a dict with destination,
    countdown (display text), seconds and arriving.
    """
    key = normalize_station(station)
    rows = []
    data_time = None
    for r in records:
        if normalize_station(_get(r, "StationName")) != key:
            continue
        raw = _get(r, "CountDown")
        seconds = countdown_seconds(raw)
        rows.append({
            "destination": display_station(_get(r, "DestinationName")),
            "countdown": format_countdown(seconds, raw),
            "seconds": seconds,
            "arriving": seconds == 0,
            "train_number": str(_get(r, "TrainNumber") or "").strip(),
        })
        now_dt = _get(r, "NowDateTime")
        if now_dt and (data_time is None or str(now_dt) > data_time):
            data_time = str(now_dt)
    rows.sort(key=lambda x: (x["seconds"] is None, x["seconds"] or 0))
    return rows[:max_rows], data_time
