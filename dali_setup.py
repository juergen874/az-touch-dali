"""
Einstellungsmenue fuer AZ-Touch MOD DALI-Controller (DE / EN).
Wird bei Bedarf (SETUP) von dali_tiles.py geladen, um RAM zu sparen.
"""

import gc
import time

try:
    from dali import arc_to_pct
except ImportError:
    from drivers.dali import arc_to_pct

TIMEOUT_OPTS = (10, 30, 60, 0)  # Sekunden, 0 = Nie


def _draw_pin_box(app, entered):
    app.d.fill_rectangle(10, 34, 214, 30, app.C_OFF)
    app.d.draw_rectangle(10, 34, 214, 30, app.C_WHITE)
    txt = "*" * len(entered) if entered else app.t("pin_hint")
    col = app.C_WHITE if entered else app.C_GRAY
    app.text_c(10, 45, 214, txt, col, app.C_OFF)


def pin_dialog(app, title_key="pin_enter", allow_empty=False):
    app.header(app.t(title_key))
    entered = ""
    keys = ["1", "2", "3", "4", "5", "6", "7", "8", "9", "C", "0", "OK"]
    rects = {"back": (232, 34, 78, 30)}
    app.btn(232, 34, 78, 30, app.t("back"), app.C_DARK, app.C_WHITE, app.C_GRAY)
    for idx, lbl in enumerate(keys):
        c, r = idx % 3, idx // 3
        kx, ky = 10 + c * 102, 72 + r * 40
        rects[lbl] = (kx, ky, 96, 35)
        col = app.C_GREEN if lbl == "OK" else (app.C_RED if lbl == "C" else app.C_BLUE)
        app.btn(kx, ky, 96, 35, lbl, col)

    _draw_pin_box(app, entered)
    while True:
        k = app.hit_map(app.poll_touch(), rects)
        if not k:
            continue
        app.beep()
        app.wait_release()
        if k == "back":
            return None
        if k == "C":
            entered = ""
            _draw_pin_box(app, entered)
        elif k == "OK":
            if entered or allow_empty:
                return entered
        elif len(entered) < 8:
            entered += k
            _draw_pin_box(app, entered)


def _scan_with_progress(app, title_key):
    app.header(app.t(title_key))
    app.text_c(10, 85, 300, app.t("scan_msg"), app.C_WHITE, app.C_BG)
    app.d.draw_rectangle(30, 115, 260, 20, app.C_WHITE)

    def prog(addr):
        w = (256 * addr) // 64
        if w > 0:
            app.d.fill_rectangle(32, 117, w, 16, app.C_ON)

    res = app.dali.scan(progress_cb=prog)
    app.known_addrs = [x["addr"] for x in res]
    return res


def page_scan(app):
    devices = _scan_with_progress(app, "scan_t")
    page = 0
    per_page = 5
    while True:
        app.header(app.t("scan_hdr") % len(devices))
        rects = {
            "prev":   (10,  198, 60, 34),
            "next":   (76,  198, 60, 34),
            "rescan": (142, 198, 86, 34),
            "back":   (234, 198, 76, 34),
        }
        if not devices:
            app.text_c(10, 100, 300, app.t("no_dev"), app.C_GRAY, app.C_BG)
        else:
            for idx, dev in enumerate(devices[page * per_page:(page + 1) * per_page]):
                y = 34 + idx * 31
                rects["d_%d" % idx] = (10, y, 300, 27)
                lvl = dev["level"]
                lvl_s = app.t("off") if (lvl is None or lvl == 0) else ("%d%%" % arc_to_pct(lvl))
                iss = app.dali.decode_status(dev["status"], lang=app.lang())
                st_s = "OK" if not iss else iss[0][:12]
                col = app.C_DARK if not iss else app.C_RED
                app.btn(10, y, 300, 27, "A%02d  %-5s  %s" % (dev["addr"], lvl_s, st_s), col, app.C_WHITE, app.C_GRAY)
            app.d.draw_text8x8(10, 188, app.t("tap_blink"), app.C_GRAY, background=app.C_BG)

        app.btn(10,  198, 60, 34, "<", app.C_DARK, app.C_WHITE, app.C_GRAY)
        app.btn(76,  198, 60, 34, ">", app.C_DARK, app.C_WHITE, app.C_GRAY)
        app.btn(142, 198, 86, 34, app.t("scan_btn"), app.C_BLUE)
        app.btn(234, 198, 76, 34, app.t("back"), app.C_DARK, app.C_WHITE, app.C_GRAY)

        k = None
        while not k:
            k = app.hit_map(app.poll_touch(), rects)
        app.beep()
        app.wait_release()
        if k == "back":
            return
        if k == "rescan":
            devices = _scan_with_progress(app, "scan_t")
            page = 0
        elif k == "prev" and page > 0:
            page -= 1
        elif k == "next" and (page + 1) * per_page < len(devices):
            page += 1
        elif k.startswith("d_"):
            dev = devices[page * per_page + int(k[2:])]
            app.dali.blink("a%d" % dev["addr"], times=2, delay_ms=160)


