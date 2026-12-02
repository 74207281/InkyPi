"""Tests for the CWA (中央氣象署) integration of the weather plugin.

Uses hand-built payloads in the shapes documented at
https://opendata.cwa.gov.tw/dist/opendata-swagger.html - no network access.
"""
import os
import sys
from datetime import datetime, timedelta

import pytest
import pytz

SRC = os.path.join(os.path.dirname(__file__), "..", "src")
if SRC not in sys.path:
    sys.path.insert(0, SRC)

from plugins.weather import cwa_parser  # noqa: E402
from plugins.weather.weather import Weather  # noqa: E402

TZ = pytz.timezone("Asia/Taipei")
NOW = TZ.localize(datetime(2026, 7, 10, 10, 20))


def iso(dt):
    return dt.strftime("%Y-%m-%dT%H:%M:%S+08:00")


def hourly(element, key, values, start):
    return {"ElementName": element, "Time": [
        {"DataTime": iso(start + timedelta(hours=i)), "ElementValue": [{key: str(v)}]}
        for i, v in enumerate(values)
    ]}


def ranged(element, values, start, hours):
    """values: list of ElementValue dicts, one per slot of `hours` length."""
    return {"ElementName": element, "Time": [
        {"StartTime": iso(start + timedelta(hours=hours * i)),
         "EndTime": iso(start + timedelta(hours=hours * (i + 1))),
         "ElementValue": [v]}
        for i, v in enumerate(values)
    ]}


def forecast_3d(district="大安區"):
    start = NOW.replace(minute=0) - timedelta(hours=1)
    temps = [28 + (i % 6) for i in range(72)]
    block = start.replace(hour=9)
    return {"success": "true", "records": {"Locations": [{"LocationsName": "臺北市", "Location": [
        {"LocationName": "中正區", "WeatherElement": [hourly("溫度", "Temperature", [10] * 72, start)]},
        {"LocationName": district, "WeatherElement": [
            hourly("溫度", "Temperature", temps, start),
            hourly("體感溫度", "ApparentTemperature", [t + 3 for t in temps], start),
            hourly("相對濕度", "RelativeHumidity", [75] * 72, start),
            ranged("3小時降雨機率", [{"ProbabilityOfPrecipitation": p} for p in ["20", "60", "-", "10"] * 6], block, 3),
            ranged("天氣現象", [{"Weather": "午後短暫雷陣雨", "WeatherCode": "15"}] * 24, block, 3),
            ranged("天氣預報綜合描述", [{"WeatherDescription": "多雲午後短暫雷陣雨。降雨機率60%。溫度攝氏28至33度。"}] * 24, block, 3),
        ]},
    ]}]}}


def forecast_7d(district="大安區"):
    start = NOW.replace(hour=6, minute=0)
    n = 14  # 7 days x 12h
    return {"success": "true", "records": {"Locations": [{"Location": [{"LocationName": district, "WeatherElement": [
        ranged("最高溫度", [{"MaxTemperature": str(33 + i % 2)} for i in range(n)], start, 12),
        ranged("最低溫度", [{"MinTemperature": str(26 + i % 2)} for i in range(n)], start, 12),
        ranged("天氣現象", [{"Weather": "晴時多雲", "WeatherCode": "02"}] * n, start, 12),
        ranged("紫外線指數", [{"UVIndex": "9", "UVExposureLevel": "過量級"}] * n, start, 12),
    ]}]}]}}


def observation(station_id="466920", temp="31.2", **extra):
    el = {"Weather": "多雲", "AirTemperature": temp, "RelativeHumidity": "70", "AirPressure": "1005.3",
          "WindSpeed": "2.4", "WindDirection": "90", "UVIndex": "-99", "VisibilityDescription": ">30"}
    el.update(extra)
    return {"success": "true", "records": {"Station": [
        {"StationId": station_id, "StationName": "臺北", "ObsTime": {"DateTime": iso(NOW)}, "WeatherElement": el}
    ]}}


