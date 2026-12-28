#!/usr/bin/env bash
# Set up the e-paper Pi as its own WiFi access point with a captive portal.
# Target: Raspberry Pi Zero 2 W(H) on Raspberry Pi OS Bookworm (NetworkManager).
# Run as root:  sudo ./setup-hotspot.sh
#
# MODE=dual    (default) one radio does both jobs: wlan0 stays on your home WiFi for
#              internet (InkyPi plugins), and a virtual interface uap0 runs the hotspot
#              on the same channel. If there is no home WiFi, the hotspot runs alone.
# MODE=ap-only wlan0 itself becomes the hotspot. Most stable, but the Pi has no internet.
#
# Override defaults with env vars, e.g.:
#   sudo SSID=EPaper-Kitchen PSK='my-long-password' COUNTRY=TW MODE=dual ./setup-hotspot.sh
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"

MODE="${MODE:-dual}"
AP_IP="${AP_IP:-192.168.4.1}"
COUNTRY="${COUNTRY:-TW}"          # WiFi regulatory country (guess: Taiwan). Change if needed.
CHANNEL="${CHANNEL:-6}"            # used when there is no home WiFi to follow; 1, 6 or 11
CON_NAME="epaper-ap"
MAC_SUFFIX="$(tr -d ':' < /sys/class/net/wlan0/address | tail -c 5 | tr 'a-f' 'A-F')"
SSID="${SSID:-EPaper-$MAC_SUFFIX}"
PSK="${PSK:-$(tr -dc 'A-HJ-NP-Za-km-z2-9' < /dev/urandom | head -c 12)}"

case "$MODE" in
  dual)    AP_IFACE=uap0 ;;
  ap-only) AP_IFACE=wlan0 ;;
  *) echo "MODE must be dual or ap-only"; exit 1 ;;
esac

[[ $EUID -eq 0 ]] || { echo "Run with sudo"; exit 1; }
command -v nmcli >/dev/null || { echo "NetworkManager not found (need Raspberry Pi OS Bookworm or later)"; exit 1; }

echo "==> Setting WiFi country to $COUNTRY"
raspi-config nonint do_wifi_country "$COUNTRY" || true
rfkill unblock wifi || true
apt-get install -y iw avahi-daemon >/dev/null

if [[ $MODE == dual ]]; then
  if ! nmcli -t -f DEVICE,STATE device | grep -q '^wlan0:connected'; then
    echo "!! wlan0 is not on a home WiFi yet. Add one first (sudo nmtui, or Raspberry Pi Imager),"
    echo "   or continue: the hotspot will run alone on channel $CHANNEL until a home WiFi is added."
  fi
  echo "==> Installing boot service that creates uap0 and keeps the hotspot on wlan0's channel"
  install -m 755 "$HERE/epaper-ap-start.sh" /usr/local/sbin/epaper-ap-start.sh
  install -m 644 "$HERE/epaper-ap.service" /etc/systemd/system/epaper-ap.service
  /usr/local/sbin/epaper-ap-start.sh --create-only
fi

echo "==> Creating hotspot '$SSID' on $AP_IFACE at $AP_IP"
nmcli connection delete "$CON_NAME" >/dev/null 2>&1 || true
# In dual mode the boot service brings it up (after picking the channel), so no autoconnect.
AUTO=yes; [[ $MODE == dual ]] && AUTO=no
nmcli connection add type wifi ifname "$AP_IFACE" con-name "$CON_NAME" autoconnect "$AUTO" \
  ssid "$SSID" \
  802-11-wireless.mode ap 802-11-wireless.band bg 802-11-wireless.channel "$CHANNEL" \
  wifi-sec.key-mgmt wpa-psk wifi-sec.psk "$PSK" \
  wifi-sec.proto rsn wifi-sec.pairwise ccmp wifi-sec.group ccmp \
  ipv4.method shared ipv4.addresses "$AP_IP/24" \
  ipv6.method disabled \
  connection.autoconnect-priority 100

echo "==> Captive DNS: sign-in checks resolve to $AP_IP, so phones open the web UI on joining"
mkdir -p /etc/NetworkManager/dnsmasq-shared.d
sed "s/192\.168\.4\.1/$AP_IP/g" "$HERE/captive-dnsmasq.conf" \
  > /etc/NetworkManager/dnsmasq-shared.d/epaper-captive.conf

echo "==> Hostname epaper (also reachable as epaper.local over mDNS)"
hostnamectl set-hostname epaper
sed -i 's/^127\.0\.1\.1.*/127.0.1.1\tepaper/' /etc/hosts

# Save credentials for the NFC tag and the on-screen QR code
install -d -m 700 /etc/epaper
cat > /etc/epaper/hotspot.env <<CFG
SSID=$SSID
PSK=$PSK
AP_IP=$AP_IP
CHANNEL=$CHANNEL
CFG
chmod 600 /etc/epaper/hotspot.env

echo "==> Bringing hotspot up"
if [[ $MODE == dual ]]; then
  systemctl daemon-reload
  systemctl enable --now epaper-ap.service
else
  nmcli connection up "$CON_NAME"
fi

cat <<MSG

Hotspot is set up ($MODE mode).
  SSID:     $SSID
  Password: $PSK
  Page:     http://$AP_IP/
Saved to /etc/epaper/hotspot.env (root only).
Write these into the NFC tag (see the design doc), then reboot to confirm it comes back on its own.
MSG
