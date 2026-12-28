"""Tests for TDX (Keelung / highway buses): points accounting, pacing, parsing. No network access."""
import json
import os
import sys
import threading
import time
from datetime import datetime, timedelta
from unittest.mock import MagicMock

import pytest

SRC = os.path.join(os.path.dirname(__file__), "..", "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from plugins.taipei_bus import bus_parser, tdx_bus, tdx_parser  # noqa: E402
from plugins.taipei_bus.taipei_bus import TaipeiBus  # noqa: E402
from utils import tdx_client  # noqa: E402
from utils.tdx_client import TAIPEI, TdxClient, TdxError, window_progress  # noqa: E402


class Clock:
    def __init__(self, *args):
        self.now = datetime(*args, tzinfo=TAIPEI)

    def __call__(self):
        return self.now


@pytest.fixture(autouse=True)
def env(monkeypatch):
    values = {"TDX_CLIENT_ID": "id", "TDX_CLIENT_SECRET": "secret"}
    monkeypatch.setattr(tdx_client, "_env", lambda key: values.get(key, ""))
    return values


@pytest.fixture
def client(tmp_path):
    return TdxClient(str(tmp_path / "usage.json"), Clock(2026, 11, 1, 0, 0))


def response(status=200, data=None):
    r = MagicMock(status_code=status, ok=status < 400, content=json.dumps(data).encode(), text="")
    r.json.return_value = data
    return r


@pytest.fixture
def session(monkeypatch):
    s = MagicMock()
    s.post.return_value = response(data={"access_token": "t", "expires_in": 86400})
    s.get.return_value = response(data=[])
    monkeypatch.setattr(tdx_client, "get_http_session", lambda: s)
    return s


class TestUsage:
    def test_calls_and_data_are_added(self, client):
        for _ in range(1500):
            client._record(100_000)
        usage = client.usage_summary()
        assert usage["points"] == 2.0     # 1 for calls + 1 for 150 MB
        assert usage["remaining"] == 1.0
        assert usage["calls"] == 1500
        assert usage["resets"] == "2026-12-01"

    def test_survives_restart_and_resets_monthly(self, client):
        client._record(10)
        again = TdxClient(client._usage_file, client._now)
        assert again.usage_summary()["calls"] == 1
        client._now.now = datetime(2026, 12, 1, 0, 0, tzinfo=TAIPEI)
        assert again.usage_summary()["calls"] == 0

    def test_stops_when_points_are_used(self, client, session, env):
        env["TDX_MONTHLY_POINTS"] = "0.001"     # 1.5 calls
        client.get("x", {})
        with pytest.raises(TdxError, match="used up"):
            client.get("x", {})
        assert session.get.call_count == 1

    def test_five_calls_a_minute(self, client, session):
        for _ in range(5):
            client.get("x", {})
        with pytest.raises(TdxError, match="5 calls a minute"):
            client.get("x", {})

    def test_errors(self, client, session):
        session.get.return_value = response(429)
        with pytest.raises(TdxError, match="refused"):
            client.get("x", {})
        assert client.usage_summary()["calls"] == 1

    def test_expired_token_is_renewed_once(self, client, session):
        session.get.side_effect = [response(401), response(data=[1])]
        assert client.get("x", {}) == [1]
        assert session.post.call_count == 2


class TestPacing:
    @pytest.mark.parametrize("start,end,sources", [(360, 1380, 1), (360, 1380, 2), (420, 540, 2), (0, 0, 2), (1320, 120, 1)])
    def test_minute_refresh_lasts_the_month(self, client, monkeypatch, start, end, sources):
        """Ask every minute for a whole month: the points must last, with updates on every day."""
        monkeypatch.setattr(client, "_load_usage", client._load_usage)
        clock, per_day = client._now, {}
        monkeypatch.setattr("builtins.open", MagicMock(side_effect=OSError))    # skip 4,000 file writes
        while clock.now.month == 11:
            for _ in range(sources):
                if client.may_poll(start, end):
                    client._record(1000)
                    per_day[clock.now.day] = per_day.get(clock.now.day, 0) + 1
            clock.now += timedelta(minutes=1)
        clock.now -= timedelta(minutes=1)
        used = client.usage_summary()["points"]
        assert used <= 3
        assert len(per_day) == 30
        assert min(per_day.values()) >= 100

    def test_window_progress(self):
        assert window_progress(600, 360, 1380) == (240, 1020)
        assert window_progress(60, 1320, 120) == (60, 240)
        assert window_progress(1380, 1320, 120) == (180, 240)

    def test_closed_outside_hours(self, client):
        assert not client.may_poll(360, 1380)       # midnight


ENTRY = {"source": "InterCity", "routeId": "THB1", "routeName": "1801", "stopId": "THB9",
         "stopName": "基隆", "goBack": "0", "dest": "台北"}
PAIR = ("THB1", "THB9", "0")


def n1(**kw):
    return {"RouteUID": "THB1", "StopUID": "THB9", "Direction": 0, "StopStatus": 0, "EstimateTime": 300, **kw}


class TestParser:
    @pytest.mark.parametrize("rows,expected", [
        ([], None),
        ([n1(), n1(EstimateTime=120)], 120),
        ([n1(EstimateTime=120, Direction=1), n1()], 300),
        ([n1(Direction=1)], 300),
        ([n1(StopStatus=1, EstimateTime=600)], -1),
        ([n1(StopStatus=3, EstimateTime=None), n1()], 300),
        ([n1(EstimateTime=None)], None),
    ])
    def test_estimates(self, rows, expected):
        assert tdx_parser.build_estimates(rows, [PAIR]) == {PAIR: expected}

    @pytest.mark.parametrize("seconds,age,expected", [
        (300, 100, 200), (300, 330, 0), (300, 400, None), (-3, 600, -3), (-3, 3000, None), (None, 0, None)])
    def test_age(self, seconds, age, expected):
        assert tdx_parser.age_estimate(seconds, age) == expected

    def test_filter_and_bad_ids(self):
        assert tdx_parser.estimate_filter([PAIR]) == "(RouteUID eq 'THB1' and StopUID eq 'THB9')"
        assert bus_parser.parse_entries([ENTRY]) == [ENTRY]
        assert bus_parser.parse_entries([dict(ENTRY, stopId="x' or 1 eq 1")]) == []
        assert bus_parser.parse_entries([dict(ENTRY, source="Mars")]) == []

    def test_route_stops(self):
        stop = {"StopUID": "A", "StopName": {"Zh_tw": "甲"}, "StopSequence": 2}
        first = {"StopUID": "B", "StopName": {"Zh_tw": "乙"}, "StopSequence": 1}
        record = {"Direction": 0, "SubRouteName": {"Zh_tw": "1801"}, "Stops": [stop, first]}
        result = tdx_parser.route_stops([record, record])
        assert len(result) == 1
        assert result[0]["dest"] == "甲"
        assert [s["id"] for s in result[0]["stops"]] == ["B", "A"]


class TestEstimates:
    @pytest.fixture
    def tdx(self, monkeypatch):
        tdx = MagicMock()
        tdx.get.return_value = [n1()]
        monkeypatch.setattr(tdx_bus, "get_tdx_client", lambda: tdx)
        monkeypatch.setattr(tdx_bus, "is_configured", lambda: True)
        monkeypatch.setattr(tdx_bus, "_live", {})
        return tdx

    def test_modes(self, tdx):
        assert tdx_bus.estimates([ENTRY], "cached")[0] == {("InterCity", PAIR): None}
        tdx.may_poll.return_value = False
        tdx_bus.estimates([ENTRY], "paced")
        assert tdx.get.call_count == 0
        values, updated, error = tdx_bus.estimates([ENTRY], "force")
        assert values[("InterCity", PAIR)] in (299, 300)
        assert updated and error is None
        tdx_bus.estimates([ENTRY], "force")
        assert tdx.get.call_count == 1      # under a minute old

    def test_simultaneous_requests_call_once(self, tdx):
        tdx.get.side_effect = lambda *a: time.sleep(0.05) or [n1()]
        threads = [threading.Thread(target=tdx_bus.estimates, args=([ENTRY], "force")) for _ in range(4)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        assert tdx.get.call_count == 1

    def test_failure_keeps_old_data(self, tdx):
        tdx_bus._live[("InterCity", PAIR)] = (600, tdx_bus.time.time() - 120)
        tdx.get.side_effect = TdxError("down")
        values, _, error = tdx_bus.estimates([ENTRY], "force")
        assert 478 <= values[("InterCity", PAIR)] <= 480
        assert str(error) == "down"


def test_empty_bus_list_is_refused():
    plugin = TaipeiBus({"id": "taipei_bus"})
    with pytest.raises(ValueError):
        plugin.validate_settings({"entries": "[]"})
    plugin.validate_settings({"entries": json.dumps([ENTRY])})
