"""/api/current_image must work when the process runs in a non-English locale."""
import locale
import os
import sys

import pytest
from flask import Flask

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "src"))

from blueprints import main  # noqa: E402


@pytest.fixture
def client(tmp_path, monkeypatch):
    image = tmp_path / "static" / "images" / "current_image.png"
    image.parent.mkdir(parents=True)
    image.write_bytes(b"png")
    monkeypatch.setattr(main, "__file__", str(tmp_path / "blueprints" / "main.py"))
    app = Flask(__name__)
    app.register_blueprint(main.main_bp)
    return app.test_client()


@pytest.fixture
def chinese_locale():
    previous = locale.setlocale(locale.LC_ALL)
    try:
        locale.setlocale(locale.LC_ALL, "zh_TW.UTF-8")
    except locale.Error:
        pytest.skip("zh_TW.UTF-8 locale not installed")
    yield
    locale.setlocale(locale.LC_ALL, previous)


def test_headers_are_latin1_in_chinese_locale(client, chinese_locale):
    response = client.get("/api/current_image")
    assert response.status_code == 200
    assert response.data == b"png"
    str(response.headers).encode("latin-1")


def test_conditional_request(client, chinese_locale):
    last_modified = client.get("/api/current_image").headers["Last-Modified"]
    headers = {"If-Modified-Since": last_modified}
    assert client.get("/api/current_image", headers=headers).status_code == 304
    old = {"If-Modified-Since": "Mon, 01 Jan 2024 00:00:00 GMT"}
    assert client.get("/api/current_image", headers=old).status_code == 200
