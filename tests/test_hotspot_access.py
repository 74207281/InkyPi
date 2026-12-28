import os
import sys

import pytest
from flask import Flask

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from utils.hotspot_access import get_hotspot_ip, restrict_to_hotspot


@pytest.fixture
def client():
    app = Flask(__name__)
    restrict_to_hotspot(app, "192.168.4.1")
    app.add_url_rule("/", view_func=lambda: "ui", methods=["GET", "POST"])
    return app.test_client()


def get(client, addr, host="192.168.4.1", **headers):
    return client.get("/", base_url=f"http://{host}", headers=headers,
                      environ_overrides={"REMOTE_ADDR": addr})


@pytest.mark.parametrize("addr", ["192.168.4.23", "127.0.0.1"])
def test_hotspot_and_pi_are_allowed(client, addr):
    assert get(client, addr).status_code == 200


@pytest.mark.parametrize("addr", ["192.168.1.5", "192.168.5.23", "8.8.8.8"])
def test_other_networks_are_refused(client, addr):
    assert get(client, addr).status_code == 403
    assert get(client, addr, **{"X-Forwarded-For": "192.168.4.23"}).status_code == 403


def test_sign_in_check_opens_web_ui(client):
    response = get(client, "192.168.4.23", host="captive.apple.com")
    assert response.status_code == 302
    assert response.location == "http://192.168.4.1/"


def test_hotspot_ip_comes_from_setup(tmp_path):
    env = tmp_path / "hotspot.env"
    env.write_text("SSID=EPaper\nPSK=x\nAP_IP=10.9.0.1\nCHANNEL=6\n")
    assert get_hotspot_ip(env) == "10.9.0.1"
    env.write_text("AP_IP=nonsense\n")
    assert get_hotspot_ip(env) == "192.168.4.1"
    assert get_hotspot_ip(tmp_path / "missing") == "192.168.4.1"
