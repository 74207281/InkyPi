#!/usr/bin/env bash
# Runs the hotspot on a virtual interface (uap0) beside wlan0 on the Pi Zero 2 W's single radio.
# The radio can only be on one channel, so the hotspot must use the same channel as the
# home WiFi that wlan0 is connected to. This script picks that channel, starts the hotspot,
# and then watches: if wlan0 moves to another channel (router change, reconnect), it restarts
# the hotspot on the new channel. Phones on the hotspot drop for a few seconds when that happens.
#
#   epaper-ap-start.sh                run as the service (start + watch)
#   epaper-ap-start.sh --create-only  just create uap0 (used by setup-hotspot.sh)
set -u
CON=epaper-ap
ENV=/etc/epaper/hotspot.env
DEFAULT_CH=6
[[ -r $ENV ]] && . "$ENV" && DEFAULT_CH="${CHANNEL:-6}"

create_uap0() {
  if ! iw dev uap0 info >/dev/null 2>&1; then
    iw dev wlan0 interface add uap0 type __ap
    # Give uap0 its own locally administered MAC so phones and the router don't mix the two up
    mac=$(cat /sys/class/net/wlan0/address)
    ip link set uap0 address "02:${mac#*:}"
  fi
  nmcli device set uap0 managed yes >/dev/null 2>&1 || true
}

sta_channel() { iw dev wlan0 info 2>/dev/null | awk '/channel/{print $2; exit}'; }
ap_channel()  { iw dev uap0 info 2>/dev/null | awk '/channel/{print $2; exit}'; }

start_ap() {
  local ch=$1
  echo "starting hotspot on channel $ch"
  nmcli connection down "$CON" >/dev/null 2>&1 || true
  nmcli connection modify "$CON" 802-11-wireless.channel "$ch"
  nmcli connection up "$CON" ifname uap0 || echo "hotspot failed to start on channel $ch"
}

create_uap0
[[ ${1:-} == --create-only ]] && exit 0

# Give wlan0 up to 45 s after boot to join the home WiFi
for _ in $(seq 45); do [[ -n $(sta_channel) ]] && break; sleep 1; done
ch=$(sta_channel); ch=${ch:-$DEFAULT_CH}
start_ap "$ch"

# Watch for channel changes or a dead hotspot
while sleep 20; do
  want=$(sta_channel); want=${want:-$(ap_channel)}; want=${want:-$DEFAULT_CH}
  have=$(ap_channel)
  if [[ -z $have || $have != "$want" ]]; then
    start_ap "$want"
  fi
done
