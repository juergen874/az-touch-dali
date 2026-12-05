<p align="center">
  <b><a href="#-english">🇬🇧 English</a></b> &nbsp;•&nbsp; <b><a href="#-deutsch">🇩🇪 Deutsch</a></b>
</p>

---

<a name="-english"></a>
# AZ-Touch DALI-2 Touch Controller (ESP32 / MicroPython)

A standalone, offline-capable **DALI-2 lighting controller & commissioning tool** built with MicroPython for the **AZ-Delivery AZ-Touch MOD** (ESP32 + 2.4"/2.8" ILI9341 TFT + XPT2046 resistive touchscreen).

> Built upon the display & touch drivers from [az-touch-esp32](https://github.com/juergen874/az-touch-esp32).  
> 🌐 **Project Page & Schematic:** [juergen874.github.io/az-touch-dali](https://juergen874.github.io/az-touch-dali/)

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

## 🔌 Hardware Wiring (Waveshare DALI-2 Board)

![AZ-Touch + Waveshare DALI-2 Schematic](docs/dali_schematic.svg)

This project uses the **Waveshare DALI-2 Expansion Module** (e.g. `Pico-DALI2` with `EL1018` optocouplers and `MB10F` bridge rectifier) wired to the free ESP32 GPIOs on the AZ-Touch MOD:

| ESP32 / AZ-Touch | Waveshare DALI-2 Board | Signal / Function |
| :--- | :--- | :--- |
| **`3.3V`** (`3V3`) | `3V3` / `VCC` | 3.3V logic power supply for the Waveshare DALI-2 board |
| *(optional `5V`)* | `VSYS` *(5V)* | Only powers the red Power-LED via a `5.1 kΩ` resistor (no 5V on GPIOs) |
| **`GND`** | `GND` | Common ground (SELV side) |
| **`GPIO 32`** (`DALI_TX`) | `TX` (Input) | 1200 baud Manchester TX (`HIGH` pulls DALI bus LOW, `LOW` = bus idle) |
| **`GPIO 33`** (`DALI_RX`) | `RX` (Output) | 1200 baud Manchester RX (`HIGH` at ~16V bus idle, `LOW` on active pulse) |
| — | `DA1`, `DA2` | Polarity-independent 2-wire DALI bus (connected to external DALI bus PSU + ballasts) |

> [!IMPORTANT]
> **External DALI Bus Power Supply Required:** The Waveshare DALI-2 board is an isolated bus transceiver and does **not** supply the 16V DALI bus voltage. An external **DALI bus power supply (~16V DC, current-limited max. 250 mA)** (or a driver/PSU with built-in bus supply) must be present on `DA1`/`DA2`.

### IEC 62386-101 Evaluation & Notes

| Criterion | IEC 62386-101 Requirement | Implementation Status |
| :--- | :--- | :--- |
| **Bus Voltage Levels** | Idle: `9.5–22.5 V` (typ. `16 V`), Active Low: `< 4.5 V` | ✅ Compliant with external current-limited DALI PSU; `MB10F` provides polarity independence on `DA1`/`DA2`. |
| **Quiescent Bus Current** | `< 2 mA` per device | ✅ High-value input resistors before `EL1018` keep idle bus draw below `2 mA`. |
| **Galvanic Isolation** | Basic insulation (DALI is **FELV**, not SELV) | ✅ `EL1018` optocouplers isolate the DALI bus from the 3.3V ESP32 side. |
| **Bit Rate & Timing** | `1200 baud ±10%` (`416.7 µs` half-bit), Manchester | ✅ Forward frames run IRQ-disabled (`416 µs`); config commands are sent twice; backward frames arrive within `2.9–9.2 ms` (`~6.8 ms` measured) and decode via edge resynchronization. |
| **Multi-Master Arbitration** | Bus-idle settling check (`≥ 9.17 ms`) & TX collision detection | ✅ Implemented in `drivers/dali.py`: waits for `10 ms` continuous bus-idle (`RX == 1`) before sending and reads back `GPIO 33` during every `TX = 0` half-bit (`300/380 µs`), aborting and retrying with backoff on collision. |
| **Logic Voltage (3.3V / VSYS)** | ESP32 GPIOs are `3.3V` logic | ✅ **Safe for any 3.3V ESP32 board** (`AZ-Touch MOD`, `ESP32-C6-Pico`, `ESP32-S3-Pico`, etc.): according to the Waveshare schematic, `5V (VSYS)` is essentially only used for the red Power-LED (`5.1 kΩ` series resistor), so TX/RX logic stays at `3.3V` with zero risk to GPIOs. |

> [!WARNING]
> **FELV Safety:** DALI wiring is classified as **FELV** (may share conduits with 230V mains). Never connect `DA1`/`DA2` to ESP32 `GND` or protective earth (`PE`), and keep the AZ-Touch enclosure closed during operation.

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
│   ├── index.html           # Project overview & schematic page (GitHub Pages)
│   ├── dali_schematic.svg   # Hardware schematic (AZ-Touch MOD + DALI interface)
│   ├── robots.txt
│   └── sitemap.xml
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
> 🌐 **Projektseite & Schaltplan:** [juergen874.github.io/az-touch-dali](https://juergen874.github.io/az-touch-dali/)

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

## 🔌 Hardware-Verschaltung (Waveshare DALI-2 Board)

![AZ-Touch + Waveshare DALI-2 Schaltplan](docs/dali_schematic.svg)

Dieses Projekt nutzt das **Waveshare DALI-2 Expansion Module** (z. B. `Pico-DALI2` mit `EL1018`-Optokopplern und `MB10F`-Brückengleichrichter), angeschlossen an die freien ESP32-GPIOs des AZ-Touch MOD:

| ESP32 / AZ-Touch | Waveshare DALI-2 Board | Signal / Funktion |
| :--- | :--- | :--- |
| **`3.3V`** (`3V3`) | `3V3` / `VCC` | 3,3V-Logikversorgung für das Waveshare DALI-2 Board |
| *(optional `5V`)* | `VSYS` *(5V)* | Versorgt laut Schaltplan im Wesentlichen nur die rote Power-LED (über `5,1 kΩ`) |
| **`GND`** | `GND` | Gemeinsame Masse (SELV-Seite) |
| **`GPIO 32`** (`DALI_TX`) | `TX` (Eingang) | 1200-Baud-Manchester-TX (`HIGH` zieht den DALI-Bus auf LOW, `LOW` = Bus frei) |
| **`GPIO 33`** (`DALI_RX`) | `RX` (Ausgang) | 1200-Baud-Manchester-RX (`HIGH` bei ~16V Ruhepegel, `LOW` bei aktivem Bus-Puls) |
| — | `DA1`, `DA2` | Polungsfreier 2-Draht-DALI-Bus (an externes DALI-Netzteil + Vorschaltgeräte) |

> [!IMPORTANT]
> **Externe DALI-Busversorgung nötig:** Das Waveshare DALI-2 Board ist ein galvanisch getrennter Bus-Transceiver und erzeugt **keine** 16V-Busspannung. An `DA1`/`DA2` muss ein **externes DALI-Busnetzteil (~16V DC, strombegrenzt max. 250 mA)** (oder ein Betriebsgerät mit integrierter Busversorgung) angeschlossen sein.

### Bewertung nach IEC 62386-101 & Hinweise

| Kriterium | IEC 62386-101 Vorgabe | Umsetzungsstand |
| :--- | :--- | :--- |
| **Bus-Pegel** | Ruhe: `9,5–22,5 V` (typ. `16 V`), Aktiv Low: `< 4,5 V` | ✅ Normgerecht mit strombegrenztem DALI-Netzteil; `MB10F` macht `DA1`/`DA2` polungsfrei. |
| **Ruhestrombelastung** | `< 2 mA` je Gerät | ✅ Hochohmige Vor-/Teilerwiderstände vor dem `EL1018` halten den Ruhestrom unter `2 mA`. |
| **Galvanische Trennung** | Mind. Basisisolierung (DALI = **FELV**, keine SELV) | ✅ `EL1018`-Optokoppler trennen den DALI-Bus galvanisch von der 3,3V-ESP32-Seite. |
| **Bitrate & Timing** | `1200 Bd ±10 %` (`416,7 µs` Halbbit), Manchester | ✅ Forward-Frames laufen IRQ-gesperrt (`416 µs`); Konfig-Befehle werden 2× gesendet; Backward-Frames liegen im `2,9–9,2 ms`-Fenster (`~6,8 ms` gemessen) und werden flankenresynchronisiert dekodiert. |
| **Multi-Master-Kollision** | Bus-Idle-Prüfung (`≥ 9,17 ms`) & TX-Mithören | ✅ In `drivers/dali.py` umgesetzt: wartet vor dem Senden `10 ms` auf freien Bus (`RX == 1`) und liest `GPIO 33` bei jedem `TX = 0`-Halbbit (`300/380 µs`) zurück – bei Kollision sofortiger Abbruch, Backoff und Wiederholung. |
| **Logikpegel (`3,3V` / `VSYS`)** | ESP32-GPIOs arbeiten mit `3,3 V` | ✅ **Bedenkenlos für jedes 3,3V-ESP32-Board** (`AZ-Touch MOD`, `ESP32-C6-Pico`, `ESP32-S3-Pico`, etc.): Die `5 V (VSYS)` werden laut Waveshare-Schaltplan im Wesentlichen nur für die rote Power-LED (über einen `5,1 kΩ` Vorwiderstand) genutzt – keinerlei 5V-Gefahr für die GPIOs. |

> [!WARNING]
> **FELV-Sicherheitshinweis:** DALI-Leitungen gelten als **FELV** (dürfen zusammen mit 230 V verlegt werden). `DA1`/`DA2` niemals mit ESP32-`GND` oder Schutzleiter (`PE`) verbinden und das AZ-Touch-Gehäuse im Betrieb geschlossen halten.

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
│   ├── index.html           # Projekt-Übersicht & Schaltplan (GitHub Pages)
│   ├── dali_schematic.svg   # Hardware-Schaltplan (AZ-Touch MOD + DALI-Interface)
│   ├── robots.txt
│   └── sitemap.xml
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
