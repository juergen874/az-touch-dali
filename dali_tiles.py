"""
AZ-Touch MOD - DALI Kachel-Bedienung (ohne Netzwerk)

Hauptbildschirm:
  Kachel kurz tippen  -> Ein/Aus umschalten
  Kachel lang halten  -> Dimmseite (-, +, Balken, Aus, Ein, Zurueck)
  S1..S4 kurz tippen  -> Szene abrufen
  S1..S4 lang halten  -> Aktuelle Helligkeiten als Szene speichern
  SETUP               -> Einstellungsmenue (dali_setup.py, optional mit PIN)
"""

import gc
import json
import time
from machine import Pin, SPI, PWM
import ili9341
from ili9341 import color565
from dali_lang import tr

try:
    from dali import Dali, arc_to_pct, pct_to_arc
except ImportError:
    from drivers.dali import Dali, arc_to_pct, pct_to_arc

BLACK = color565(0, 0, 0)
BG    = color565(10, 15, 30)
ON_C  = color565(230, 170, 20)
OFF_C = color565(45, 50, 65)
WHITE = color565(255, 255, 255)
GRAY  = color565(120, 120, 120)
BLUE  = color565(0, 110, 200)
GREEN = color565(35, 160, 70)
RED   = color565(200, 40, 40)
DARK  = color565(25, 32, 50)

LONG_PRESS_MS = 600

DEFAULT_TILES = [
    {"target": "a0"},
    {"target": "g0"},
    {"target": "g1"},
    {"target": "g2"},
    {"target": "g3"},
    {"target": "bc"},
]

DEFAULT_SETTINGS = {
    "brightness": 80,
    "timeout_s": 30,
    "sound": True,
    "pin": "",
    "lang": "de",
}


