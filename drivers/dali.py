"""
DALI-2 Bit-Banging-Treiber fuer ESP32 (MicroPython) + Waveshare DALI-2 Board.

Hardware-Anschluss (Waveshare DALI-2 Expansion Module):
  TX = GPIO 32 (HIGH zieht den DALI-Bus auf LOW, LOW = Bus frei)
  RX = GPIO 33 (Idle = HIGH / 1 bei ~16V, LOW / 0 bei aktivem Bus-Puls)

Enthaelt IEC 62386-101 Bus-Idle-Pruefung (Settling Time) und
Hardware-Kollisionserkennung durch TX/RX-Ruecklesen waehrend High-Halbbits.
"""

import math
import time
import machine
from machine import Pin


def arc_to_pct(level):
    """DALI-Arc-Level (0..254) -> Prozent (0..100)."""
    if level <= 0:
        return 0
    if level >= 254:
        return 100
    pct = int(round(10 ** ((level - 1) * 3.0 / 253.0 - 1.0)))
    return max(1, min(100, pct))


def pct_to_arc(pct):
    """Prozent (0..100) -> DALI-Arc-Level (0..254, logarithmisch)."""
    if pct <= 0:
        return 0
    if pct >= 100:
        return 254
    return max(1, min(254, int(round(1 + 253 * (math.log10(pct) + 1) / 3))))