def warnings_payload():
    return {"success": "true", "records": {"location": [
        {"locationName": "臺北市", "hazardConditions": {"hazards": [
            {"info": {"phenomena": "大雨", "significance": "特報"},
             "validTime": {"startTime": "2026-07-10 08:00:00", "endTime": "2026-07-10 20:00:00"}},
            {"info": {"phenomena": "陸上颱風", "significance": "警報"},
             "validTime": {"startTime": "2026-07-10 05:00:00", "endTime": "2026-07-11 23:00:00"}},
            {"info": {"phenomena": "低溫", "significance": "特報"},  # expired
             "validTime": {"startTime": "2026-07-09 05:00:00", "endTime": "2026-07-09 23:00:00"}},
        ]}},
        {"locationName": "高雄市", "hazardConditions": {"hazards": [
            {"info": {"phenomena": "高溫", "significance": "資訊"},
             "validTime": {"startTime": "2026-07-10 08:00:00", "endTime": "2026-07-10 20:00:00"}}]}},
    ]}}


# ---------------------------------------------------------------- parser unit tests

class TestCwaParser:
    def test_find_location_matches_district(self):
        loc = cwa_parser.find_location(forecast_3d(), "大安區")
        assert loc["LocationName"] == "大安區"

    def test_find_location_falls_back_to_first(self):
        loc = cwa_parser.find_location(forecast_3d(), "不存在區")
        assert loc["LocationName"] == "中正區"

    def test_series_and_value_at_ranged(self):
        loc = cwa_parser.find_location(forecast_3d(), "大安區")
        pop = cwa_parser.build_series(cwa_parser.element_slots(loc)["3小時降雨機率"], "3小時降雨機率", TZ)
        # NOW 10:20 falls in the 09:00-12:00 slot
        assert cwa_parser.value_at(pop, NOW)["value"] == "20"
        # "-" (no data) becomes None
        slot = cwa_parser.value_at(pop, NOW.replace(hour=15, minute=30))
        assert cwa_parser.to_float(slot["value"], -1) is None

    def test_weather_code_extracted(self):
        loc = cwa_parser.find_location(forecast_3d(), "大安區")
        wx = cwa_parser.build_series(cwa_parser.element_slots(loc)["天氣現象"], "天氣現象", TZ)
        s = cwa_parser.value_at(wx, NOW)
        assert (s["value"], s["code"]) == ("午後短暫雷陣雨", "15")

    def test_legacy_lowercase_schema(self):
        data = {"records": {"locations": [{"location": [{"locationName": "大安區", "weatherElement": [
            {"elementName": "天氣現象", "time": [{"startTime": "2026-07-10 09:00:00", "endTime": "2026-07-10 12:00:00",
                                                 "elementValue": [{"value": "多雲", "measures": "自定義 Wx 文字"},
                                                                  {"value": "04", "measures": "自定義 Wx 單位"}]}]},
            {"elementName": "溫度", "time": [{"dataTime": "2026-07-10 09:00:00",
                                             "elementValue": [{"value": "29", "measures": "攝氏度"}]}]},
        ]}]}]}}
        slots = cwa_parser.element_slots(cwa_parser.find_location(data, "大安區"))
        wx = cwa_parser.value_at(cwa_parser.build_series(slots["天氣現象"], "天氣現象", TZ), NOW)
        assert (wx["value"], wx["code"]) == ("多雲", "04")
        t = cwa_parser.value_at(cwa_parser.build_series(slots["溫度"], "溫度", TZ), NOW)
        assert t["value"] == "29"

    def test_to_float_invalid_markers(self):
        assert cwa_parser.to_float("-99") is None
        assert cwa_parser.to_float("-") is None
        assert cwa_parser.to_float("") is None
        assert cwa_parser.to_float("12.5") == 12.5

    def test_check_success_false_raises(self):
        with pytest.raises(RuntimeError):
            cwa_parser.check_success({"success": "false", "message": "Unauthorized"}, "F-D0047-061")

    def test_observation_prefers_valid_temperature(self):
        obs = cwa_parser.parse_observations(observation("C0A9C0", temp="-99"), observation("466920"))
        best = cwa_parser.best_observation(obs, ["C0A9C0", "466920"])
        assert best["station_id"] == "466920"
        assert best["temperature"] == 31.2
        assert best["uv_index"] is None  # -99 is "no data"

    def test_warnings_filter_county_and_expired(self):
        result = cwa_parser.parse_warnings(warnings_payload(), "台北市", NOW)
        assert [w["label"] for w in result] == ["大雨特報", "陸上颱風警報"]
        assert result[0]["until"] == "07/10 20:00"