class TileApp:
    C_BLACK = BLACK
    C_BG    = BG
    C_ON    = ON_C
    C_OFF   = OFF_C
    C_WHITE = WHITE
    C_GRAY  = GRAY
    C_BLUE  = BLUE
    C_GREEN = GREEN
    C_RED   = RED
    C_DARK  = DARK

    def __init__(self):
        self.cfg = self._load_json("/settings.json", DEFAULT_SETTINGS)
        self.led = PWM(Pin(15), freq=1000)
        self.set_backlight(True)
        self.tft_cs = Pin(5, Pin.OUT, value=1)
        self.touch_cs = Pin(14, Pin.OUT, value=1)
        self.irq = Pin(27, Pin.IN, Pin.PULL_UP)
        self.spi = SPI(2, baudrate=20000000, sck=Pin(18), mosi=Pin(23), miso=Pin(19))
        self.d = ili9341.Display(self.spi, cs=self.tft_cs, dc=Pin(4), rst=Pin(22),
                                 width=320, height=240, rotation=90)
        self.txb = bytearray(3)
        self.rxb = bytearray(3)
        self.dali = Dali()

        self.custom_tiles = False
        self.tiles = self._load_tiles()
        self.refresh_default_names()
        for t in self.tiles:
            t["on"] = False
            t["pct"] = 100
        self.scenes = self._load_json("/scenes.json", {})
        self.known_addrs = []
        self.sync_bus_state()

        self.last_touch = time.ticks_ms()
        self.screen_on = True

    def lang(self):
        return self.cfg.get("lang", "de")

    def t(self, key):
        return tr(self.lang(), key)

    def _load_json(self, path, default):
        try:
            with open(path) as f:
                data = json.load(f)
            if isinstance(default, dict) and isinstance(data, dict):
                merged = dict(default)
                merged.update(data)
                return merged
            return data
        except Exception:
            return dict(default) if isinstance(default, dict) else []

    def _save_json(self, path, data):
        try:
            with open(path, "w") as f:
                json.dump(data, f)
            return True
        except Exception:
            return False

    def save_settings(self):
        return self._save_json("/settings.json", self.cfg)

    def _load_tiles(self):
        try:
            with open("/config.json") as f:
                tiles = json.load(f)["tiles"]
            self.custom_tiles = True
            return tiles[:6]
        except Exception:
            self.custom_tiles = False
            return [dict(t) for t in DEFAULT_TILES]

    def refresh_default_names(self):
        if self.custom_tiles:
            return
        for tile in self.tiles:
            tgt = tile["target"]
            if tgt == "bc":
                tile["name"] = self.t("all")
            elif tgt.startswith("g"):
                tile["name"] = self.t("group_n") % int(tgt[1:])
            elif tgt.startswith("a"):
                tile["name"] = self.t("light_n") % int(tgt[1:])

    def sync_bus_state(self):
        addrs = []
        for t in self.tiles:
            tgt = t["target"]
            if tgt.startswith("a"):
                addrs.append(int(tgt[1:]))
            lvl = self.dali.query_target_level(tgt)
            if lvl is not None:
                t["on"] = lvl > 0
                if lvl > 0:
                    t["pct"] = arc_to_pct(lvl)
        self.known_addrs = addrs

    # ---------- Hardware-Helfer ----------
    def set_backlight(self, on):
        if not on:
            self.led.duty(1023)
        else:
            b = max(10, min(100, int(self.cfg.get("brightness", 80))))
            self.led.duty(int(((100 - b) / 100.0) * 1023))

    def beep(self, freq=3000, ms=35):
        if not self.cfg.get("sound", True):
            return
        p = PWM(Pin(21), freq=freq, duty=512)
        time.sleep_ms(ms)
        p.deinit()
        Pin(21, Pin.OUT, value=0)

    def _xpt(self, cmd):
        self.txb[0] = cmd
        self.tft_cs.value(1)
        self.spi.init(baudrate=1000000)
        self.touch_cs.value(0)
        self.spi.write_readinto(self.txb, self.rxb)
        self.touch_cs.value(1)
        self.spi.init(baudrate=20000000)
        return ((self.rxb[1] << 8) | self.rxb[2]) >> 3

    def touch(self):
        if self.irq.value():
            return None
        time.sleep_ms(8)
        if self.irq.value():
            return None
        xs, ys = [], []
        for _ in range(3):
            rx, ry = self._xpt(0xD0), self._xpt(0x90)
            if 100 < rx < 4000 and 100 < ry < 4000:
                xs.append(rx)
                ys.append(ry)
            time.sleep_us(50)
        if not xs or not ys:
            rx, ry = self._xpt(0xD0), self._xpt(0x90)
            if rx < 100 or ry < 100:
                return None
            ax, ay = rx, ry
        else:
            ax, ay = sum(xs) // len(xs), sum(ys) // len(ys)
        sx = max(0, min(319, int(max(0.0, min(1.0, (3850 - ay) / 3570)) * 320)))
        sy = max(0, min(239, int(max(0.0, min(1.0, (3850 - ax) / 3570)) * 240)))
        return sx, sy

    def wait_release(self):
        t0 = time.ticks_ms()
        while self.irq.value() == 0:
            time.sleep_ms(10)
        time.sleep_ms(30)
        return time.ticks_diff(time.ticks_ms(), t0)

    def poll_touch(self, check_timeout=True):
        while True:
            p = self.touch()
            now = time.ticks_ms()
            if not p:
                to_s = self.cfg.get("timeout_s", 30)
                if (check_timeout and to_s > 0 and self.screen_on and
                        time.ticks_diff(now, self.last_touch) > to_s * 1000):
                    self.screen_on = False
                    self.set_backlight(False)
                time.sleep_ms(20)
                continue
            self.last_touch = now
            if not self.screen_on:
                self.screen_on = True
                self.set_backlight(True)
                self.wait_release()
                continue
            return p

    # ---------- Zeichenhelfer ----------
    def text_c(self, x, y, w, txt, fg, bg):
        s = txt[:max(1, w // 8)]
        self.d.draw_text8x8(x + (w - len(s) * 8) // 2, y, s, fg, background=bg)

    def btn(self, x, y, w, h, lbl, bg=BLUE, fg=WHITE, border=WHITE):
        self.d.fill_rectangle(x, y, w, h, bg)
        self.d.draw_rectangle(x, y, w, h, border)
        self.text_c(x, y + (h - 8) // 2, w, lbl, fg, bg)

    def header(self, title):
        self.d.clear(BG)
        self.d.fill_rectangle(0, 0, 320, 26, DARK)
        self.text_c(0, 9, 320, title, WHITE, DARK)
        self.d.draw_hline(0, 26, 320, GRAY)

    def hit_map(self, p, rects):
        x, y = p
        for key, (rx, ry, rw, rh) in rects.items():
            if rx <= x < rx + rw and ry <= y < ry + rh:
                return key
        return None

    def confirm(self, msg):
        self.header(self.t("confirm"))
        self.text_c(10, 75, 300, msg, WHITE, BG)
        rects = {"yes": (30, 140, 115, 50), "no": (175, 140, 115, 50)}
        self.btn(30, 140, 115, 50, self.t("yes"), RED)
        self.btn(175, 140, 115, 50, self.t("no"), BLUE)
        while True:
            k = self.hit_map(self.poll_touch(), rects)
            if k:
                self.beep()
                self.wait_release()
                return k == "yes"

    # ---------- DALI-Aktionen & Szenen ----------
    def apply(self, t):
        if t["on"]:
            self.dali.arc(t["target"], pct_to_arc(t["pct"]))
        else:
            self.dali.off(t["target"])
        if t["target"] == "bc":
            for o in self.tiles:
                o["on"], o["pct"] = t["on"], t["pct"]

    def save_scene(self, idx):
        key = str(idx)
        self.scenes[key] = [{"on": t["on"], "pct": t["pct"]} for t in self.tiles]
        self._save_json("/scenes.json", self.scenes)
        for t in self.tiles:
            if t["target"] != "bc":
                lvl = pct_to_arc(t["pct"]) if t["on"] else 0
                self.dali.store_scene(t["target"], idx - 1, lvl)

    def recall_scene(self, idx):
        data = self.scenes.get(str(idx))
        if not data:
            return False
        for i, st in enumerate(data):
            if i < len(self.tiles):
                self.tiles[i]["on"] = bool(st.get("on", False))
                self.tiles[i]["pct"] = int(st.get("pct", 100))
                if self.tiles[i]["target"] != "bc":
                    self.apply(self.tiles[i])
        return True

    # ---------- Hauptbildschirm ----------
    TW, TH, GAP = 100, 90, 6
    FOOT_BTNS = {
        "s1":    (6,   200, 44, 34, "S1"),
        "s2":    (55,  200, 44, 34, "S2"),
        "s3":    (104, 200, 44, 34, "S3"),
        "s4":    (153, 200, 44, 34, "S4"),
        "setup": (210, 200, 104, 34, "SETUP"),
    }

    def tile_rect(self, i):
        c, r = i % 3, i // 3
        return (self.GAP + c * (self.TW + self.GAP),
                self.GAP + r * (self.TH + self.GAP), self.TW, self.TH)

    def draw_tile(self, i):
        t = self.tiles[i]
        x, y, w, h = self.tile_rect(i)
        bg = ON_C if t["on"] else OFF_C
        fg = BLACK if t["on"] else WHITE
        self.d.fill_rectangle(x, y, w, h, bg)
        self.d.draw_rectangle(x, y, w, h, GRAY)
        self.text_c(x, y + 24, w, t["name"][:11], fg, bg)
        state = ("%d%%" % t["pct"]) if t["on"] else self.t("off")
        self.text_c(x, y + 52, w, state, fg, bg)

    def draw_footer(self):
        for k, (x, y, w, h, lbl) in self.FOOT_BTNS.items():
            if k == "setup":
                self.btn(x, y, w, h, lbl, DARK, WHITE, GRAY)
            else:
                has = k[1:] in self.scenes
                self.btn(x, y, w, h, lbl, BLUE if has else DARK, WHITE, GRAY)

    def draw_grid(self):
        self.d.clear(BG)
        for i in range(len(self.tiles)):
            self.draw_tile(i)
        self.draw_footer()

    def hit_tile(self, x, y):
        for i in range(len(self.tiles)):
            tx, ty, w, h = self.tile_rect(i)
            if tx <= x < tx + w and ty <= y < ty + h:
                return i
        return None

    # ---------- Dimmseite ----------
    DIM_BTN = {
        "minus": (10, 80, 60, 60, "-"),
        "plus":  (250, 80, 60, 60, "+"),
        "off":   (10, 170, 95, 55, "off"),
        "on":    (112, 170, 95, 55, "on"),
        "back":  (215, 170, 95, 55, "back"),
    }
    BAR = (80, 95, 160, 30)

    def draw_bar(self, t):
        x, y, w, h = self.BAR
        fill = (w * t["pct"]) // 100 if t["on"] else 0
        self.d.fill_rectangle(x, y, w, h, OFF_C)
        if fill:
            self.d.fill_rectangle(x, y, fill, h, ON_C)
        self.d.draw_rectangle(x, y, w, h, WHITE)
        self.d.fill_rectangle(80, 135, 160, 12, BG)
        self.text_c(80, 135, 160, ("%d %%" % t["pct"]) if t["on"] else self.t("off"), WHITE, BG)

    def dim_page(self, i):
        t = self.tiles[i]
        self.header(self.t("dim_pfx") + t["name"])
        for k, (bx, by, bw, bh, lbl) in self.DIM_BTN.items():
            txt = lbl if k in ("minus", "plus") else self.t(lbl)
            self.btn(bx, by, bw, bh, txt, RED if k == "off" else BLUE)
        self.draw_bar(t)
        rects = {k: v[:4] for k, v in self.DIM_BTN.items()}
        while True:
            p = self.poll_touch()
            x, y = p
            key = self.hit_map(p, rects)
            bx, by, bw, bh = self.BAR
            if key is None and bx <= x < bx + bw and by - 10 <= y < by + bh + 10:
                t["pct"] = max(1, min(100, (x - bx) * 100 // bw))
                t["on"] = True
                self.apply(t)
                self.draw_bar(t)
                time.sleep_ms(80)
                continue
            if key is None:
                continue
            self.beep()
            if key in ("minus", "plus"):
                step = -5 if key == "minus" else 5
                while True:
                    t["on"] = True
                    t["pct"] = max(1, min(100, t["pct"] + step))
                    self.apply(t)
                    self.draw_bar(t)
                    time.sleep_ms(140)
                    if self.irq.value():
                        break
            elif key == "off":
                t["on"] = False
                self.apply(t)
                self.draw_bar(t)
            elif key == "on":
                t["on"] = True
                self.apply(t)
                self.draw_bar(t)
            elif key == "back":
                self.wait_release()
                return
            self.wait_release()

    # ---------- Hauptschleife ----------
    def run(self):
        self.draw_grid()
        self.beep(2500, 70)
        foot_rects = {k: v[:4] for k, v in self.FOOT_BTNS.items()}
        while True:
            p = self.poll_touch()
            fk = self.hit_map(p, foot_rects)
            if fk:
                t0 = time.ticks_ms()
                long_p = False
                while self.irq.value() == 0:
                    if time.ticks_diff(time.ticks_ms(), t0) > LONG_PRESS_MS:
                        long_p = True
                        break
                    time.sleep_ms(10)
                self.beep()
                self.wait_release()
                if fk == "setup":
                    import dali_setup
                    dali_setup.open_menu(self)
                    gc.collect()
                    self.draw_grid()
                else:
                    idx = int(fk[1:])
                    if long_p:
                        self.save_scene(idx)
                        self.draw_footer()
                    elif self.recall_scene(idx):
                        self.draw_grid()
                continue

            i = self.hit_tile(*p)
            if i is None:
                self.wait_release()
                continue

            t0 = time.ticks_ms()
            long_press = False
            while self.irq.value() == 0:
                if time.ticks_diff(time.ticks_ms(), t0) > LONG_PRESS_MS:
                    long_press = True
                    break
                time.sleep_ms(10)
            self.beep()
            if long_press:
                self.wait_release()
                self.dim_page(i)
                self.draw_grid()
            else:
                t = self.tiles[i]
                t["on"] = not t["on"]
                self.apply(t)
                if t["target"] == "bc":
                    self.draw_grid()
                else:
                    self.draw_tile(i)
                self.wait_release()


def start():
    TileApp().run()


if __name__ == "__main__":
    start()