def page_address(app):
    logs = [app.t("addr_pick")]
    while True:
        app.header(app.t("addr_t"))
        for idx, line in enumerate(logs[-8:]):
            app.d.draw_text8x8(10, 36 + idx * 14, line[:37], app.C_WHITE, background=app.C_BG)
        rects = {
            "new":  (10,  156, 145, 36),
            "all":  (165, 156, 145, 36),
            "back": (10,  198, 300, 34),
        }
        app.btn(10,  156, 145, 36, app.t("addr_new"), app.C_BLUE)
        app.btn(165, 156, 145, 36, app.t("addr_all"), app.C_RED)
        app.btn(10,  198, 300, 34, app.t("back"), app.C_DARK, app.C_WHITE, app.C_GRAY)

        k = None
        while not k:
            k = app.hit_map(app.poll_touch(), rects)
        app.beep()
        app.wait_release()
        if k == "back":
            return
        reset_all = (k == "all")
        if reset_all and not app.confirm(app.t("addr_cfm")):
            continue
        app.header(app.t("addr_run"))
        logs = [app.t("addr_start")]
        app.d.draw_text8x8(10, 40, logs[0], app.C_ON, background=app.C_BG)

        def on_log(msg):
            logs.append(msg)
            y = 40 + (len(logs) - 1) * 14
            if y < 185:
                app.d.draw_text8x8(10, y, msg[:37], app.C_WHITE, background=app.C_BG)

        res = app.dali.address_bus(reset_all=reset_all, log_cb=on_log)
        app.known_addrs = res["total"]
        logs.append(app.t("addr_act") + (",".join("A%d" % a for a in res["total"]) or app.t("none")))


def _edit_groups(app, addr):
    app.header(app.t("grp_blink_t") % addr)
    app.text_c(10, 100, 300, app.t("blinking"), app.C_ON, app.C_BG)
    app.dali.blink("a%d" % addr, times=2, delay_ms=180)
    mask = app.dali.query_groups(addr)
    if mask is None:
        mask = 0

    app.header(app.t("grp_for") % addr)
    rects = {"blink": (10, 198, 145, 34), "back": (165, 198, 145, 34)}
    for g in range(16):
        c, r = g % 4, g // 4
        bx, by = 10 + c * 76, 34 + r * 38
        rects["g_%d" % g] = (bx, by, 72, 32)
        on = bool((mask >> g) & 1)
        app.btn(bx, by, 72, 32, ("[x]G%d" if on else "[ ]G%d") % g,
                app.C_ON if on else app.C_OFF, app.C_BLACK if on else app.C_WHITE, app.C_GRAY)
    app.btn(10,  198, 145, 34, app.t("blink"), app.C_BLUE)
    app.btn(165, 198, 145, 34, app.t("back"), app.C_DARK, app.C_WHITE, app.C_GRAY)

    while True:
        k = app.hit_map(app.poll_touch(), rects)
        if not k:
            continue
        app.beep()
        app.wait_release()
        if k == "back":
            return
        if k == "blink":
            app.dali.blink("a%d" % addr, times=2, delay_ms=160)
        elif k.startswith("g_"):
            g = int(k[2:])
            member = not bool((mask >> g) & 1)
            app.dali.set_group(addr, g, member)
            if member:
                mask |= (1 << g)
            else:
                mask &= ~(1 << g)
            c, r = g % 4, g // 4
            bx, by = 10 + c * 76, 34 + r * 38
            app.btn(bx, by, 72, 32, ("[x]G%d" if member else "[ ]G%d") % g,
                    app.C_ON if member else app.C_OFF, app.C_BLACK if member else app.C_WHITE, app.C_GRAY)


