"""Only let devices on the Pi's own hotspot (and the Pi itself) use the web UI."""
import ipaddress
import logging
import socket

from flask import abort, redirect, request

logger = logging.getLogger(__name__)

HOTSPOT_ENV = "/etc/epaper/hotspot.env"  # written by install/setup-hotspot.sh
DEFAULT_AP_IP = "192.168.4.1"


def get_hotspot_ip(path=HOTSPOT_ENV):
    try:
        with open(path) as f:
            for line in f:
                key, _, value = line.strip().partition("=")
                if key == "AP_IP":
                    return str(ipaddress.IPv4Address(value))
    except (OSError, ValueError) as e:
        logger.warning(f"Using the default hotspot address {DEFAULT_AP_IP}: {e}")
    return DEFAULT_AP_IP


def restrict_to_hotspot(app, ap_ip):
    network = ipaddress.ip_network(f"{ap_ip}/24", strict=False)
    hostname = socket.gethostname().lower()
    own_names = {ap_ip, hostname, f"{hostname}.local"}

    @app.before_request
    def check_client():
        client = ipaddress.ip_address(request.remote_addr)
        if client.is_loopback:
            return None
        if client not in network:
            abort(403)
        # Phones check for a sign-in page on joining. Their check is sent here by the hotspot's
        # DNS (install/captive-dnsmasq.conf); redirecting it makes the phone open the web UI.
        if request.host.split(":")[0].lower() not in own_names:
            return redirect(f"http://{ap_ip}/")
        return None
