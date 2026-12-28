# InkyPi (Taiwan Edition / 台灣版)

<img src="./docs/images/inky_clock.jpg" />

This is a fork of [fatihak/InkyPi](https://github.com/fatihak/InkyPi), an open-source e-ink display powered by a Raspberry Pi. It adds two things for users in Taiwan:

- **Traditional Chinese web UI (繁體中文介面)**: switch the web UI between English and Traditional Chinese with one button.
- **Weather from the Central Weather Administration (中央氣象署, CWA)**: township-level forecasts, live station observations, weather and typhoon warnings, and optional air quality data from the Ministry of Environment.

Everything else works the same as upstream InkyPi. See [Upstream InkyPi](#upstream-inkypi) below for the original features, hardware list and general documentation.

---

## What's Different in This Fork

### 1. English / Traditional Chinese UI toggle (中英切換)

Every page of the web UI has a language switch button in its header.

- The translation happens in the browser, in [`src/static/scripts/translate.js`](./src/static/scripts/translate.js). That file holds an English→Traditional Chinese dictionary, plus regex patterns for messages that contain values (for example backend responses and relative times such as "5 minutes ago").
- It also translates text that pages change later through JavaScript, and messages shown in response modals and `alert()` dialogs.
- Your choice is saved in the browser (`localStorage['inkypi-lang']`), so it applies on every page and every visit.
- It translates **only the web UI**. The images sent to the e-paper display are not affected.
- It uses Taiwanese terms, for example 外掛 (plugin), 資料 (data) and 實例 (instance).

> **Contributors:** if you add or change any English text a user sees (in templates, a plugin's `settings.html`, or a JSON message from a blueprint), add its Traditional Chinese translation to `translate.js` too.

### 2. CWA weather provider (中央氣象署)

The Weather plugin has a new provider, **中央氣象署**, next to OpenWeatherMap and Open-Meteo.

| Feature | CWA Open Data source |
| --- | --- |
| Township forecast (3-day hourly and 1-week daily) | `F-D0047-xxx`, one dataset pair per county |
| Current conditions from the nearest weather stations | `O-A0003-001` / `O-A0001-001` |
| Weather and typhoon warnings (天氣特報 / 颱風警報) | `W-C0033-001` |
| Text forecast summary (天氣預報綜合描述) | from the township forecast |
| Air quality (AQI), optional | MOENV `aqx_p_432` |

**Setting it up:**

- Choose your location with the **縣市 (county)** and **鄉鎮市區 (district)** menus instead of entering latitude and longitude. The plugin uses the centre of the district you pick as its coordinates.
- Two new options: **Display alerts** (show weather and typhoon warnings) and **Display forecast text** (show the text summary). Both work only with the CWA provider.
- When either option is on and there is something to show, the layout switches to a more compact version to make room. Warnings are shown with their end time (`至 …`).
- If CWA does not return a value, that item is left out rather than filled with a made-up number.

**Code layout:**

- [`src/plugins/weather/weather.py`](./src/plugins/weather/weather.py): API calls, choosing the nearest station, and `parse_cwa_data()`, which builds the template values without any network access.
- [`src/plugins/weather/cwa_parser.py`](./src/plugins/weather/cwa_parser.py): pure functions that parse CWA responses. They accept both the current PascalCase field names and the older camelCase ones.
- [`tests/test_cwa_weather.py`](./tests/test_cwa_weather.py): unit tests for the parser.
- CWA API reference: <https://opendata.cwa.gov.tw/dist/opendata-swagger.html>

### 3. Multiple WiFi networks

The WiFi page (📶 on the main page) stores several networks. The device joins whichever saved one is in range, at boot and whenever it loses its current network. You can also scan, switch networks by hand, or forget one. If a manual switch fails, the device goes back to the previous network.

- Requires NetworkManager (Raspberry Pi OS Bookworm or later) and a WiFi interface named `wlan0`. Raspberry Pi 2 Model B has no built-in WiFi, so it needs a USB adapter.
- NetworkManager keeps the passwords, readable by root only. The web UI never shows them.
- The device does not leave a working network just because another saved one appears.
- With the hotspot from `install/setup-hotspot.sh` in `dual` mode, switching networks can drop hotspot clients for a few seconds. In `ap-only` mode, `wlan0` is the hotspot, so joining a network turns the hotspot off.

### 4. Hotspot-only web UI

The Pi stays on your WiFi for internet access and runs its own hotspot at the same time (`dual` mode, the default). Only devices on the hotspot can open the web UI; devices on your WiFi get a 403 error.

```bash
sudo bash install/setup-hotspot.sh      # prints the hotspot name and password
sudo systemctl restart inkypi.service   # needed if you changed AP_IP
```

Join the hotspot, then open <http://192.168.4.1/>. Anyone with the hotspot password can use the web UI.

- Your WiFi must not use `192.168.4.x` addresses too, or its devices would pass the check. If it does, choose another address: `sudo AP_IP=10.42.7.1 bash install/setup-hotspot.sh`.
- If the hotspot fails, use SSH: `ssh -L 8080:127.0.0.1:80 <user>@<pi>`, then open <http://localhost:8080>.

### 5. Other changes

- New Python dependencies: `shapely` and `geopandas`, in `install/requirements*.txt`.
- The settings page loads [Turf.js](https://turfjs.org/) from a CDN to find districts by point and compute district centres.
- Fixed the FullCalendar download URL in `install/update_vendors.sh`.
- The web UI only answers devices on the Pi's own hotspot (see below).

---

## Installation (this fork)

1. Clone this fork:
    ```bash
    git clone https://github.com/74207281/InkyPi.git
    cd InkyPi
    ```
2. **Add the geographic data files.** These files are listed in `.gitignore`, so cloning does not include them. Copy them into place yourself:

    | File | Where it goes | What it is |
    | --- | --- | --- |
    | `TOWN_MOI_1140318.geojson` | `src/static/` | Township boundaries from the Ministry of the Interior (內政部鄉鎮市區界線), used by the county/district menus |
    | `station.geojson` | `src/plugins/weather/shp/` | List of CWA weather stations, used to find the nearest stations |

3. Run the installer, exactly as in upstream InkyPi:
    ```bash
    sudo bash install/install.sh            # Pimoroni Inky
    sudo bash install/install.sh -W epd7in3f # Waveshare (put your model here)
    ```
4. **Add your API keys.** Open the web UI, go to **API Keys**, and add:
    - `CWA_API_KEY`: required for the CWA provider. Get a free key at <https://opendata.cwa.gov.tw/>.
    - `MOE_API_KEY`: optional, for AQI data. Get one at <https://data.moenv.gov.tw/>.

    You can also put these keys in a `.env` file in the repository root.
5. Add a **Weather** plugin instance, select **中央氣象署** as the provider, then choose your county and district.

### Local development (no Pi needed)

```bash
python3 -m venv venv && source venv/bin/activate
pip install -r install/requirements-dev.txt
bash install/update_vendors.sh
python src/inkypi.py --dev        # http://localhost:8080, uses a mock display
pytest                            # includes tests/test_cwa_weather.py
```

In dev mode, the rendered image is saved to `mock_display_output/latest.png`. Plugins that render HTML need Chromium or Google Chrome installed.

---

## Upstream InkyPi

The rest of this README summarises the original project. For full details, see the [upstream repository](https://github.com/fatihak/InkyPi).

### About

InkyPi is an open-source, customizable e-ink display powered by a Raspberry Pi. It shows the content you care about, and you set it up from a simple web interface.

**Features:**
- Paper-like look: sharp, simple visuals with no glare or backlight
- Update and configure the display from a web interface
- Fewer distractions: no LEDs, noise or notifications
- Easy to install and configure
- Open source, so you can modify it and write your own plugins
- Scheduled playlists that show different plugins at set times

**Plugins:** Image Upload, Daily Newspaper/Comic, Clock, AI Image/Text, Weather, Calendar, and others. To build your own, see [Building InkyPi Plugins](./docs/building_plugins.md). The [upstream wiki](https://github.com/fatihak/InkyPi/wiki) lists third-party plugins maintained by the community.

### Hardware

- Raspberry Pi (4 | 3 | Zero 2 W), ideally with a pre-soldered 40-pin header
- MicroSD card (8 GB or larger)
- E-ink display:
    - Pimoroni Inky Impression (13.3", 7.3", 5.7", 4") or Inky wHAT (4.2")
    - Waveshare e-Paper displays: Spectra 6 (E6) full colour, or black and white. Displays based on the IT8951 controller are **not** supported, and screens smaller than 4" are not recommended.
- A picture frame or 3D-printed stand. See [community.md](./docs/community.md).

### Waveshare display support

Inky displays configure themselves through the `inky` Python library. Waveshare displays instead need a driver for your specific model from the [Waveshare EPD library](https://github.com/waveshareteam/e-Paper/tree/master/RaspberryPi_JetsonNano/python/lib/waveshare_epd). Give the installer your model name with `-W`, without the `.py` extension, and it downloads the right driver.

### Update / Uninstall

```bash
git pull && sudo bash install/update.sh   # update
sudo bash install/uninstall.sh            # uninstall
```

For more on installation, see [installation.md](./docs/installation.md). If something goes wrong, see the [troubleshooting guide](./docs/troubleshooting.md), which also covers known issues on the Pi Zero W.

## License

Distributed under the GPL 3.0 License, see [LICENSE](./LICENSE). Fonts and icons have their own licences; see [Attribution](./docs/attribution.md). Weather data comes from CWA Open Data and MOENV Open Data under the Open Government Data License, Taiwan (政府資料開放授權條款).

## Acknowledgements

- [fatihak/InkyPi](https://github.com/fatihak/InkyPi), the original project. If you find it useful, consider [sponsoring the upstream author](https://github.com/sponsors/fatihak).
- [中央氣象署開放資料平臺](https://opendata.cwa.gov.tw/) and [環境部環境資料開放平臺](https://data.moenv.gov.tw/)
- Similar projects: [PaperPi](https://github.com/txoof/PaperPi), [InkyCal](https://github.com/aceinnolab/Inkycal), [PiInk](https://github.com/tlstommy/PiInk), [rpi_weather_display](https://github.com/sjnims/rpi_weather_display)
