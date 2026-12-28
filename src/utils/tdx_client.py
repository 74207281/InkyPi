"""Client for TDX (運輸資料流通服務), the Ministry of Transportation's open data API.

Needs TDX_CLIENT_ID and TDX_CLIENT_SECRET in .env. The free plan gives 3 points a month and
5 calls a minute. Bus data costs 1 point per 1,500 calls plus 1 point per 150 MB, so every
response is recorded in src/config/tdx_usage.json and calls stop before the points run out.

The usage is this device's own estimate: TDX only reports the official figure on its website.
"""
import json
import logging
import os
import threading
import time
from collections import deque
from datetime import datetime, timedelta, timezone

from dotenv import load_dotenv

from utils.http_client import get_http_session

logger = logging.getLogger(__name__)

TOKEN_URL = "https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token"
API_BASE = "https://tdx.transportdata.tw/api/basic/v2/"
TAIPEI = timezone(timedelta(hours=8))   # TDX billing months follow Taiwan time (no DST)

CALLS_PER_POINT = 1500
BYTES_PER_POINT = 150 * 1000 * 1000
DEFAULT_MONTHLY_POINTS = 3.0
CALLS_PER_MINUTE = 5
CALL_COST = 1 / CALLS_PER_POINT
DAILY_SHARE = 0.95          # keep a little back for settings page lookups
BURST_CALLS = 3             # calls allowed ahead of the even pace
REQUEST_TIMEOUT = 20

USAGE_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "tdx_usage.json")


class TdxError(RuntimeError):
    """User-facing TDX failure."""


def _env(key):
    load_dotenv(override=True)
    return (os.getenv(key) or "").strip()


def is_configured():
    return bool(_env("TDX_CLIENT_ID") and _env("TDX_CLIENT_SECRET"))


def monthly_points():
    try:
        value = float(_env("TDX_MONTHLY_POINTS"))
        return value if 0 < value < float("inf") else DEFAULT_MONTHLY_POINTS
    except ValueError:
        return DEFAULT_MONTHLY_POINTS


def window_progress(minute, start, end):
    """(active minutes elapsed today, active minutes per day) for the hours start-end.

    Arguments are minutes after midnight. start == end means all day; end < start wraps midnight.
    """
    if start == end:
        spans = [(0, 1440)]
    elif start < end:
        spans = [(start, end)]
    else:
        spans = [(0, end), (start, 1440)]
    elapsed = sum(max(0, min(minute, b) - a) for a, b in spans)
    return elapsed, sum(b - a for a, b in spans)


def in_window(minute, start, end):
    if start == end:
        return True
    return start <= minute < end if start < end else minute >= start or minute < end


