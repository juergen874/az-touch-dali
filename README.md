<p align="center">
  <b><a href="#-english">🇬🇧 English</a></b> &nbsp;•&nbsp; <b><a href="#-deutsch">🇩🇪 Deutsch</a></b>
</p>

---

<a name="-english"></a>
# AZ-Touch DALI-2 Touch Controller (ESP32 / MicroPython)

A standalone, offline-capable **DALI-2 lighting controller & commissioning tool** built with MicroPython for the **AZ-Delivery AZ-Touch MOD** (ESP32 + 2.4"/2.8" ILI9341 TFT + XPT2046 resistive touchscreen).

> Built upon the display & touch drivers from [az-touch-esp32](https://github.com/juergen874/az-touch-esp32).

---

## ✨ Features

- **Offline Tile Interface (`dali_tiles.py`):**
  - **6 Customizable Tiles:** Control individual short addresses (`a0..a63`), groups (`g0..g15`), or broadcast (`bc`).
  - **Short tap:** Toggle light / group / broadcast ON or OFF.
  - **Long press (600 ms):** Dimming screen with `-` / `+` hold-to-dim, interactive touch slider bar, `ON` / `OFF`, and `BACK`.
  - **Bus sync on startup:** Reads `QUERY ACTUAL LEVEL` on boot so tiles match actual lamp states.
  - **Quick Scenes (`S1`–`S4`):** Short tap recalls a saved scene; long press saves current brightness levels persistently (`/scenes.json` + DALI scenes).
- **Commissioning & Setup Menu (`dali_setup.py`):**
  - **Bus Scan:** Scans short addresses `0..63` with progress bar, shows brightness & status; tap any row to blink the fixture.
  - **Addressing:** Binary-search DALI commissioning (`NEW ONLY` for unaddressed gear, or `RESET ALL` with confirmation).
  - **Groups (`G0`–`G15`):** Select a light (blinks for visual identification) and toggle group memberships with `[x]` / `[ ]`.
  - **Scenes:** Save and recall scenes `1..4`.
  - **Diagnostics:** Evaluates DALI status bytes (`QUERY STATUS`) and lists lamp failures, control gear errors, or unresponsive devices.
  - **Display, PIN & Language (`dali_lang.py`):** Backlight brightness (`20..100%`), sleep timer (`10s` / `30s` / `60s` / `Never`), beep toggle, optional setup PIN, and live **English / German** language switching (`/settings.json`).
- **Bit-Banged DALI-2 Master + Manchester RX (`drivers/dali.py`):**
  - 1200 baud Manchester TX and edge-resynchronized 8-bit backward-frame RX decoder on GPIO 32 / GPIO 33.

---

## 📌 Pinout (AZ-Touch MOD ESP32)

| Component | Signal | ESP32 GPIO | Description |
| :--- | :--- | :--- | :--- |
| **Display (ILI9341)** | `TFT_CS` | **GPIO 5** | Display Chip Select |
| | `TFT_DC` | **GPIO 4** | Data / Command |
| | `TFT_RST` | **GPIO 22** | Hardware Reset |
| | `LED` | **GPIO 15** | Backlight (PWM via Transistor T1, Inverted) |
| **Touch (XPT2046)** | `T_CS` | **GPIO 14** | Touch Controller Chip Select |
| | `T_IRQ` | **GPIO 27** | Touch Interrupt (Active LOW on touch) |
| **Shared SPI Bus** | `SCK` | **GPIO 18** | SPI Clock (VSPI SCK) |
| | `MOSI` | **GPIO 23** | SPI Data to Display/Touch (VSPI MOSI) |
| | `MISO` | **GPIO 19** | SPI Data from Touch (VSPI MISO) |
| **Beeper / Audio** | `BEEPER` | **GPIO 21** | Piezo Buzzer (PWM via Transistor T2) |
| **DALI Bus Interface** | `DALI_TX` | **GPIO 32** | DALI Transmit (`1` pulls bus LOW) |
| | `DALI_RX` | **GPIO 33** | DALI Receive (Idle `HIGH`) |

---

## 🔌 DALI Hardware Wiring & Schematic

![AZ-Touch DALI Schematic](docs/dali_schematic.svg)

### Power & Bus Supply (16V DC)
- Connect a **16V DC power supply** (e.g. 16V / 1.5A) to the AZ-Touch `VIN (+)` / `GND (-)` terminals; the integrated DC-DC buck regulator supplies **5.0V** to the ESP32 DevKitC.
- **DALI Bus Feed:** `+16V` feeds `DA+` through the current-limiting power resistor **`R_BUS` (100 Ω, 3W–5W)** (~160 mA short-circuit limit). `GND` connects to `DA-`.

### Failsafe TX Stage (`GPIO 32` → DALI Bus)
- **Idle (`GPIO 32 = 0V`):** `OK1` (`PC817`) is off, **`R_BE` (10 kΩ)** holds the base of `Q1` (`BC337` / `BD139`) at 0V, so `Q1` stays safely off during boot/reset and the bus remains at **~16V**.
- **Active Pulse (`GPIO 32 = 3.3V`):** Current flows via **`R1` (330 Ω)** through `OK1`, switching base current via **`R2` (1 kΩ)** into `Q1` (`BC337`), pulling the DALI bus cleanly down to **~0.2–0.7V**.

### RX Stage (DALI Bus → `GPIO 33`)
- **`ZD1` (8.2V Zener)** + **`R4` (1 kΩ)** + `OK2` (`PC817`) sets a switching threshold of **~9.4V** (reliably distinguishes DALI High > 9.5V from DALI Low < 4.5V).
- **Signal polarity note:** `drivers/dali.py` expects **`GPIO 33` = `HIGH` (`1`) at 16V idle** and **`LOW` (`0`) during an active bus pulse** (e.g. non-inverting emitter-follower / `R3` 4.7 kΩ pulldown on `OK2`). If your `OK2` collector is wired directly to `GPIO 33` with a `4.7 kΩ` pull-up to `3.3V` (inverting, as drawn in the classic schematic), invert the `rx.value()` reads in `drivers/dali.py`.

### Bill of Materials (BOM)

| Part | Value / Type | Function |
| :--- | :--- | :--- |
| **OK1, OK2** | `PC817` (DIP-4) | Galvanic isolation TX / RX |
| **Q1** | `BC337` (TO-92, 800 mA) or `BD139` | DALI bus switch transistor |
| **ZD1** | Zener diode `8.2V` (0.5 W) | RX voltage threshold (~9.4V) |
| **R_BUS** | `100 Ω` (**3W–5W**) | DALI bus current limiter (~160 mA) |
| **R1** | `330 Ω` (0.25 W) | `OK1` LED series resistor |
| **R2, R4** | `1 kΩ` (0.25 W) | `Q1` base drive & `OK2` LED current limit |
| **R_BE** | `10 kΩ` (0.25 W) | Failsafe base pulldown for `Q1` |
| **R3** | `4.7 kΩ` (0.25 W) | `GPIO 33` RX pull-up / pulldown |

---

## 📂 Project Structure

```text
az-touch-dali/
├── boot.py               # Optional Wi-Fi & WebREPL initialization
├── main.py               # Autostart (launches dali_tiles.start())
├── dali_tiles.py         # Tile UI, dimming screen & scene footer
├── dali_setup.py         # Commissioning menu (scan, address, groups, scenes, diag, display)
├── dali_lang.py          # English / German translations
├── docs/
│   └── dali_schematic.svg # Hardware schematic (AZ-Touch MOD + DALI interface)
├── drivers/
│   ├── dali.py           # Bit-banged DALI-2 TX/RX driver & commissioning
│   ├── ili9341.py        # MicroPython ILI9341 display driver
│   └── xpt2046.py        # MicroPython XPT2046 touch driver
├── tools/
│   ├── webrepl_cli.py    # CLI tool for wireless file transfer
│   └── esp_exec.py       # Remote execution helper via WebREPL
└── README.md
```

---

## 🚀 Installation & Quick Start

### 1. Transfer Files to ESP32

#### Via WebREPL (Wi-Fi):
```bash
python3 tools/webrepl_cli.py -p <PASSWORD> drivers/ili9341.py <ESP_IP>:ili9341.py
python3 tools/webrepl_cli.py -p <PASSWORD> drivers/xpt2046.py <ESP_IP>:xpt2046.py
python3 tools/webrepl_cli.py -p <PASSWORD> drivers/dali.py <ESP_IP>:dali.py
python3 tools/webrepl_cli.py -p <PASSWORD> dali_lang.py <ESP_IP>:dali_lang.py
python3 tools/webrepl_cli.py -p <PASSWORD> dali_setup.py <ESP_IP>:dali_setup.py
python3 tools/webrepl_cli.py -p <PASSWORD> dali_tiles.py <ESP_IP>:dali_tiles.py
python3 tools/webrepl_cli.py -p <PASSWORD> main.py <ESP_IP>:main.py
```

#### Via USB / mpremote:
```bash
mpremote connect /dev/ttyUSB0 fs cp drivers/ili9341.py :ili9341.py
mpremote connect /dev/ttyUSB0 fs cp drivers/xpt2046.py :xpt2046.py
mpremote connect /dev/ttyUSB0 fs cp drivers/dali.py :dali.py
mpremote connect /dev/ttyUSB0 fs cp dali_lang.py :dali_lang.py
mpremote connect /dev/ttyUSB0 fs cp dali_setup.py :dali_setup.py
mpremote connect /dev/ttyUSB0 fs cp dali_tiles.py :dali_tiles.py
mpremote connect /dev/ttyUSB0 fs cp main.py :main.py
```

### 2. Optional Custom Tile Configuration (`/config.json`)
Upload `/config.json` to customize up to 6 tiles (`aN` = short address `0..63`, `gN` = group `0..15`, `bc` = broadcast):
```json
{
  "tiles": [
    {"name": "Office", "target": "g0"},
    {"name": "Hallway", "target": "g1"},
    {"name": "Desk", "target": "a0"},
    {"name": "ALL", "target": "bc"}
  ]
}
```

### 3. Run & Switch Language
After `machine.reset()`, the ESP32 boots directly into the DALI controller (works offline even without Wi-Fi). To switch to English on the touchscreen, tap **SETUP → Display → Sprache: Deutsch**.

---

## 📄 License
MIT License. Free for private and commercial use.

---
---

<a name="-deutsch"></a>
# 🇩🇪 Deutsche Beschreibung

# AZ-Touch DALI-2 Touch-Steuerung (ESP32 / MicroPython)

Eine eigenständige, komplett offline-fähige **DALI-2 Lichtsteuerung & Inbetriebnahme-Oberfläche** in MicroPython für das **AZ-Delivery AZ-Touch MOD** (ESP32 + 2.4"/2.8" ILI9341 TFT + resistiver XPT2046 Touchscreen).

> Basiert auf den Display- und Touch-Treibern von [az-touch-esp32](https://github.com/juergen874/az-touch-esp32).

---

## ✨ Features

- **Offline Kachel-Bedienung (`dali_tiles.py`):**
  - **6 Kacheln:** Steuert Einzeladressen (`a0..a63`), Gruppen (`g0..g15`) oder Broadcast (`bc`).
  - **Kurz tippen:** Leuchte / Gruppe / Broadcast ein- oder ausschalten.
  - **Lang halten (600 ms):** Dimmseite mit `-` / `+` (Halten zum Weiterdimmen), Touch-Dimmbalken, `EIN` / `AUS` und `ZURUECK`.
  - **Statusabgleich beim Start:** Liest beim Booten die echten Bus-Helligkeiten (`QUERY ACTUAL LEVEL`) ein.
  - **Schnellszenen (`S1`–`S4`):** Kurz tippen ruft eine Szene ab; lang halten speichert die aktuellen Helligkeiten dauerhaft (`/scenes.json` + DALI-Szenen).
- **Inbetriebnahme- & Einstellungsmenü (`dali_setup.py`):**
  - **Bus scannen:** Scannt Kurzadressen `0..63` mit Fortschrittsbalken, zeigt Helligkeit & Status; Tipp auf eine Zeile lässt die Leuchte blinken.
  - **Adressieren:** Binärsuche für DALI-Kurzadressen (`NUR NEUE` oder `ALLE NEU` mit Bestätigung).
  - **Gruppen (`G0`–`G15`):** Leuchte auswählen (blinkt zur Kontrolle) und Gruppenzuordnung per `[x]` / `[ ]` umschalten.
  - **Szenen:** Szenen `1..4` speichern und abrufen.
  - **Diagnose:** Wertet DALI-Statusbytes aus und listet Lampenfehler, Vorschaltgerätefehler sowie fehlende Antworten auf.
  - **Display, PIN & Sprache (`dali_lang.py`):** Display-Helligkeit (`20..100 %`), Abschaltzeit (`10s` / `30s` / `60s` / `Nie`), Tastenton, optionale Setup-PIN und Umschaltung **Deutsch / Englisch** (`/settings.json`).
- **Bit-Banging DALI-2 Master + Manchester-Empfänger (`drivers/dali.py`):**
  - 1200-Baud-Manchester-Sender und flankensynchronisierter 8-Bit-Rückkanal-Dekoder auf GPIO 32 / GPIO 33.

---

## 📌 Pinbelegung (AZ-Touch MOD ESP32)

| Komponente | Signal | ESP32 GPIO | Beschreibung |
| :--- | :--- | :--- | :--- |
| **Display (ILI9341)** | `TFT_CS` | **GPIO 5** | Display Chip Select |
| | `TFT_DC` | **GPIO 4** | Data / Command |
| | `TFT_RST` | **GPIO 22** | Hardware Reset |
| | `LED` | **GPIO 15** | Hintergrundbeleuchtung (PWM via Transistor T1, Invertiert) |
| **Touch (XPT2046)** | `T_CS` | **GPIO 14** | Touch Controller Chip Select |
| | `T_IRQ` | **GPIO 27** | Touch Interrupt (Active LOW bei Berührung) |
| **Gemeinsamer SPI-Bus** | `SCK` | **GPIO 18** | SPI Taktleitung (VSPI SCK) |
| | `MOSI` | **GPIO 23** | SPI Daten zum Display/Touch (VSPI MOSI) |
| | `MISO` | **GPIO 19** | SPI Daten vom Touch (VSPI MISO) |
| **Beeper / Akustik** | `BEEPER` | **GPIO 21** | Piezo-Buzzer (PWM via Transistor T2) |
| **DALI-Bus-Interface** | `DALI_TX` | **GPIO 32** | DALI Senden (`1` zieht den Bus auf LOW) |
| | `DALI_RX` | **GPIO 33** | DALI Empfangen (Idle `HIGH`) |

---

## 🔌 DALI Hardware-Verschaltung & Schaltplan

![AZ-Touch DALI Schaltplan](docs/dali_schematic.svg)

### Strom- & Busversorgung (16V DC)
- Ein **16V-DC-Netzteil** (z. B. 16V / 1,5A) versorgt den AZ-Touch MOD über `VIN (+)` / `GND (-)`; der integrierte DC-DC-Regler erzeugt **5,0 V** für das ESP32 DevKitC.
- **DALI-Speisung:** `+16V` speist `DA+` über den Leistungswiderstand **`R_BUS` (100 Ω, 3W–5W)** (~160 mA Kurzschlussbegrenzung). `GND` liegt an `DA-`.

### Failsafe-Sendezweig (`GPIO 32` → DALI-Bus)
- **Ruhezustand (`GPIO 32 = 0V`):** `OK1` (`PC817`) sperrt, **`R_BE` (10 kΩ)** hält die Basis von `Q1` (`BC337` / `BD139`) sicher auf 0V – bei Boot oder Reset bleibt der Bus frei auf **~16V**.
- **Aktiver Puls (`GPIO 32 = 3,3V`):** Über **`R1` (330 Ω)** leitet `OK1` und speist über **`R2` (1 kΩ)** die Basis von `Q1` (`BC337`), sodass der Bus sauber auf **~0,2–0,7V** gezogen wird.

### Empfangszweig (DALI-Bus → `GPIO 33`)
- **`ZD1` (Z-Diode 8,2V)** + **`R4` (1 kΩ)** + `OK2` (`PC817`) ergeben eine Schaltschwelle von **~9,4V** (sichere Trennung zwischen DALI-High > 9,5V und DALI-Low < 4,5V).
- **Hinweis zur Signalpolarität:** `drivers/dali.py` erwartet am **`GPIO 33` im 16V-Ruhezustand `HIGH` (`1`)** und beim **aktiven Bus-Puls `LOW` (`0`)** (nicht-invertierend, z. B. Emitterfolger mit `R3` 4,7 kΩ Pull-Down). Bei klassischer Kollektor-Beschaltung mit Pull-Up an `3,3V` (invertierend wie im Grundschaltplan) muss `rx.value()` in `drivers/dali.py` invertiert ausgewertet werden.

### Stückliste (BOM)

| Bauteil | Wert / Typ | Funktion |
| :--- | :--- | :--- |
| **OK1, OK2** | `PC817` (DIP-4) | Galvanische Trennung TX / RX |
| **Q1** | `BC337` (TO-92, 800 mA) oder `BD139` | DALI-Bus-Schalttransistor |
| **ZD1** | Z-Diode `8,2V` (0,5 W) | RX-Schaltschwelle (~9,4V) |
| **R_BUS** | `100 Ω` (**3W–5W**) | DALI-Bus-Strombegrenzung (~160 mA) |
| **R1** | `330 Ω` (0,25 W) | Vorwiderstand für `OK1` |
| **R2, R4** | `1 kΩ` (0,25 W) | Basisstrom `Q1` & Strombegrenzung `OK2` |
| **R_BE** | `10 kΩ` (0,25 W) | Failsafe-Basis-Pulldown für `Q1` |
| **R3** | `4,7 kΩ` (0,25 W) | `GPIO 33` RX Pull-Up / Pull-Down |

---

## 📂 Projektstruktur

```text
az-touch-dali/
├── boot.py               # Optionale WLAN- & WebREPL-Initialisierung
├── main.py               # Autostart (startet dali_tiles.start())
├── dali_tiles.py         # Kachel-UI, Dimmseite & Szenenleiste
├── dali_setup.py         # Einstellungsmenü (Scan, Adressieren, Gruppen, Szenen, Diagnose, Display)
├── dali_lang.py          # Übersetzungen Deutsch / Englisch
├── docs/
│   └── dali_schematic.svg # Hardware-Schaltplan (AZ-Touch MOD + DALI-Interface)
├── drivers/
│   ├── dali.py           # Bit-Banging DALI-2 TX/RX-Treiber & Adressierung
│   ├── ili9341.py        # MicroPython ILI9341 Display-Treiber
│   └── xpt2046.py        # MicroPython XPT2046 Touch-Treiber
├── tools/
│   ├── webrepl_cli.py    # CLI-Tool für drahtlose Dateiübertragung
│   └── esp_exec.py       # Skript zur Remote-Codeausführung via WebREPL
└── README.md
```

---

## 🚀 Installation & Schnellstart

### 1. Dateien auf den ESP32 übertragen

#### Über WebREPL (WLAN):
```bash
python3 tools/webrepl_cli.py -p <PASSWORT> drivers/ili9341.py <ESP_IP>:ili9341.py
python3 tools/webrepl_cli.py -p <PASSWORT> drivers/xpt2046.py <ESP_IP>:xpt2046.py
python3 tools/webrepl_cli.py -p <PASSWORT> drivers/dali.py <ESP_IP>:dali.py
python3 tools/webrepl_cli.py -p <PASSWORT> dali_lang.py <ESP_IP>:dali_lang.py
python3 tools/webrepl_cli.py -p <PASSWORT> dali_setup.py <ESP_IP>:dali_setup.py
python3 tools/webrepl_cli.py -p <PASSWORT> dali_tiles.py <ESP_IP>:dali_tiles.py
python3 tools/webrepl_cli.py -p <PASSWORT> main.py <ESP_IP>:main.py
```

#### Über USB / mpremote:
```bash
mpremote connect /dev/ttyUSB0 fs cp drivers/ili9341.py :ili9341.py
mpremote connect /dev/ttyUSB0 fs cp drivers/xpt2046.py :xpt2046.py
mpremote connect /dev/ttyUSB0 fs cp drivers/dali.py :dali.py
mpremote connect /dev/ttyUSB0 fs cp dali_lang.py :dali_lang.py
mpremote connect /dev/ttyUSB0 fs cp dali_setup.py :dali_setup.py
mpremote connect /dev/ttyUSB0 fs cp dali_tiles.py :dali_tiles.py
mpremote connect /dev/ttyUSB0 fs cp main.py :main.py
```

### 2. Optionale Kachel-Konfiguration (`/config.json`)
Mit einer `/config.json` auf dem ESP32 lassen sich bis zu 6 Kacheln frei belegen (`aN` = Kurzadresse `0..63`, `gN` = Gruppe `0..15`, `bc` = Broadcast):
```json
{
  "tiles": [
    {"name": "Buero", "target": "g0"},
    {"name": "Flur", "target": "g1"},
    {"name": "Lampe 0", "target": "a0"},
    {"name": "ALLE", "target": "bc"}
  ]
}
```

### 3. Starten
Nach einem Neustart (`machine.reset()`) startet der ESP32 direkt in die DALI-Steuerung (auch komplett ohne WLAN).

---

## 📄 Lizenz
MIT License. Freie Verwendung für private und kommerzielle Projekte.