def page_groups(app):
    if not app.known_addrs:
        _scan_with_progress(app, "grp_scan")
    while True:
        app.header(app.t("grp_pick"))
        rects = {"rescan": (10, 198, 145, 34), "back": (165, 198, 145, 34)}
        if not app.known_addrs:
            app.text_c(10, 95, 300, app.t("no_lights"), app.C_GRAY, app.C_BG)
        else:
            for idx, addr in enumerate(app.known_addrs[:12]):
                c, r = idx % 3, idx // 3
                bx, by = 10 + c * 102, 36 + r * 38
                rects["a_%d" % addr] = (bx, by, 96, 32)
                app.btn(bx, by, 96, 32, (app.t("light_n") % addr)[:11], app.C_BLUE)
        app.btn(10,  198, 145, 34, app.t("bus_scan"), app.C_DARK, app.C_WHITE, app.C_GRAY)
        app.btn(165, 198, 145, 34, app.t("back"), app.C_DARK, app.C_WHITE, app.C_GRAY)

        k = None
        while not k:
            k = app.hit_map(app.poll_touch(), rects)
        app.beep()
        app.wait_release()
        if k == "back":
            return
        if k == "rescan":
            _scan_with_progress(app, "grp_scan")
        elif k.startswith("a_"):
            _edit_groups(app, int(k[2:]))


def page_scenes(app):
    msg = app.t("scn_hint")
    while True:
        app.header(app.t("scn_t"))
        app.d.draw_text8x8(10, 32, msg[:38], app.C_ON, background=app.C_BG)
        rects = {"back": (10, 198, 300, 34)}
        for idx in range(1, 5):
            y = 48 + (idx - 1) * 36
            has = str(idx) in app.scenes
            rects["save_%d" % idx] = (10, y, 200, 30)
            rects["load_%d" % idx] = (218, y, 92, 30)
            app.btn(10, y, 200, 30, app.t("scn_save") % idx, app.C_BLUE)
            app.btn(218, y, 92, 30, app.t("load") if has else app.t("empty"),
                    app.C_GREEN if has else app.C_DARK, app.C_WHITE, app.C_GRAY)
        app.btn(10, 198, 300, 34, app.t("back"), app.C_DARK, app.C_WHITE, app.C_GRAY)

        k = None
        while not k:
            k = app.hit_map(app.poll_touch(), rects)
        app.beep()
        app.wait_release()
        if k == "back":
            return
        if k.startswith("save_"):
            idx = int(k[5:])
            app.save_scene(idx)
            msg = app.t("scn_saved") % idx
        elif k.startswith("load_"):
            idx = int(k[5:])
            msg = (app.t("scn_loaded") % idx) if app.recall_scene(idx) else (app.t("scn_empty") % idx)


def page_diagnose(app):
    while True:
        expected = sorted(set(app.known_addrs + [int(t["target"][1:]) for t in app.tiles if t["target"].startswith("a")]))
        app.header(app.t("diag_t"))
        app.text_c(10, 85, 300, app.t("diag_msg"), app.C_WHITE, app.C_BG)
        app.d.draw_rectangle(30, 115, 260, 20, app.C_WHITE)

        def prog(addr):
            w = (256 * addr) // 64
            if w > 0:
                app.d.fill_rectangle(32, 117, w, 16, app.C_ON)

        rows = app.dali.diagnose(known_addrs=expected, progress_cb=prog, lang=app.lang())
        page = 0
        per_page = 5
        retest = False
        while not retest:
            err_cnt = sum(1 for r in rows if not r["ok"])
            app.header((app.t("diag_err") % err_cnt) if err_cnt else app.t("diag_ok"))
            rects = {
                "prev":   (10,  198, 60, 34),
                "next":   (76,  198, 60, 34),
                "retest": (142, 198, 86, 34),
                "back":   (234, 198, 76, 34),
            }
            if not rows:
                app.text_c(10, 100, 300, app.t("no_dev"), app.C_GRAY, app.C_BG)
            else:
                for idx, r in enumerate(rows[page * per_page:(page + 1) * per_page]):
                    y = 36 + idx * 30
                    txt = "A%02d: %s" % (r["addr"], "OK" if r["ok"] else ", ".join(r["issues"]))
                    app.btn(10, y, 300, 26, txt[:36], app.C_GREEN if r["ok"] else app.C_RED, app.C_WHITE, app.C_GRAY)
            app.btn(10,  198, 60, 34, "<", app.C_DARK, app.C_WHITE, app.C_GRAY)
            app.btn(76,  198, 60, 34, ">", app.C_DARK, app.C_WHITE, app.C_GRAY)
            app.btn(142, 198, 86, 34, app.t("check"), app.C_BLUE)
            app.btn(234, 198, 76, 34, app.t("back"), app.C_DARK, app.C_WHITE, app.C_GRAY)

            k = None
            while not k:
                k = app.hit_map(app.poll_touch(), rects)
            app.beep()
            app.wait_release()
            if k == "back":
                return
            if k == "retest":
                retest = True
            elif k == "prev" and page > 0:
                page -= 1
            elif k == "next" and (page + 1) * per_page < len(rows):
                page += 1


