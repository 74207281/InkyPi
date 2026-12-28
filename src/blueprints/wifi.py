from flask import Blueprint, request, jsonify, render_template
from utils import wifi_utils
from utils.wifi_utils import WifiError
import logging

logger = logging.getLogger(__name__)
wifi_bp = Blueprint("wifi", __name__)


@wifi_bp.errorhandler(WifiError)
def handle_wifi_error(error):
    return jsonify({"error": str(error)}), 400


def _json_body():
    # Requiring a JSON content type keeps other websites from posting here with a plain form
    data = request.get_json()
    if not isinstance(data, dict):
        raise WifiError("Invalid request")
    return data


@wifi_bp.route('/wifi')
def wifi_page():
    return render_template('wifi.html', available=wifi_utils.is_available())


@wifi_bp.route('/wifi/saved')
def saved_networks():
    return jsonify({"networks": wifi_utils.list_saved()})


@wifi_bp.route('/wifi/scan', methods=['POST'])
def scan_networks():
    return jsonify({"networks": wifi_utils.scan()})


@wifi_bp.route('/wifi/save', methods=['POST'])
def save_network():
    data = _json_body()
    wifi_utils.save_network(
        str(data.get("ssid") or ""), str(data.get("password") or ""), data.get("hidden") is True)
    return jsonify({"success": True, "message": "WiFi network saved."})


@wifi_bp.route('/wifi/forget', methods=['POST'])
def forget_network():
    wifi_utils.forget_network(str(_json_body().get("uuid") or ""))
    return jsonify({"success": True, "message": "WiFi network removed."})


@wifi_bp.route('/wifi/connect', methods=['POST'])
def connect_network():
    wifi_utils.start_connect(str(_json_body().get("uuid") or ""))
    return jsonify({"success": True})


@wifi_bp.route('/wifi/status')
def connect_status():
    return jsonify(wifi_utils.connect_status())