class Dali:
    """DALI-Master mit Hardware-Kollisionserkennung und Manchester-RX-Dekoder."""

    HALF = 416  # us (1200 Baud)
    COLLISION = -1

    def __init__(self, tx=32, rx=33):
        self.tx = Pin(tx, Pin.OUT, value=0)
        self.rx = Pin(rx, Pin.IN)
        self.tx_collisions = 0
        self.bus_fault = False

    def wait_bus_idle(self, idle_ms=10, timeout_ms=120):
        """
        Wartet vor dem Senden auf ungestoerten DALI-Ruhepegel (IEC 62386-101).
        Liefert True bei stabilem Idle (RX == 1 fuer idle_ms), sonst False.
        """
        rx = self.rx
        start = time.ticks_ms()
        idle_since = start
        while True:
            now = time.ticks_ms()
            if rx.value() == 0:
                idle_since = now
            elif time.ticks_diff(now, idle_since) >= idle_ms:
                return True
            if time.ticks_diff(now, start) >= timeout_ms:
                return False
            time.sleep_us(200)

    def _send_frame_checked(self, b1, b2):
        """
        Sendet 1 Startbit + 16 Datenbits mit Hardware-Kollisionserkennung.
        Bei tx=0 wird RX nach der Optokoppler-Anstiegszeit geprueft: bleibt RX
        auf 0, treibt ein zweiter Master den Bus -> Abbruch (False).
        """
        d = (1 << 16) | ((b1 & 0xFF) << 8) | (b2 & 0xFF)
        h = self.HALF
        tx = self.tx
        rx = self.rx
        for i in range(16, -1, -1):
            b = (d >> i) & 1
            for lv in ((1, 0) if b else (0, 1)):
                tx.value(lv)
                t0 = time.ticks_us()
                if lv == 1:
                    while time.ticks_diff(time.ticks_us(), t0) < h:
                        pass
                else:
                    s1 = s2 = 1
                    while True:
                        dt = time.ticks_diff(time.ticks_us(), t0)
                        if dt >= 300 and s1:
                            s1 = rx.value()
                        if dt >= 380 and s2:
                            s2 = rx.value()
                        if dt >= h:
                            break
                    if s1 == 0 and s2 == 0:
                        tx.value(0)
                        return False
        tx.value(0)
        t0 = time.ticks_us()
        while time.ticks_diff(time.ticks_us(), t0) < 500:
            pass
        if rx.value() == 0:
            return False
        return True

    def _decode_edges(self, edges):
        """Dekodiert Manchester-Flanken eines 8-Bit-Backward-Frames."""
        if not edges:
            return None
        if len(edges) < 3 or edges[0][1] != 0 or edges[1][1] != 1:
            return self.COLLISION
        d0 = edges[1][0] - edges[0][0]
        if not (150 <= d0 <= 650):
            return self.COLLISION
        prev_mid = edges[1][0]
        idx = 2
        val = 0
        for _ in range(8):
            if idx >= len(edges):
                return self.COLLISION
            dt = edges[idx][0] - prev_mid
            if 200 <= dt <= 580:
                idx += 1
                if idx >= len(edges):
                    return self.COLLISION
                dt = edges[idx][0] - prev_mid
            if not (600 <= dt <= 1080):
                return self.COLLISION
            val = (val << 1) | edges[idx][1]
            prev_mid = edges[idx][0]
            idx += 1
        return val

    def _tx_with_retry(self, b1, b2, listen=False, retries=3):
        """Sendet einen Frame mit Bus-Idle-Pruefung und Kollisions-Backoff."""
        rx = self.rx
        for attempt in range(retries + 1):
            if not self.wait_bus_idle(idle_ms=10, timeout_ms=120):
                self.tx_collisions += 1
                if attempt == retries:
                    self.bus_fault = True
                    return False, None
                time.sleep_ms(10 + (time.ticks_us() & 0x1F))
                continue

            edges = []
            st = machine.disable_irq()
            try:
                ok = self._send_frame_checked(b1, b2)
                if ok and listen:
                    t0 = time.ticks_us()
                    started = False
                    last = 1
                    while True:
                        dt = time.ticks_diff(time.ticks_us(), t0)
                        if not started:
                            if dt > 11000:
                                break
                            if dt > 1500 and rx.value() == 0:
                                started = True
                                last = 0
                                edges.append((dt, 0))
                        else:
                            if dt - edges[0][0] > 9000 or len(edges) > 30:
                                break
                            v = rx.value()
                            if v != last:
                                edges.append((dt, v))
                                last = v
            finally:
                machine.enable_irq(st)

            if ok:
                self.bus_fault = False
                time.sleep_ms(3)
                return True, (self._decode_edges(edges) if listen else None)

            self.tx_collisions += 1
            if attempt < retries:
                time.sleep_ms(10 + (time.ticks_us() & 0x1F))

        self.bus_fault = True
        return False, None

    def send(self, b1, b2, repeat=1, listen=False, retries=3):
        """
        Sendet einen 16-Bit-DALI-Forward-Frame mit Kollisionsvermeidung/-erkennung.
        Bei listen=True: liefert None (keine Antwort/Fehler), COLLISION (-1) oder 0..255.
        """
        if listen:
            _, res = self._tx_with_retry(b1, b2, listen=True, retries=retries)
            return res

        for _ in range(repeat):
            ok, _ = self._tx_with_retry(b1, b2, listen=False, retries=retries)
            if not ok:
                return None
        return None

    @staticmethod
    def addr_byte(target, command):
        """Adressbyte fuer 'bc', 'g0'..'g15' oder 'a0'..'a63'."""
        s = 1 if command else 0
        if target == "bc":
            return 0xFE | s
        n = int(target[1:])
        if target[0] == "g":
            return 0x80 | (n << 1) | s
        return (n << 1) | s

    # --- Lichtsteuerung ---
    def arc(self, target, level):
        self.send(self.addr_byte(target, False), max(0, min(254, int(level))))

    def off(self, target):
        self.send(self.addr_byte(target, True), 0x00)

    def recall_max(self, target):
        self.send(self.addr_byte(target, True), 0x05)

    def recall_min(self, target):
        self.send(self.addr_byte(target, True), 0x06)

    def blink(self, target, times=3, delay_ms=250):
        """Laesst eine Leuchte oder Gruppe zur Identifikation blinken."""
        for _ in range(times):
            self.arc(target, 254)
            time.sleep_ms(delay_ms)
            self.off(target)
            time.sleep_ms(delay_ms)

    # --- Abfragen ---
    def query(self, addr, cmd):
        """Abfrage an Kurzadresse (0..63); wiederholt einmal bei Lesefehler."""
        ab = (addr << 1) | 1
        res = self.send(ab, cmd, listen=True)
        if res == self.COLLISION:
            res = self.send(ab, cmd, listen=True)
        return res

    def query_present(self, addr):
        return self.send((addr << 1) | 1, 0x91, listen=True) is not None

    def query_level(self, addr):
        res = self.query(addr, 0xA0)
        return res if (res is not None and res >= 0) else None

    def query_status(self, addr):
        res = self.query(addr, 0x90)
        return res if (res is not None and res >= 0) else None

    def query_groups(self, addr):
        """Liefert 16-Bit-Gruppenmaske (Bit 0..15) oder None."""
        lo = self.query(addr, 0xC0)
        hi = self.query(addr, 0xC1)
        if lo is None or hi is None or lo < 0 or hi < 0:
            return None
        return lo | (hi << 8)

    def query_target_level(self, target):
        """Liest den aktuellen Arc-Level eines Ziels ('aN', 'gN' oder 'bc')."""
        if target.startswith("a"):
            return self.query_level(int(target[1:]))
        ab = self.addr_byte(target, True)
        res = self.send(ab, 0xA0, listen=True)
        if res is not None and res >= 0:
            return res
        return None

    # --- Scan & Diagnose ---
    @staticmethod
    def decode_status(status, lang="de"):
        """Wertet das DALI-Statusbyte in eine Liste lesbarer Hinweise aus."""
        en = (lang == "en")
        if status is None:
            return ["No reply" if en else "Keine Antwort"]
        flags = (
            (0x01, "Gear failure" if en else "Vorschaltgeraet"),
            (0x02, "Lamp failure" if en else "Lampenfehler"),
            (0x08, "Limit error" if en else "Limitfehler"),
            (0x20, "Reset state" if en else "Reset-Status"),
            (0x40, "No address" if en else "Adresse fehlt"),
        )
        return [lbl for mask, lbl in flags if status & mask]

    def scan(self, progress_cb=None):
        """Scannt Kurzadressen 0..63; liefert Liste mit addr, level, status."""
        found = []
        for addr in range(64):
            if progress_cb and (addr % 4 == 0):
                progress_cb(addr)
            if self.query_present(addr):
                st = self.query_status(addr)
                lvl = self.query_level(addr)
                found.append({"addr": addr, "level": lvl, "status": st})
        if progress_cb:
            progress_cb(64)
        return found

    def diagnose(self, known_addrs=None, progress_cb=None, lang="de"):
        """Prueft Bus-Geraete plus erwartete Adressen auf Fehler."""
        seen = {}
        for item in self.scan(progress_cb=progress_cb):
            st = item["status"]
            issues = self.decode_status(st, lang=lang)
            seen[item["addr"]] = {
                "addr": item["addr"],
                "present": True,
                "level": item["level"],
                "status": st,
                "issues": issues,
                "ok": len(issues) == 0 and st is not None,
            }
        if known_addrs:
            for addr in known_addrs:
                if addr not in seen:
                    seen[addr] = {
                        "addr": addr,
                        "present": False,
                        "level": None,
                        "status": None,
                        "issues": self.decode_status(None, lang=lang),
                        "ok": False,
                    }
        return [seen[k] for k in sorted(seen)]

    # --- Gruppen ---
    def set_group(self, addr, group, member):
        cmd = (0x60 + group) if member else (0x70 + group)
        self.send((addr << 1) | 1, cmd, repeat=2)

    # --- Szenen ---
    def set_dtr0(self, val):
        self.send(0xA3, val & 0xFF)

    def store_scene(self, target, scene_idx, level):
        self.set_dtr0(max(0, min(255, int(level))))
        self.send(self.addr_byte(target, True), 0x40 + (scene_idx & 0x0F), repeat=2)

    def goto_scene(self, target, scene_idx):
        self.send(self.addr_byte(target, True), 0x10 + (scene_idx & 0x0F))

    # --- Adressierung ---
    def _set_search(self, val):
        self.send(0xB1, (val >> 16) & 0xFF)
        self.send(0xB3, (val >> 8) & 0xFF)
        self.send(0xB5, val & 0xFF)

    def _compare(self):
        return self.send(0xA9, 0x00, listen=True) is not None

    def address_bus(self, reset_all=False, log_cb=None):
        """
        Vergibt DALI-Kurzadressen per Binaersuche.
        reset_all=False: nur Geraete ohne Kurzadresse.
        reset_all=True: loescht zuerst alle Kurzadressen und vergibt alle neu.
        """
        if reset_all:
            self.set_dtr0(0xFF)
            self.send(0xFF, 0x80, repeat=2)  # STORE DTR AS SHORT ADDRESS = 0xFF (loeschen)
            time.sleep_ms(120)
            used = []
        else:
            used = [a for a in range(64) if self.query_present(a)]

        free = [a for a in range(64) if a not in used]
        if log_cb:
            log_cb("Belegt: " + (",".join(str(a) for a in used) if used else "-"))

        self.send(0xA1, 0x00)  # TERMINATE
        self.send(0xA5, 0x00 if reset_all else 0xFF, repeat=2)  # INITIALISE
        self.send(0xA7, 0x00, repeat=2)  # RANDOMISE
        time.sleep_ms(120)

        assigned = []
        try:
            while free:
                self._set_search(0xFFFFFF)
                if not self._compare():
                    break
                lo, hi = 0, 0xFFFFFF
                while lo < hi:
                    mid = (lo + hi) // 2
                    self._set_search(mid)
                    if self._compare():
                        hi = mid
                    else:
                        lo = mid + 1
                self._set_search(lo)
                addr = free.pop(0)
                self.send(0xB7, (addr << 1) | 1)  # PROGRAM SHORT ADDRESS
                ok = self.send(0xB9, (addr << 1) | 1, listen=True) is not None  # VERIFY
                self.send(0xAB, 0x00)  # WITHDRAW
                assigned.append((lo, addr, ok))
                if log_cb:
                    log_cb("0x%06X -> A%d %s" % (lo, addr, "OK" if ok else "FEHLER"))
        finally:
            self.send(0xA1, 0x00)  # TERMINATE
            time.sleep_ms(80)

        total = [a for a in range(64) if self.query_present(a)]
        return {"used": used, "assigned": assigned, "total": total}