def page_display(app):
    while True:
        app.header(app.t("disp_t"))
        b = app.cfg.get("brightness", 80)
        to_s = app.cfg.get("timeout_s", 30)
        snd = app.cfg.get("sound", True)
        pin = app.cfg.get("pin", "")

        app.d.draw_text8x8(10, 44, app.t("bright"), app.C_WHITE, background=app.C_BG)
        app.btn(140, 34, 48, 27, "-", app.C_BLUE)
        app.text_c(192, 44, 60, "%d%%" % b, app.C_ON, app.C_BG)
        app.btn(256, 34, 54, 27, "+", app.C_BLUE)

        to_lbl = app.t("never") if to_s == 0 else ("%ds" % to_s)
        app.btn(10, 66,  300, 27, app.t("sleep") + to_lbl, app.C_BLUE)
        app.btn(10, 98,  300, 27, app.t("sound") + app.t("on" if snd else "off"), app.C_BLUE)
        app.btn(10, 130, 300, 27, "PIN: " + app.t("on" if pin else "off"), app.C_BLUE)
        app.btn(10, 162, 300, 27, app.t("lang"), app.C_BLUE)
        app.btn(10, 198, 300, 34, app.t("save_back"), app.C_GREEN)

        rects = {
            "b_m":  (140, 34,  48,  27),
            "b_p":  (256, 34,  54,  27),
            "to":   (10,  66,  300, 27),
            "snd":  (10,  98,  300, 27),
            "pin":  (10,  130, 300, 27),
            "lang": (10,  162, 300, 27),
            "back": (10,  198, 300, 34),
        }
        k = None
        while not k:
            k = app.hit_map(app.poll_touch(), rects)
        app.beep()
        app.wait_release()
        if k == "b_m":
            app.cfg["brightness"] = max(20, b - 20)
            app.set_backlight(True)
        elif k == "b_p":
            app.cfg["brightness"] = min(100, b + 20)
            app.set_backlight(True)
        elif k == "to":
            idx = TIMEOUT_OPTS.index(to_s) if to_s in TIMEOUT_OPTS else 1
            app.cfg["timeout_s"] = TIMEOUT_OPTS[(idx + 1) % len(TIMEOUT_OPTS)]
        elif k == "snd":
            app.cfg["sound"] = not snd
        elif k == "pin":
            npin = pin_dialog(app, "pin_new", allow_empty=True)
            if npin is not None:
                app.cfg["pin"] = npin
        elif k == "lang":
            app.cfg["lang"] = "en" if app.lang() == "de" else "de"
            app.refresh_default_names()
        elif k == "back":
            app.save_settings()
            return


def open_menu(app):
    pin = app.cfg.get("pin", "")
    if pin:
        res = pin_dialog(app, "pin_setup")
        if res is None:
            return
        if res != pin:
            app.header(app.t("pin_bad_t"))
            app.beep(1000, 180)
            app.text_c(10, 110, 300, app.t("pin_bad"), app.C_RED, app.C_BG)
            time.sleep_ms(1000)
            return

    items = [
        ("scan",    "m_scan"),
        ("addr",    "m_addr"),
        ("groups",  "m_groups"),
        ("scenes",  "m_scenes"),
        ("diag",    "m_diag"),
        ("display", "m_disp"),
    ]
    while True:
        gc.collect()
        app.header(app.t("settings"))
        rects = {"back": (10, 198, 300, 34)}
        for idx, (k, key) in enumerate(items):
            c, r = idx % 2, idx // 2
            bx, by = 10 + c * 155, 36 + r * 52
            rects[k] = (bx, by, 145, 44)
            app.btn(bx, by, 145, 44, app.t(key), app.C_BLUE)
        app.btn(10, 198, 300, 34, app.t("back"), app.C_DARK, app.C_WHITE, app.C_GRAY)

        k = None
        while not k:
            k = app.hit_map(app.poll_touch(), rects)
        app.beep()
        app.wait_release()
        if k == "back":
            return
        if k == "scan":
            page_scan(app)
        elif k == "addr":
            page_address(app)
        elif k == "groups":
            page_groups(app)
        elif k == "scenes":
            page_scenes(app)
        elif k == "diag":
            page_diagnose(app)
        elif k == "display":
            page_display(app)
