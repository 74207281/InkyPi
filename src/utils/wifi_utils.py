"""Manage saved WiFi networks through NetworkManager (nmcli).

NetworkManager stores the profiles (and passwords) and joins whichever saved network is in
range, at boot and whenever the current one is lost. This module only edits those profiles.
"""
import logging
import os
import re
import shutil
import subprocess
import threading

logger = logging.getLogger(__name__)

# Bind to wlan0: uap0, if present, belongs to the hotspot (see install/setup-hotspot.sh)
WIFI_IFACE = "wlan0"
CONNECT_TIMEOUT = 45
PSK_KEY_MGMT = ("wpa-psk", "sae")


class WifiError(RuntimeError):
    """WiFi problem with a message that can be shown to the user."""


def is_available():
    return shutil.which("nmcli") is not None


def _nmcli(*args, timeout=30):
    """Run nmcli and return stdout. Arguments are never logged as they may hold a password."""
    try:
        result = subprocess.run(
            ["nmcli", *args], capture_output=True, text=True, timeout=timeout,
            env={**os.environ, "LC_ALL": "C.UTF-8"},
        )
    except FileNotFoundError:
        raise WifiError("NetworkManager is not available on this device")
    except subprocess.TimeoutExpired:
        raise WifiError("NetworkManager did not respond in time")
    if result.returncode != 0:
        logger.error(f"nmcli failed with code {result.returncode}: {result.stderr.strip()}")
        raise WifiError("NetworkManager could not complete the request")
    return result.stdout


def split_terse(line):
    """Split a line of `nmcli -t` tabular output, where ':' and '\\' in values are escaped."""
    fields = [""]
    chars = iter(line)
    for char in chars:
        if char == "\\":
            fields[-1] += next(chars, "")
        elif char == ":":
            fields.append("")
        else:
            fields[-1] += char
    return fields


def _wifi_profiles():
    """All client WiFi profiles. Hotspot (access point) profiles are left out."""
    profiles = []
    for line in _nmcli("-t", "-f", "UUID,TYPE,DEVICE", "connection", "show").splitlines():
        uuid, conn_type, device = split_terse(line)
        if conn_type != "802-11-wireless":
            continue
        # Multiline output: one "property:value" per line, values are not escaped
        details = dict(
            row.split(":", 1) for row in _nmcli(
                "-t", "-e", "no", "-m", "multiline", "-f",
                "802-11-wireless.ssid,802-11-wireless.mode,802-11-wireless-security.key-mgmt",
                "connection", "show", "uuid", uuid).splitlines() if ":" in row
        )
        if details.get("802-11-wireless.mode") == "ap":
            continue
        profiles.append({
            "uuid": uuid,
            "ssid": details.get("802-11-wireless.ssid", ""),
            "key_mgmt": details.get("802-11-wireless-security.key-mgmt", ""),
            "device": device,
        })
    return profiles


def list_saved():
    return [
        {"uuid": p["uuid"], "ssid": p["ssid"], "active": bool(p["device"])}
        for p in sorted(_wifi_profiles(), key=lambda p: (not p["device"], p["ssid"].lower()))
    ]


def scan():
    """Networks in range, strongest first, one entry per name."""
    output = _nmcli("-t", "-f", "SSID,SIGNAL,SECURITY", "device", "wifi", "list",
                    "ifname", WIFI_IFACE, "--rescan", "yes")
    networks = {}
    for line in output.splitlines():
        ssid, signal, security = split_terse(line)
        signal = int(signal or 0)
        if ssid and (ssid not in networks or signal > networks[ssid]["signal"]):
            networks[ssid] = {"ssid": ssid, "signal": signal, "secured": security not in ("", "--")}
    return sorted(networks.values(), key=lambda n: -n["signal"])


def save_network(ssid, password="", hidden=False):
    """Store a network, or update the password of one that is already stored."""
    if not ssid or len(ssid.encode("utf-8")) > 32 or not ssid.isprintable():
        raise WifiError("WiFi name must be 1 to 32 characters")
    if password and not re.fullmatch(r"[ -~]{8,63}|[0-9A-Fa-f]{64}", password):
        raise WifiError("WiFi password must be 8 to 63 characters")

    existing = next((p for p in _wifi_profiles() if p["ssid"] == ssid), None)
    if existing:
        if not password:
            raise WifiError("This network is already saved. Enter a password to update it.")
        if existing["key_mgmt"] not in ("", *PSK_KEY_MGMT):
            raise WifiError("This network uses a login type that cannot be edited here")
        args = ["connection", "modify", "uuid", existing["uuid"], "connection.autoconnect", "yes"]
        key_mgmt = existing["key_mgmt"] or "wpa-psk"
        if hidden:
            args += ["802-11-wireless.hidden", "yes"]
    else:
        args = ["connection", "add", "type", "wifi", "ifname", WIFI_IFACE, "con-name", ssid,
                "autoconnect", "yes", "ssid", ssid, "802-11-wireless.hidden", "yes" if hidden else "no"]
        key_mgmt = "wpa-psk"
    if password:
        args += ["802-11-wireless-security.key-mgmt", key_mgmt,
                 "802-11-wireless-security.psk", password]
    _nmcli(*args)


def _find(uuid):
    """Look up a saved client network, so the hotspot can't be changed through this module."""
    profile = next((p for p in _wifi_profiles() if p["uuid"] == uuid), None)
    if not profile:
        raise WifiError("Saved network not found")
    return profile


def forget_network(uuid):
    _nmcli("connection", "delete", "uuid", _find(uuid)["uuid"])


# Switching networks can drop the browser's connection and takes a while, so it runs in the
# background and the page polls for the result.
_connect_lock = threading.Lock()
_connect_status = {"state": "idle", "ssid": ""}


def connect_status():
    return dict(_connect_status)


def _activate(uuid):
    _nmcli("-w", str(CONNECT_TIMEOUT), "connection", "up", "uuid", uuid, "ifname", WIFI_IFACE,
           timeout=CONNECT_TIMEOUT + 10)


def _connect_worker(target, previous):
    global _connect_status
    state = "failed"
    try:
        _activate(target["uuid"])
        state = "connected"
    except Exception as e:
        logger.warning(f"Could not join the selected WiFi network: {e}")
        if previous and previous["uuid"] != target["uuid"]:
            try:
                _activate(previous["uuid"])
            except Exception as e:
                logger.error(f"Could not return to the previous WiFi network: {e}")
    finally:
        _connect_status = {"state": state, "ssid": target["ssid"]}
        _connect_lock.release()


def start_connect(uuid):
    """Switch to a saved network, returning to the current one if that fails."""
    global _connect_status
    if not _connect_lock.acquire(blocking=False):
        raise WifiError("Already connecting to a network")
    try:
        target = _find(uuid)
        previous = next((p for p in _wifi_profiles() if p["device"] == WIFI_IFACE), None)
        _connect_status = {"state": "connecting", "ssid": target["ssid"]}
        threading.Thread(target=_connect_worker, args=(target, previous), daemon=True).start()
    except BaseException:
        _connect_status = {"state": "idle", "ssid": ""}
        _connect_lock.release()
        raise