class TdxClient:
    def __init__(self, usage_file=USAGE_FILE, now=None):
        self._usage_file = usage_file
        self._now = now or (lambda: datetime.now(TAIPEI))
        self._lock = threading.RLock()
        self._recent = deque()      # times of calls in the last minute
        self._blocked_until = 0
        self._token = None          # (credentials, token, expiry)
        self._usage = None

    # ---------------- usage ----------------
    def _load_usage(self):
        """Current usage record, rolled over when the day or month changes. Call with the lock held."""
        if self._usage is None:
            self._usage = {}
            try:
                with open(self._usage_file, encoding="utf-8") as f:
                    data = json.load(f)
                self._usage = {
                    "month": str(data["month"]), "day": str(data["day"]),
                    "calls": int(data["calls"]), "bytes": int(data["bytes"]),
                    "day_start": float(data["day_start"]), "last_call": data.get("last_call"),
                }
            except FileNotFoundError:
                pass
            except (OSError, ValueError, KeyError, TypeError) as e:
                logger.warning(f"Could not read TDX usage, counting from zero: {e}")
        now = self._now()
        month, day = now.strftime("%Y-%m"), now.strftime("%Y-%m-%d")
        if self._usage.get("month") != month:
            self._usage = {"month": month, "day": day, "calls": 0, "bytes": 0, "day_start": 0.0,
                           "last_call": self._usage.get("last_call")}
        elif self._usage["day"] != day:
            self._usage.update(day=day, day_start=self._points())
        return self._usage

    def _points(self):
        return self._usage["calls"] / CALLS_PER_POINT + self._usage["bytes"] / BYTES_PER_POINT

    def _record(self, size):
        with self._lock:
            usage = self._load_usage()
            usage["calls"] += 1
            usage["bytes"] += size
            usage["last_call"] = self._now().strftime("%Y-%m-%d %H:%M")
            tmp = self._usage_file + ".tmp"
            try:
                with open(tmp, "w", encoding="utf-8") as f:
                    json.dump(usage, f)
                os.replace(tmp, self._usage_file)
            except OSError as e:
                logger.error(f"Could not save TDX usage: {e}")

    def usage_summary(self):
        with self._lock:
            usage = dict(self._load_usage())
            used = self._points()
        limit = monthly_points()
        now = self._now()
        next_month = (now.replace(day=1) + timedelta(days=32)).replace(day=1)
        return {
            "points": round(used, 3),
            "limit": f"{limit:g}",
            "remaining": round(max(0.0, limit - used), 3),
            "percent": round(min(100.0, used / limit * 100), 1),
            "calls": usage["calls"],
            "megabytes": round(usage["bytes"] / 1e6, 2),
            "today": round(used - usage["day_start"], 3),
            "last_call": usage["last_call"],
            "resets": next_month.strftime("%Y-%m-%d"),
        }

    def may_poll(self, start, end):
        """True when an automatic update fits an even spread of the points left this month."""
        with self._lock:
            usage = self._load_usage()
            used = self._points()
            now = self._now()
            minute = now.hour * 60 + now.minute
            if not in_window(minute, start, end):
                return False
            next_month = (now.replace(day=1) + timedelta(days=32)).replace(day=1)
            days_left = (next_month.date() - now.date()).days
            today_budget = max(0.0, monthly_points() - usage["day_start"]) * DAILY_SHARE / days_left
            elapsed, total = window_progress(minute, start, end)
            allowed = today_budget * elapsed / total + BURST_CALLS * CALL_COST
            return used - usage["day_start"] + CALL_COST <= allowed + 1e-9

    # ---------------- requests ----------------
    def _get_token(self):
        credentials = (_env("TDX_CLIENT_ID"), _env("TDX_CLIENT_SECRET"))
        if not all(credentials):
            raise TdxError("TDX API key is not set. Add TDX_CLIENT_ID and TDX_CLIENT_SECRET on the API Keys page.")
        if self._token and self._token[0] == credentials and time.time() < self._token[2]:
            return self._token[1]
        try:
            resp = get_http_session().post(TOKEN_URL, timeout=REQUEST_TIMEOUT, data={
                "grant_type": "client_credentials",
                "client_id": credentials[0], "client_secret": credentials[1]})
        except Exception as e:
            logger.error(f"TDX login failed: {type(e).__name__}")
            raise TdxError("Could not reach TDX. Please try again later.")
        if resp.status_code in (400, 401):
            raise TdxError("TDX rejected the API key. Check TDX_CLIENT_ID and TDX_CLIENT_SECRET.")
        try:
            resp.raise_for_status()
            data = resp.json()
            self._token = (credentials, data["access_token"], time.time() + int(data.get("expires_in", 3600)) - 300)
        except Exception as e:
            logger.error(f"TDX login failed: HTTP {resp.status_code} {type(e).__name__}")
            raise TdxError("Could not reach TDX. Please try again later.")
        return self._token[1]

    def _reserve_call(self):
        """Raise unless both the monthly points and the per-minute limit leave room for one call."""
        with self._lock:
            self._load_usage()
            if self._points() + CALL_COST > monthly_points():
                raise TdxError("This month's TDX points are used up. They reset on the 1st.")
            now = time.time()
            while self._recent and now - self._recent[0] >= 60:
                self._recent.popleft()
            if now < self._blocked_until or len(self._recent) >= CALLS_PER_MINUTE:
                raise TdxError("TDX allows 5 calls a minute. Please wait a minute and try again.")
            self._recent.append(now)

    def get(self, path, params):
        """GET a list from the TDX basic API. Every response counts towards the points."""
        for attempt in range(2):
            token = self._get_token()
            self._reserve_call()
            try:
                resp = get_http_session().get(API_BASE + path, params={**params, "$format": "JSON"},
                                              headers={"Authorization": f"Bearer {token}"}, timeout=REQUEST_TIMEOUT)
            except Exception as e:
                logger.error(f"TDX request failed ({path}): {e}")
                raise TdxError("Could not reach TDX. Please try again later.")
            # TDX does not say whether it bills compressed bytes, so count the larger, uncompressed size
            self._record(len(resp.content))
            if resp.status_code == 401 and attempt == 0:
                self._token = None
                continue
            break
        if resp.status_code == 429:
            self._blocked_until = time.time() + 60
            raise TdxError("TDX refused the call: the rate or points limit was reached.")
        if not resp.ok:
            logger.error(f"TDX request failed ({path}): HTTP {resp.status_code} {resp.text[:200]}")
            raise TdxError(f"TDX returned an error (HTTP {resp.status_code}).")
        try:
            data = resp.json()
        except ValueError:
            data = None
        if not isinstance(data, list):
            raise TdxError("TDX returned an unrecognised response.")
        return data


_client = TdxClient()


def get_tdx_client():
    """The shared client, so the display, settings page and usage panel count together."""
    return _client