# ---------------------------------------------------------------- end-to-end parse

@pytest.fixture
def plugin():
    return Weather({"id": "weather"})


class TestParseCwaData:
    def parse(self, plugin, f7=None, obs=None, warns=None, aqi=None, units="metric"):
        observations = cwa_parser.parse_observations(obs) if obs else {}
        o = cwa_parser.best_observation(observations, list(observations)) or {}
        return plugin.parse_cwa_data(forecast_3d(), f7, o, warns or [], aqi or {}, "大安區",
                                     25.03, 121.54, units, TZ, "24h", NOW)

    def test_full_data(self, plugin):
        warns = cwa_parser.parse_warnings(warnings_payload(), "臺北市", NOW)
        p = self.parse(plugin, forecast_7d(), observation(), warns, {"aqi": 42, "status": "良好"})

        assert p["current_temperature"] == "31"            # station observation wins
        assert p["forecast_summary"].startswith("多雲午後短暫雷陣雨")
        assert [a["label"] for a in p["weather_alerts"]] == ["大雨特報", "陸上颱風警報"]
        assert p["forecast"][0]["high"] == 34 and p["forecast"][0]["low"] == 26
        assert len(p["forecast"]) >= 7
        assert p["forecast"][1]["icon"].endswith("icons/022d.png")  # code 02 晴時多雲
        assert p["current_day_icon"].endswith("icons/11d.png")  # 雷陣雨 code 15
        assert len(p["hourly_forecast"]) == 24
        assert p["hourly_forecast"][0]["precipitation"] == pytest.approx(0.2)

        labels = {dp["label"]: dp for dp in p["data_points"]}
        assert labels["Humidity"]["measurement"] == 70
        assert labels["Pressure"]["measurement"] == 1005
        assert labels["UV Index"]["measurement"] == 9
        assert labels["Air Quality"]["unit"] == "良好"
        assert labels["Visibility"]["measurement"] == ">30"

    def test_missing_optional_data_is_omitted_not_faked(self, plugin):
        p = self.parse(plugin)  # 3-day forecast only
        labels = {dp["label"] for dp in p["data_points"]}
        assert "Pressure" not in labels and "Wind" not in labels and "Air Quality" not in labels
        assert "Humidity" in labels                          # from the 3-day forecast
        assert p["current_temperature"] == "29"              # forecast value nearest 10:20 (10:00)
        assert p["feels_like"] == "32"
        assert p["weather_alerts"] == []
        # daily highs/lows derived from the hourly temperatures, never placeholders
        assert p["forecast"][0]["high"] == 33

    def test_imperial_units(self, plugin):
        p = self.parse(plugin, forecast_7d(), observation(), units="imperial")
        assert p["current_temperature"] == str(round(31.2 * 9 / 5 + 32))
        assert p["temperature_unit"] == "°F"

    def test_no_district_data_raises(self, plugin):
        with pytest.raises(RuntimeError):
            plugin.parse_cwa_data({"records": {"Locations": []}}, None, {}, [], {}, "大安區",
                                  25.03, 121.54, "metric", TZ, "24h", NOW)

    def test_template_renders_alerts_and_summary(self, plugin):
        warns = cwa_parser.parse_warnings(warnings_payload(), "臺北市", NOW)
        p = self.parse(plugin, forecast_7d(), observation(), warns)
        p.update(title="臺北市 大安區", last_refresh_time="", plugin_settings={
            "displayForecast": "true", "forecastDays": "7", "displayMetrics": "true"})
        html = plugin.env.get_template("weather.html").render(**p)
        assert "weather-alerts" in html and "陸上颱風警報" in html
        assert "forecast-summary" in html and "雷陣雨" in html
        assert 'weather-dashboard compact' in html

        p["plugin_settings"].update(displayAlerts="false", displayForecastText="false")
        html = plugin.env.get_template("weather.html").render(**p)
        assert 'class="weather-alerts"' not in html and 'class="forecast-summary"' not in html
