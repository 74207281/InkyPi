"""Tests for the Taipei bus (臺北市公車) plugin.

Uses hand-built payloads in the shape of the Taipei City bus open data feeds
(GetEstimateTime.gz / GetStop.gz / GetRoute.gz) - no network access.
"""
import gzip
import json
import os
import sys
from unittest.mock import MagicMock

import pytest

SRC = os.path.join(os.path.dirname(__file__), "..", "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from plugins.taipei_bus import bus_parser  # noqa: E402
from plugins.taipei_bus.taipei_bus import TaipeiBus  # noqa: E402

ROUTES = [
    # GetRoute has one row per path variant: same Id repeated
    {"Id": 16111, "nameZh": "307", "departureZh": "板橋", "destinationZh": "撫遠街"},
    {"Id": 16111, "nameZh": "307", "departureZh": "板橋", "destinationZh": "撫遠街"},
    {"Id": 10417, "nameZh": "3070", "departureZh": "甲", "destinationZh": "乙"},
    {"Id": 11000, "nameZh": "紅30", "departureZh": "捷運圓山站", "destinationZh": "大稻埕碼頭"},
    {"Id": 12000, "nameZh": "15", "departureZh": "丙", "destinationZh": "丁"},
]

STOPS = [
    {"Id": 2, "routeId": 16111, "nameZh": "港尾", "seqNo": 4, "goBack": "0", "stopLocationId": 20, "address": "a"},
    {"Id": 1, "routeId": 16111, "nameZh": "板橋國中", "seqNo": 3, "goBack": "0", "stopLocationId": 10, "address": "b"},
    {"Id": 3, "routeId": 16111, "nameZh": "捷運公館站", "seqNo": 9, "goBack": "1", "stopLocationId": 99, "address": "羅斯福路"},
    {"Id": 4, "routeId": 12000, "nameZh": "捷運公館站", "seqNo": 2, "goBack": "0", "stopLocationId": 99, "address": "羅斯福路"},
    {"Id": 5, "routeId": 12000, "nameZh": "臺大", "seqNo": 3, "goBack": "0", "stopLocationId": 50, "address": "c"},
]


def feed(records, update="2026/12/03 15:08:00"):
    return {"EssentialInfo": {"UpdateTime": update}, "BusInfo": records}


class TestDecodeFeed:
    def test_gzip_with_bom(self):
        raw = gzip.compress(("﻿" + json.dumps(feed([{"a": 1}]))).encode("utf-8"))
        records, update = bus_parser.decode_feed(raw)
        assert records == [{"a": 1}]
        assert update == "2026/12/03 15:08:00"

    def test_plain_json(self):
        records, _ = bus_parser.decode_feed(json.dumps(feed([])).encode())
        assert records == []

    @pytest.mark.parametrize("raw", [b"<html>oops</html>", b'{"x": 1}', b"[]"])
    def test_bad_payload(self, raw):
        with pytest.raises(RuntimeError):
            bus_parser.decode_feed(raw)


class TestEta:
    @pytest.mark.parametrize("seconds,text,state", [
        (None, "--", "unknown"),
        (0, "進站中", "arriving"),
        (59, "進站中", "arriving"),
        (60, "將到站", "approaching"),
        (179, "將到站", "approaching"),
        (180, "3 分", "minutes"),
        (725, "12 分", "minutes"),
        (-1, "尚未發車", "inactive"),
        (-2, "交管不停靠", "inactive"),
        (-3, "末班已過", "inactive"),
        (-4, "今日未營運", "inactive"),
        (-9, "--", "inactive"),
    ])
    def test_format(self, seconds, text, state):
        assert bus_parser.format_eta(seconds) == (text, state)

    def test_estimate_index_skips_bad_rows(self):
        idx = bus_parser.build_estimate_index([
            {"RouteID": 1, "StopID": 2, "EstimateTime": "70", "GoBack": "0"},
            {"RouteID": "1", "StopID": "3", "EstimateTime": "-3"},
            {"RouteID": 1, "StopID": 4, "EstimateTime": ""},
            {"StopID": 5, "EstimateTime": "10"},
        ])
        assert idx == {(1, 2): 70, (1, 3): -3}


ENTRIES = [
    {"routeId": 1, "routeName": "307", "stopId": 10, "stopName": "港尾", "goBack": "0", "dest": "撫遠街"},
    {"routeId": 2, "routeName": "15", "stopId": 20, "stopName": "港尾", "goBack": "1", "dest": "丙"},
    {"routeId": 3, "routeName": "紅30", "stopId": 30, "stopName": "港尾", "goBack": "0", "dest": "大稻埕碼頭"},
    {"routeId": 4, "routeName": "棕6", "stopId": 40, "stopName": "港尾", "goBack": "0", "dest": "x"},
]
ESTIMATES = {(1, 10): 600, (2, 20): -3, (3, 30): 30}  # route 4 missing


class TestRows:
    def test_sorted_by_eta(self):
        rows = bus_parser.build_rows(ENTRIES, ESTIMATES)
        assert [r["route"] for r in rows] == ["紅30", "307", "15", "棕6"]
        assert [r["eta"] for r in rows] == ["進站中", "10 分", "末班已過", "--"]

    def test_list_order(self):
        rows = bus_parser.build_rows(ENTRIES, ESTIMATES, sort_by_eta=False)
        assert [r["route"] for r in rows] == ["307", "15", "紅30", "棕6"]

    def test_parse_entries(self):
        assert bus_parser.parse_entries(json.dumps(ENTRIES)) == ENTRIES
        assert bus_parser.parse_entries(ENTRIES) == ENTRIES
        assert bus_parser.parse_entries("") == []
        assert bus_parser.parse_entries("not json") == []
        assert bus_parser.parse_entries('{"a": 1}') == []
        assert bus_parser.parse_entries('[{"routeId": "x", "stopId": 1}, 5]') == []

    def test_update_time(self):
        assert bus_parser.format_update_time("2026/12/03 9:08:00") == "09:08"
        assert bus_parser.format_update_time(None) == ""


class TestCatalog:
    routes = bus_parser.build_route_index(ROUTES)

    def test_route_dedupe(self):
        assert len(self.routes) == 4

    def test_search_routes_exact_first(self):
        names = [r["name"] for r in bus_parser.search_routes(self.routes, "307")]
        assert names == ["307", "3070"]
        assert bus_parser.search_routes(self.routes, "  ") == []

    def test_search_routes_tai_variant(self):
        assert bus_parser.search_routes(self.routes, "紅30")[0]["id"] == 11000

    def test_route_stops_directions(self):
        dirs = bus_parser.route_stops(STOPS, self.routes, "16111")
        assert [d["goBack"] for d in dirs] == ["0", "1"]
        assert dirs[0]["dest"] == "撫遠街"   # 去程 -> destination terminal
        assert dirs[1]["dest"] == "板橋"     # 返程 -> departure terminal
        assert [s["name"] for s in dirs[0]["stops"]] == ["板橋國中", "港尾"]  # by seqNo

    def test_search_stops_groups_location(self):
        locs = bus_parser.search_stops(STOPS, self.routes, "公館")
        assert len(locs) == 1
        assert locs[0]["address"] == "羅斯福路"
        assert [(r["routeName"], r["dest"]) for r in locs[0]["routes"]] == [("15", "丁"), ("307", "板橋")]
        assert locs[0]["routes"][1]["stopId"] == 3

    def test_search_stops_tai_variant(self):
        assert bus_parser.search_stops(STOPS, self.routes, "台大")[0]["name"] == "臺大"


class TestTemplateParams:
    def setup_method(self):
        self.plugin = TaipeiBus({"id": "taipei_bus"})
        self.device = MagicMock()
        self.device.get_config.return_value = "Asia/Taipei"

    def test_single_stop_uses_stop_title(self):
        p = self.plugin.build_template_params({}, ENTRIES, ESTIMATES, "2026/12/03 15:08:00", self.device)
        assert p["title"] == "港尾"
        assert p["show_stop"] is False
        assert p["updated"] == "15:08"
        assert p["row_count"] == 4

    def test_multi_stop_and_custom_title(self):
        entries = ENTRIES[:1] + [dict(ENTRIES[1], stopName="臺大")]
        p = self.plugin.build_template_params({}, entries, ESTIMATES, None, self.device)
        assert p["title"] == "公車到站"
        assert p["show_stop"] is True
        assert len(p["updated"]) == 5
        p = self.plugin.build_template_params({"title": " 回家 "}, entries, ESTIMATES, None, self.device)
        assert p["title"] == "回家"

    def test_max_rows(self):
        many = [dict(ENTRIES[0], stopId=i) for i in range(20)]
        p = self.plugin.build_template_params({}, many, {}, None, self.device)
        assert len(p["rows"]) == 12

    def test_no_entries_raises(self):
        with pytest.raises(RuntimeError):
            self.plugin.generate_image({"entries": "[]"}, self.device)

    def test_api_unknown_action(self):
        with pytest.raises(ValueError):
            self.plugin.handle_api("nope", {})


class TestNewTaipei:
    ENTRY = {"source": "NewTaipei", "routeId": 1, "routeName": "639", "stopId": 10, "stopName": "甲",
             "goBack": "0", "dest": "乙"}

    @pytest.fixture
    def feeds(self, monkeypatch):
        def fetch(url, ttl):
            if "ntpcbus" in url and "Estimate" in url:
                return [{"RouteID": 1, "StopID": 10, "EstimateTime": "240"}], "2026/12/03 15:07:00"
            return [{"RouteID": 1, "StopID": 10, "EstimateTime": "600"}], "2026/12/03 15:08:00"
        monkeypatch.setattr("plugins.taipei_bus.taipei_bus._fetch_feed", fetch)

    def test_cities_do_not_mix(self, feeds):
        """The same ids in both feeds must stay apart."""
        entries = [ENTRIES[0], self.ENTRY]
        data = TaipeiBus({"id": "taipei_bus"}).handle_api("eta", {"entries": json.dumps(entries)})
        assert [(r["source"], r["seconds"]) for r in data["rows"]] == [("台北", 600), ("新北", 240)]
        assert data["updateTime"] == "2026/12/03 15:07:00"
        assert data["error"] is None

    def test_unknown_source(self):
        assert bus_parser.parse_entries([dict(self.ENTRY, source="Mars")]) == []
        with pytest.raises(ValueError):
            TaipeiBus({"id": "taipei_bus"}).handle_api("routes", {"source": "Mars", "q": "1"})
