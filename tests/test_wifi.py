import os
import subprocess
import sys
import time

import pytest
from flask import Flask

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from blueprints.wifi import wifi_bp
from utils import wifi_utils


class FakeNmcli:
    """Answers nmcli commands from a dict of profiles and records the calls that change things."""

    def __init__(self):
        self.profiles = {
            "u-home": {"ssid": "Home: 5G", "mode": "infrastructure", "key": "wpa-psk", "device": "wlan0"},
            "u-work": {"ssid": "Work", "mode": "infrastructure", "key": "wpa-psk", "device": ""},
            "u-ap": {"ssid": "EPaper", "mode": "ap", "key": "wpa-psk", "device": "uap0"},
        }
        self.fail_up = set()
        self.calls = []

    def __call__(self, cmd, **kwargs):
        args, out, code = cmd[1:], "", 0
        if "UUID,TYPE,DEVICE" in args:
            out = "u-lan:802-3-ethernet:eth0\n" + "".join(
                f"{u}:802-11-wireless:{p['device']}\n" for u, p in self.profiles.items())
        elif "multiline" in args:
            p = self.profiles[args[-1]]
            out = (f"802-11-wireless.ssid:{p['ssid']}\n802-11-wireless.mode:{p['mode']}\n"
                   f"802-11-wireless-security.key-mgmt:{p['key']}\n")
        elif "list" in args:
            out = "Cafe\\: 1:40:WPA2\nCafe\\: 1:70:WPA2\n:90:WPA2\nOpen:55:\n"
        else:
            self.calls.append(args)
            if "up" in args and args[args.index("uuid") + 1] in self.fail_up:
                code = 4
        return subprocess.CompletedProcess(cmd, code, out, "")


@pytest.fixture
def nmcli(monkeypatch):
    fake = FakeNmcli()
    monkeypatch.setattr(wifi_utils.subprocess, "run", fake)
    return fake


@pytest.fixture
def client():
    app = Flask(__name__)
    app.register_blueprint(wifi_bp)
    return app.test_client()


def wait_for_connect():
    deadline = time.time() + 5
    while wifi_utils._connect_lock.locked():
        assert time.time() < deadline
        time.sleep(0.01)


def test_split_terse_unescapes():
    assert wifi_utils.split_terse(r"a\:b:c\\d:") == ["a:b", "c\\d", ""]


def test_saved_lists_active_first_and_hides_hotspot(nmcli, client):
    assert client.get("/wifi/saved").json["networks"] == [
        {"uuid": "u-home", "ssid": "Home: 5G", "active": True},
        {"uuid": "u-work", "ssid": "Work", "active": False},
    ]


def test_scan_merges_access_points(nmcli, client):
    assert client.post("/wifi/scan").json["networks"] == [
        {"ssid": "Cafe: 1", "signal": 70, "secured": True},
        {"ssid": "Open", "signal": 55, "secured": False},
    ]


def test_save_new_network(nmcli, client):
    response = client.post("/wifi/save", json={"ssid": "Cafe", "password": "secret pass"})
    assert response.status_code == 200
    (call,) = nmcli.calls
    assert call[:6] == ["connection", "add", "type", "wifi", "ifname", "wlan0"]
    assert call[call.index("autoconnect") + 1] == "yes"
    assert call[-1] == "secret pass"


def test_save_open_network_has_no_security(nmcli):
    wifi_utils.save_network("Open")
    assert not any("security" in arg for arg in nmcli.calls[0])


def test_save_existing_network_updates_it(nmcli):
    wifi_utils.save_network("Work", "new password")
    assert nmcli.calls[0][:4] == ["connection", "modify", "uuid", "u-work"]


@pytest.mark.parametrize("body", [
    {}, {"ssid": "x" * 33}, {"ssid": "a\nb"}, {"ssid": "Cafe", "password": "short"},
    {"ssid": "Work"}, [],
])
def test_save_rejects_bad_input(nmcli, client, body):
    assert client.post("/wifi/save", json=body).status_code == 400
    assert nmcli.calls == []


@pytest.mark.parametrize("path", ["/wifi/forget", "/wifi/connect"])
def test_hotspot_cannot_be_changed(nmcli, client, path):
    assert client.post(path, json={"uuid": "u-ap"}).status_code == 400
    assert nmcli.calls == []
    assert not wifi_utils._connect_lock.locked()


def test_form_posts_are_refused(nmcli, client):
    assert client.post("/wifi/forget", data={"uuid": "u-home"}).status_code == 415


def test_forget(nmcli, client):
    assert client.post("/wifi/forget", json={"uuid": "u-work"}).status_code == 200
    assert nmcli.calls == [["connection", "delete", "uuid", "u-work"]]


def test_connect(nmcli, client):
    assert client.post("/wifi/connect", json={"uuid": "u-work"}).status_code == 200
    wait_for_connect()
    assert client.get("/wifi/status").json == {"state": "connected", "ssid": "Work"}


def test_failed_connect_returns_to_previous_network(nmcli, client):
    nmcli.fail_up.add("u-work")
    client.post("/wifi/connect", json={"uuid": "u-work"})
    wait_for_connect()
    assert client.get("/wifi/status").json["state"] == "failed"
    assert [c[c.index("uuid") + 1] for c in nmcli.calls] == ["u-work", "u-home"]


def test_password_is_not_logged(monkeypatch, caplog):
    def run(cmd, **kwargs):
        return subprocess.CompletedProcess(cmd, 1 if "add" in cmd else 0, "", "failed")
    monkeypatch.setattr(wifi_utils.subprocess, "run", run)
    with pytest.raises(wifi_utils.WifiError):
        wifi_utils.save_network("Cafe", "topsecret")
    assert "topsecret" not in caplog.text
