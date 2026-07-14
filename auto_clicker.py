# CRITICAL: Pre-Boot DPI Bypass
import ctypes
import ctypes.wintypes

try:
    ctypes.windll.shcore.SetProcessDpiAwareness(2)
except Exception:
    try: ctypes.windll.user32.SetProcessDPIAware()
    except Exception: pass

import sys
import threading
import time
import winsound
import json
import os
import random
import tkinter as tk
from tkinter import ttk, filedialog
from pynput import mouse, keyboard

import updater   # in-app self-updater (checks GitHub Releases)

# ── Version (used by the in-app updater / GitHub releases) ────────────────────
__version__ = "1.0.1"

# ── Config path ──────────────────────────────────────────────────────────────
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CONFIG_FILE = os.path.join(BASE_DIR, "config.json")

MOUSEEVENTF_MOVE        = 0x0001
MOUSEEVENTF_ABSOLUTE    = 0x8000
MOUSEEVENTF_LEFTDOWN    = 0x0002
MOUSEEVENTF_LEFTUP      = 0x0004
MOUSEEVENTF_RIGHTDOWN   = 0x0008
MOUSEEVENTF_RIGHTUP     = 0x0010
MOUSEEVENTF_MIDDLEDOWN  = 0x0020
MOUSEEVENTF_MIDDLEUP    = 0x0040

def winclick(btn_name):
    """Send a mouse click via the Windows API — no pynput deadlock."""
    if btn_name == "Right":
        down, up = MOUSEEVENTF_RIGHTDOWN, MOUSEEVENTF_RIGHTUP
    elif btn_name == "Middle":
        down, up = MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP
    else:
        down, up = MOUSEEVENTF_LEFTDOWN, MOUSEEVENTF_LEFTUP
    ctypes.windll.user32.mouse_event(down, 0, 0, 0, 0)
    ctypes.windll.user32.mouse_event(up,   0, 0, 0, 0)
MOVE_THRESHOLD_PX    = 4

# ── Palette ──────────────────────────────────────────────────────────────────
# NOTE: These constant NAMES are inherited from the original build so that all
# the (verbatim) engine logic keeps working unchanged. The VALUES below are the
# new "cyan-on-slate" theme — e.g. GOLD now holds a teal accent, not gold.
BG       = "#0d1117"   # slate / charcoal base
CARD     = "#161b22"   # panel surface
CARD_HDR = "#1c2432"   # slightly lighter card header
BORDER   = "#2b3444"   # cool slate border
GOLD     = "#26c6da"   # primary accent (teal-cyan)
GOLD_LT  = "#4dd0e1"   # brighter cyan for highlights / active
GOLD_DIM = "#0e5a66"   # dim cyan for pulse off-state
RED      = "#f45b69"   # danger
RED_BG   = "#2a1216"   # dark red background
RED_HOV  = "#3a181e"   # red hover
TEXT     = "#e6edf3"   # light cool text
MUTED    = "#7d8896"   # muted slate-grey
ENTRY_BG = "#0a0e14"   # near-black for inputs
HOVER    = "#1e2733"   # general hover state


def get_real_cursor():
    pt = ctypes.wintypes.POINT()
    ctypes.windll.user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


# ── Widget helpers ───────────────────────────────────────────────────────────

def make_btn(parent, text, command, fg=GOLD, bg=HOVER, hov=None,
             width=None, font_size=9, bold=False, pady=4):
    if hov is None:
        hov = BORDER
    weight = "bold" if bold else "normal"
    kw = dict(text=text, command=command,
               bg=bg, fg=fg, activebackground=hov, activeforeground=fg,
               relief="flat", font=("Segoe UI", font_size, weight),
               cursor="hand2", bd=0, pady=pady,
               highlightthickness=1, highlightbackground=BORDER,
               highlightcolor=fg)
    if width:
        kw["width"] = width
    btn = tk.Button(parent, **kw)
    btn.bind("<Enter>", lambda e: btn.config(bg=hov, highlightbackground=fg))
    btn.bind("<Leave>", lambda e: btn.config(bg=bg,  highlightbackground=BORDER))
    return btn


def make_entry(parent, width=10, fg=GOLD, vcmd=None):
    kw = dict(width=width, justify="center",
               bg=ENTRY_BG, fg=fg, insertbackground=fg,
               relief="flat",
               highlightthickness=1, highlightbackground=BORDER,
               highlightcolor=fg, font=("Consolas", 10))
    if vcmd:
        kw["validate"]        = "key"
        kw["validatecommand"] = vcmd
    return tk.Entry(parent, **kw)


def lbl(parent, text, fg=MUTED, size=9, bold=False):
    return tk.Label(parent, text=text, fg=fg, bg=parent.cget("bg"),
                    font=("Segoe UI", size, "bold" if bold else "normal"))


class VisualCircle(tk.Toplevel):
    """Borderless overlay that follows the cursor during countdown."""
    def __init__(self):
        super().__init__()
        self.overrideredirect(True)
        self.attributes("-topmost", True)
        self.attributes("-transparentcolor", "black")
        self.config(bg="black")
        self.canvas = tk.Canvas(self, width=52, height=52,
                                bg="black", highlightthickness=0)
        self.canvas.pack()
        self._ring  = self.canvas.create_oval(2, 2, 50, 50, outline=GOLD, width=3)
        self._label = self.canvas.create_text(26, 26, text="3",
                                               fill=GOLD, font=("Impact", 18))

    def update(self, n):
        rx, ry = get_real_cursor()
        self.geometry(f"+{rx - 26}+{ry - 26}")
        self.canvas.itemconfig(self._label, text=str(n))
        self.lift()


class Card(tk.Frame):
    """Bordered card with a tinted header strip."""
    def __init__(self, parent, title, accent=GOLD, **kw):
        super().__init__(parent, bg=BORDER, **kw)          # 1-px border colour
        body = tk.Frame(self, bg=CARD)
        body.pack(fill="both", expand=True, padx=1, pady=1)

        # header strip
        hdr = tk.Frame(body, bg=CARD_HDR)
        hdr.pack(fill="x")
        tk.Frame(hdr, bg=accent, width=3).pack(side="left", fill="y")
        tk.Label(hdr, text=title, bg=CARD_HDR, fg=accent,
                 font=("Segoe UI", 8, "bold")).pack(side="left", padx=8, pady=5)

        tk.Frame(body, height=1, bg=BORDER).pack(fill="x")  # separator
        self._inner = tk.Frame(body, bg=CARD)
        self._inner.pack(fill="both", expand=True, padx=12, pady=8)

    @property
    def inner(self):
        return self._inner


class PulseLabel(tk.Label):
    def __init__(self, parent, on_color, off_color, interval=550, **kw):
        super().__init__(parent, **kw)
        self._on  = on_color
        self._off = off_color
        self._interval = interval
        self._state    = 0
        self._job      = None

    def start_pulse(self):
        if not self._job:
            self._tick()

    def stop_pulse(self, fg=None):
        if self._job:
            self.after_cancel(self._job)
            self._job = None
        if fg:
            self.config(fg=fg)

    def _tick(self):
        self.config(fg=self._on if self._state % 2 == 0 else self._off)
        self._state += 1
        self._job = self.after(self._interval, self._tick)


# ── Application ──────────────────────────────────────────────────────────────

class UltimateAutomationPro:
    def __init__(self, root):
        self.root = root
        self.root.title(f"Auto Clicker Pro  v{__version__}")
        self.root.configure(bg=BG)
        self.root.attributes('-topmost', True)
        self.root.resizable(False, False)

        ico = os.path.join(BASE_DIR, "icon.ico")
        if os.path.exists(ico):
            self.root.iconbitmap(ico)

        self.mouse_ctrl = mouse.Controller()
        self.kb_ctrl    = keyboard.Controller()

        # state
        self.clicker_running  = False
        self.macro_playing    = False
        self.is_recording     = False
        self.is_waiting       = False
        self.total_clicks     = 0
        self.macro_events     = []
        self.start_time       = 0
        self._last_move_pos   = (0, 0)
        self._record_origin   = (0, 0)
        self._cps_times       = []

        self.clicker_key      = None
        self.macro_key        = None
        self.setting_key_type = None

        self.loop_macro       = tk.BooleanVar(value=False)
        self.randomize_clicks = tk.BooleanVar(value=False)
        self.speed_multiplier = tk.DoubleVar(value=1.0)
        self.click_btn_var    = tk.StringVar(value="Left")

        # ── Thread-safe shadow values ──────────────────────────────────────
        # Background threads must NEVER call .get() on tkinter widgets/vars.
        # These plain Python values are always kept in sync via save_config /
        # load_config and are safe to read from any thread.
        self._delay     = 0.001
        self._limit     = 0        # 0 = unlimited
        self._click_btn = "Left"
        self._extra_key = "None"
        self._randomize = False
        self._speed     = 1.0
        self._loop      = False

        self.vcmd     = (root.register(self._validate_float), '%P')
        self.vcmd_int = (root.register(self._validate_int),   '%P')

        self._build_ui()
        self.load_config()

        # click anywhere that isn't an input → remove focus from inputs
        root.bind_all("<Button-1>",
                      lambda e: root.focus_set()
                      if not isinstance(e.widget, (tk.Entry, tk.Spinbox))
                      else None)

        threading.Thread(target=self.clicker_loop, daemon=True).start()
        keyboard.Listener(on_press=self.on_press, on_release=self.on_release).start()
        mouse.Listener(on_click=self.on_click, on_move=self.on_move,
                       on_scroll=self.on_scroll).start()

        self.delay_entry.bind("<KeyRelease>", lambda e: self.save_config())
        self.limit_entry.bind("<KeyRelease>", lambda e: self.save_config())

        # ── self-update (only active in the packaged .exe) ──────────────────
        updater.cleanup_old()                                # tidy last update
        updater.check_for_update(self.root, __version__)     # background check

    # ══════════════════════════════════════════════════════════════ BUILD UI ══

    def _row(self, parent, pady=3):
        f = tk.Frame(parent, bg=parent.cget("bg"))
        f.pack(fill="x", pady=pady)
        return f

    def _build_ui(self):
        root = self.root
        WRAP = 380   # fixed content width for a tidy, consistent window

        # ── ttk theming (Notebook + Combobox + Spinbox) ──────────────────────
        style = ttk.Style()
        style.theme_use("clam")

        # Notebook (tab strip)
        style.configure("AP.TNotebook", background=BG, borderwidth=0,
                        tabmargins=(0, 0, 0, 0))
        style.configure("AP.TNotebook.Tab",
                        background=CARD, foreground=MUTED,
                        padding=(22, 9), borderwidth=0,
                        font=("Segoe UI", 9, "bold"))
        style.map("AP.TNotebook.Tab",
                  background=[("selected", BG)],
                  foreground=[("selected", GOLD)])

        # Combobox
        style.configure("AP.TCombobox",
                        fieldbackground=ENTRY_BG, background=CARD,
                        foreground=GOLD_LT, selectbackground=ENTRY_BG,
                        selectforeground=GOLD_LT, arrowcolor=MUTED,
                        bordercolor=BORDER, lightcolor=BORDER, darkcolor=BORDER)
        style.map("AP.TCombobox",
                  fieldbackground=[("readonly", ENTRY_BG)],
                  foreground=[("readonly", GOLD_LT)])

        # ═══════════════════════════════════ PERSISTENT TOP BAR ═════════════
        top = tk.Frame(root, bg=BG)
        top.pack(fill="x", padx=16, pady=(14, 8))

        brand = tk.Frame(top, bg=BG)
        brand.pack(side="left")
        tk.Label(brand, text="AUTO", font=("Georgia", 20, "bold"),
                 bg=BG, fg=GOLD).pack(side="left")
        tk.Label(brand, text="CLICKER", font=("Georgia", 20),
                 bg=BG, fg=TEXT).pack(side="left")
        tk.Label(brand, text=f" v{__version__}", font=("Segoe UI", 8),
                 bg=BG, fg=MUTED).pack(side="left", anchor="s", pady=6)

        # STOP ALL — always reachable
        self.stop_btn = make_btn(
            top, "⏹  STOP ALL  [ESC]", self.stop_all,
            fg=RED, bg=RED_BG, hov=RED_HOV, bold=True, font_size=9, pady=7,
            width=16)
        self.stop_btn.pack(side="right")

        tk.Frame(root, height=1, bg=BORDER).pack(fill="x", padx=16, pady=(0, 4))

        # ═══════════════════════════════════════════ TABBED BODY ════════════
        nb = ttk.Notebook(root, style="AP.TNotebook")
        nb.pack(fill="both", expand=True, padx=12, pady=(4, 6))

        clicker_tab = tk.Frame(nb, bg=BG, width=WRAP)
        macro_tab   = tk.Frame(nb, bg=BG, width=WRAP)
        clicker_tab.pack_propagate(False)
        macro_tab.pack_propagate(False)
        nb.add(clicker_tab, text="  ⚡  CLICKER  ")
        nb.add(macro_tab,   text="  🎬  MACRO  ")

        self._build_clicker_tab(clicker_tab)
        self._build_macro_tab(macro_tab)

        # ── footer hint bar ──────────────────────────────────────────────────
        tk.Frame(root, height=1, bg=BORDER).pack(fill="x", padx=16, pady=(2, 0))
        tk.Label(root, text="ESC = stop all    ·    ] = toggle recording",
                 font=("Segoe UI", 7), bg=BG, fg=MUTED).pack(pady=(5, 10))

        root.update_idletasks()
        root.geometry(f"{root.winfo_reqwidth()}x{root.winfo_reqheight()}")

    def _build_clicker_tab(self, tab):
        pad = tk.Frame(tab, bg=BG)
        pad.pack(fill="both", expand=True, padx=6, pady=8)

        # ── stat tiles: Clicks + CPS ─────────────────────────────────────────
        tiles = tk.Frame(pad, bg=BG)
        tiles.pack(fill="x", pady=(0, 8))

        def stat_tile(parent, accent):
            wrap = tk.Frame(parent, bg=BORDER)
            inner = tk.Frame(wrap, bg=CARD)
            inner.pack(fill="both", expand=True, padx=1, pady=1)
            return wrap, inner

        # Clicks tile
        w1, i1 = stat_tile(tiles, GOLD)
        w1.pack(side="left", fill="x", expand=True, padx=(0, 4))
        tk.Label(i1, text="TOTAL CLICKS", bg=CARD, fg=MUTED,
                 font=("Segoe UI", 7, "bold")).pack(anchor="w", padx=10, pady=(8, 0))
        self.click_count_lbl = tk.Label(i1, text="Clicks: 0",
                                         font=("Consolas", 18, "bold"),
                                         bg=CARD, fg=GOLD_LT)
        self.click_count_lbl.pack(anchor="w", padx=10, pady=(0, 8))

        # CPS tile
        w2, i2 = stat_tile(tiles, GOLD)
        w2.pack(side="left", fill="x", expand=True, padx=(4, 0))
        tk.Label(i2, text="RATE", bg=CARD, fg=MUTED,
                 font=("Segoe UI", 7, "bold")).pack(anchor="w", padx=10, pady=(8, 0))
        self.cps_lbl = tk.Label(i2, text="   0 CPS",
                                font=("Consolas", 18, "bold"),
                                bg=CARD, fg=MUTED)
        self.cps_lbl.pack(anchor="w", padx=10, pady=(0, 8))

        # ── settings card ────────────────────────────────────────────────────
        cc = Card(pad, "CLICK SETTINGS", accent=GOLD)
        cc.pack(fill="x", pady=(0, 8))
        ci = cc.inner

        # interval + jitter
        r = self._row(ci)
        lbl(r, "Interval (s):").pack(side="left")
        self.delay_entry = make_entry(r, width=9, fg=GOLD_LT, vcmd=self.vcmd)
        self.delay_entry.insert(0, "0.001")
        self.delay_entry.pack(side="left", padx=8)
        tk.Checkbutton(r, text="±10ms jitter",
                       variable=self.randomize_clicks, command=self.save_config,
                       bg=CARD, fg=MUTED, selectcolor=ENTRY_BG,
                       activebackground=CARD, font=("Segoe UI", 8),
                       cursor="hand2").pack(side="left")

        # mouse button + click limit
        r = self._row(ci)
        lbl(r, "Button:").pack(side="left")
        ttk.Combobox(r, textvariable=self.click_btn_var,
                     values=["Left", "Right", "Middle"],
                     state="readonly", width=7,
                     style="AP.TCombobox").pack(side="left", padx=8)

        lbl(r, "Limit:").pack(side="left")
        self.limit_entry = make_entry(r, width=6, fg=GOLD_LT, vcmd=self.vcmd_int)
        self.limit_entry.insert(0, "0")
        self.limit_entry.pack(side="left", padx=6)
        lbl(r, "(0=∞)", size=8).pack(side="left")

        # secondary key
        r = self._row(ci)
        lbl(r, "Extra key:").pack(side="left")
        self.extra_key_var = tk.StringVar(value="None")
        ttk.Combobox(r, textvariable=self.extra_key_var,
                     values=["None","Space","Shift","Control","Enter","w","a","s","d"],
                     state="readonly", width=10,
                     style="AP.TCombobox").pack(side="left", padx=8)
        self.extra_key_var.trace_add("write", lambda *_: self.save_config())

        # START / STOP clicker button
        self.clicker_toggle_btn = make_btn(
            pad, "▶   START CLICKING", self.toggle_clicker,
            fg=GOLD, bg=HOVER, hov=BORDER, bold=True, font_size=11, pady=9)
        self.clicker_toggle_btn.pack(fill="x", pady=(0, 6))

        # hotkey button + reset + status dot
        r = self._row(pad, pady=2)
        self.click_hotkey_btn = make_btn(
            r, "SET HOTKEY  (optional)",
            lambda: self.prep_hotkey('clicker'),
            fg=MUTED, bg=CARD, hov=HOVER, font_size=8, pady=3)
        self.click_hotkey_btn.pack(side="left")
        make_btn(r, "Reset", self.reset_clicks, fg=MUTED, bg=CARD,
                 hov=HOVER, font_size=8, pady=3).pack(side="right")

        self.clicker_dot = PulseLabel(pad, on_color=GOLD_LT, off_color=GOLD_DIM,
                                       text="●  IDLE",
                                       font=("Segoe UI", 8),
                                       bg=BG, fg=MUTED)
        self.clicker_dot.pack(anchor="w", pady=(6, 0))

    def _build_macro_tab(self, tab):
        pad = tk.Frame(tab, bg=BG)
        pad.pack(fill="both", expand=True, padx=6, pady=8)

        # record button — prominent
        self.rec_btn = make_btn(
            pad, "⬤   START RECORDING", self.toggle_record,
            fg=GOLD, bg=HOVER, hov=BORDER, bold=True, font_size=11, pady=9)
        self.rec_btn.pack(fill="x", pady=(0, 6))

        # play / stop macro button
        self.play_btn = make_btn(
            pad, "▶   PLAY MACRO", self.toggle_macro_play,
            fg=GOLD, bg=HOVER, hov=BORDER, bold=True, font_size=11, pady=9)
        self.play_btn.pack(fill="x", pady=(0, 8))

        # ── playback options card ────────────────────────────────────────────
        oc = Card(pad, "PLAYBACK OPTIONS", accent=GOLD)
        oc.pack(fill="x", pady=(0, 8))
        oi = oc.inner

        r = self._row(oi)
        self.macro_hotkey_btn = make_btn(
            r, "SET HOTKEY  (optional)",
            lambda: self.prep_hotkey('macro'),
            fg=MUTED, bg=CARD, hov=HOVER, font_size=8, pady=3)
        self.macro_hotkey_btn.pack(side="left")

        lbl(r, "Speed:").pack(side="left", padx=(12, 4))
        self.speed_spin = tk.Spinbox(
            r, from_=0.1, to=10.0, increment=0.1, format="%.1f",
            textvariable=self.speed_multiplier, command=self.save_config,
            width=5, justify="center",
            bg=ENTRY_BG, fg=GOLD_LT, relief="flat",
            insertbackground=GOLD_LT, buttonbackground=HOVER,
            highlightthickness=1, highlightbackground=BORDER,
            font=("Consolas", 10),
            validate="key", validatecommand=self.vcmd)
        self.speed_spin.pack(side="left", padx=4)

        tk.Checkbutton(r, text="Loop",
                       variable=self.loop_macro, command=self.save_config,
                       bg=CARD, fg=MUTED, selectcolor=ENTRY_BG,
                       activebackground=CARD, font=("Segoe UI", 8),
                       cursor="hand2").pack(side="left", padx=8)

        # file ops
        r = self._row(oi, pady=4)
        for txt, cmd, fg in [("Save Macro", self.save_macro_file, GOLD),
                               ("Load Macro", self.load_macro_file, GOLD),
                               ("Clear",      self.clear_macro,     RED)]:
            make_btn(r, txt, cmd, fg=fg, bg=HOVER, hov=BORDER,
                     font_size=8, pady=3).pack(side="left", padx=(0, 6))

        # ── status card ──────────────────────────────────────────────────────
        sc = Card(pad, "STATUS", accent=GOLD)
        sc.pack(fill="x")
        si = sc.inner
        self.macro_status = PulseLabel(si, on_color=GOLD_LT, off_color=GOLD_DIM,
                                        text="No macro loaded",
                                        font=("Segoe UI", 9, "bold"),
                                        bg=CARD, fg=MUTED)
        self.macro_status.pack(anchor="w", pady=(0, 1))
        self.macro_detail = tk.Label(si, text="",
                                      font=("Segoe UI", 8), bg=CARD, fg=MUTED)
        self.macro_detail.pack(anchor="w")

    # ════════════════════════════════════════════════════════════════ CONFIG ══

    def save_config(self):
        try:
            interval_str = self.delay_entry.get()
            limit_str    = self.limit_entry.get()
            btn          = self.click_btn_var.get()
            speed        = self.speed_multiplier.get()
            extra        = self.extra_key_var.get()
            randomize    = self.randomize_clicks.get()
            loop         = self.loop_macro.get()

            # Keep thread-safe shadows in sync
            try:    self._delay = float(interval_str) if interval_str and interval_str != "." else 0.001
            except: self._delay = 0.001
            try:    self._limit = int(limit_str) if limit_str.isdigit() else 0
            except: self._limit = 0
            self._click_btn = btn
            self._speed     = float(speed)
            self._extra_key = extra
            self._randomize = bool(randomize)
            self._loop      = bool(loop)

            data = {
                "click_interval": interval_str,
                "click_limit":    limit_str,
                "click_button":   btn,
                "playback_speed": speed,
                "secondary_key":  extra,
                "randomize":      randomize,
                "loop":           loop,
                "clicker_key":    str(self.clicker_key) if self.clicker_key else None,
                "macro_key":      str(self.macro_key)   if self.macro_key   else None,
            }
            with open(CONFIG_FILE, "w") as f:
                json.dump(data, f, indent=2)
        except Exception:
            pass

    def load_config(self):
        if not os.path.exists(CONFIG_FILE):
            return
        try:
            with open(CONFIG_FILE, "r") as f:
                data = json.load(f)

            interval = str(data.get("click_interval", "0.001"))
            limit    = str(data.get("click_limit", "0"))
            btn      = data.get("click_button", "Left")
            speed    = data.get("playback_speed", 1.0)
            extra    = data.get("secondary_key", "None")
            randomize= data.get("randomize", False)
            loop     = data.get("loop", False)

            self.delay_entry.delete(0, tk.END);  self.delay_entry.insert(0, interval)
            self.limit_entry.delete(0, tk.END);  self.limit_entry.insert(0, limit)
            self.click_btn_var.set(btn)
            self.speed_multiplier.set(speed)
            self.extra_key_var.set(extra)
            self.randomize_clicks.set(randomize)
            self.loop_macro.set(loop)

            # Sync shadows immediately after loading
            try:    self._delay = float(interval) if interval and interval != "." else 0.001
            except: self._delay = 0.001
            try:    self._limit = int(limit) if str(limit).isdigit() else 0
            except: self._limit = 0
            self._click_btn = btn
            self._speed     = float(speed)
            self._extra_key = extra
            self._randomize = bool(randomize)
            self._loop      = bool(loop)

            def parse_key(k):
                if not k or k == "None": return None
                if "Key." in k:
                    return getattr(keyboard.Key, k.split(".")[-1], None)
                # Rebuild a real KeyCode so on_press == comparison works
                return keyboard.KeyCode(char=k.strip("'"))

            self.clicker_key = parse_key(data.get("clicker_key"))
            if self.clicker_key:
                name = str(self.clicker_key).replace("'","").replace("Key.","").upper()
                self.click_hotkey_btn.config(text=f"CLICKER: {name}")

            self.macro_key = parse_key(data.get("macro_key"))
            if self.macro_key:
                name = str(self.macro_key).replace("'","").replace("Key.","").upper()
                self.macro_hotkey_btn.config(text=f"PLAY: {name}")
        except Exception:
            pass

    # ══════════════════════════════════════════════════════════════ HELPERS ══

    def _validate_float(self, P):
        if P == "": return True
        parts = P.split(".")
        if len(parts) > 2: return False
        return all(p == "" or p.isdigit() for p in parts)

    def _validate_int(self, P):
        return P == "" or P.isdigit()

    def play_tick(self, freq):
        threading.Thread(target=lambda: winsound.Beep(freq, 80), daemon=True).start()

    def _ui(self, fn):
        self.root.after(0, fn)

    def toggle_clicker(self):
        """Toggle auto-clicking on/off. Called from button OR hotkey."""
        self.clicker_running = not self.clicker_running
        if self.clicker_running:
            self.clicker_toggle_btn.config(
                text="⏹   STOP CLICKING", bg=RED_BG, fg=RED,
                activebackground=RED_HOV, highlightbackground=RED)
            self.clicker_dot.start_pulse()
            self.clicker_dot.config(text="●  RUNNING")
        else:
            self.clicker_toggle_btn.config(
                text="▶   START CLICKING", bg=HOVER, fg=GOLD,
                activebackground=BORDER, highlightbackground=BORDER)
            self.clicker_dot.stop_pulse(fg=MUTED)
            self.clicker_dot.config(text="●  IDLE")

    def stop_all(self):
        self.clicker_running = False
        self.macro_playing   = False
        if self.is_recording:
            self.is_recording = False
            self._ui(lambda: self.rec_btn.config(
                text="⬤   START RECORDING", bg=HOVER, fg=GOLD,
                highlightbackground=BORDER, state="normal"))
        self._ui(lambda: self.clicker_toggle_btn.config(
            text="▶   START CLICKING", bg=HOVER, fg=GOLD,
            activebackground=BORDER, highlightbackground=BORDER))
        self._ui(lambda: self.play_btn.config(
            text="▶   PLAY MACRO", bg=HOVER, fg=GOLD,
            activebackground=BORDER, highlightbackground=BORDER))
        self._ui(lambda: self.clicker_dot.stop_pulse(fg=MUTED))
        self._ui(lambda: self.clicker_dot.config(text="●  IDLE"))
        self._ui(lambda: self.macro_status.stop_pulse(fg=MUTED))
        self._ui(lambda: self.macro_status.config(text="Stopped"))
        self._ui(lambda: self.cps_lbl.config(text="   0 CPS"))
        self._cps_times = []

    def reset_clicks(self):
        self.total_clicks = 0
        self._cps_times   = []
        self._ui(lambda: self.click_count_lbl.config(text="Clicks: 0"))
        self._ui(lambda: self.cps_lbl.config(text="   0 CPS"))

    # ══════════════════════════════════════════════════════════════ HOTKEYS ══

    def prep_hotkey(self, kind):
        self.setting_key_type = kind
        btn = self.click_hotkey_btn if kind == 'clicker' else self.macro_hotkey_btn
        btn.config(text="PRESS ANY KEY…", bg=BORDER, fg=TEXT,
                   highlightbackground=GOLD)

    def on_press(self, key):
        if self.setting_key_type:
            name = str(key).replace("'","").replace("Key.","").upper()
            if self.setting_key_type == 'clicker':
                self.clicker_key = key
                self._ui(lambda: self.click_hotkey_btn.config(
                    text=f"CLICKER: {name}", bg=HOVER, fg=GOLD,
                    highlightbackground=BORDER))
            else:
                self.macro_key = key
                self._ui(lambda: self.macro_hotkey_btn.config(
                    text=f"PLAY: {name}", bg=HOVER, fg=GOLD,
                    highlightbackground=BORDER))
            self.setting_key_type = None
            self.save_config()
            return

        if key == keyboard.Key.esc:
            self.stop_all()
            return

        try:
            if hasattr(key, 'char') and key.char == ']':
                self._ui(self.toggle_record)
                return
        except Exception:
            pass

        if key == self.macro_key:
            self._ui(self.toggle_macro_play)
        if key == self.clicker_key:
            self._ui(self.toggle_clicker)

        if self.is_recording:
            self.macro_events.append(('k_down', str(key), time.time() - self.start_time))

    def on_release(self, key):
        if self.is_recording:
            try:
                if hasattr(key, 'char') and key.char == ']': return
            except Exception: pass
            self.macro_events.append(('k_up', str(key), time.time() - self.start_time))

    def on_move(self, x, y):
        if not self.is_recording: return
        rx, ry = get_real_cursor()
        lx, ly = self._last_move_pos
        if abs(rx-lx) >= MOVE_THRESHOLD_PX or abs(ry-ly) >= MOVE_THRESHOLD_PX:
            self.macro_events.append(('m_move', rx, ry, time.time() - self.start_time))
            self._last_move_pos = (rx, ry)

    def on_click(self, x, y, button, pressed):
        if self.is_recording:
            rx, ry = get_real_cursor()
            self.macro_events.append(('m_click', rx, ry, str(button), pressed,
                                       time.time() - self.start_time))

    def on_scroll(self, x, y, dx, dy):
        if self.is_recording:
            rx, ry = get_real_cursor()
            self.macro_events.append(('m_scroll', rx, ry, dx, dy,
                                       time.time() - self.start_time))

    # ════════════════════════════════════════════════════════════ RECORDING ══

    def toggle_record(self):
        if self.is_waiting: return
        if not self.is_recording:
            self._begin_countdown(3)
        else:
            self.is_recording = False
            self._ui(lambda: self.rec_btn.config(
                text="⬤   START RECORDING", bg=HOVER, fg=GOLD,
                highlightbackground=BORDER, state="normal"))
            count  = len(self.macro_events)
            detail = self._macro_summary()
            self._ui(lambda: self.macro_status.stop_pulse(fg=GOLD))
            self._ui(lambda: self.macro_status.config(text=f"Recorded {count} events"))
            self._ui(lambda: self.macro_detail.config(text=detail))
            self.play_tick(800)

    def _begin_countdown(self, n):
        """Countdown runs entirely on the main thread via root.after — no lag."""
        if n == 3:
            # First tick: set up state and create the circle
            self.is_waiting = True
            self.rec_btn.config(state="disabled")
            self._cd_circle = VisualCircle()

        self._cd_circle.update(n)
        self.macro_status.config(text=f"Starting in {n}…", fg=GOLD)
        self.play_tick(1000)

        if n > 1:
            self.root.after(1000, lambda: self._begin_countdown(n - 1))
        else:
            self.root.after(1000, self._start_recording)

    def _start_recording(self):
        self._cd_circle.destroy()
        self._cd_circle = None
        self.macro_events    = []
        origin               = get_real_cursor()
        self._last_move_pos  = origin
        self._record_origin  = origin   # cursor pos at recording start
        self.start_time      = time.time()
        self.is_waiting     = False
        self.is_recording   = True
        self.rec_btn.config(text="⏹   STOP RECORDING", bg=RED_BG, fg=RED,
                            activebackground=RED_HOV,
                            highlightbackground=RED, state="normal")
        self.macro_status.config(text="● RECORDING")
        self.macro_status._on  = RED
        self.macro_status._off = RED_BG
        self.macro_status.start_pulse()
        self.play_tick(1500)

    # ═════════════════════════════════════════════════════════════ PLAYBACK ══

    def toggle_macro_play(self):
        if self.is_recording: return
        if not self.macro_events:
            self.macro_status.config(text="No macro to play — record one first", fg=RED)
            return
        self.macro_playing = not self.macro_playing
        if self.macro_playing:
            self.play_btn.config(text="⏹   STOP MACRO", bg=RED_BG, fg=RED,
                                  activebackground=RED_HOV, highlightbackground=RED)
            self.macro_status.stop_pulse()
            self.macro_status._on  = GOLD_LT
            self.macro_status._off = GOLD_DIM
            self.macro_status.config(text="▶ Playing…", fg=GOLD_LT)
            self.macro_status.start_pulse()
            threading.Thread(target=self.macro_playback_loop, daemon=True).start()
        else:
            self.play_btn.config(text="▶   PLAY MACRO", bg=HOVER, fg=GOLD,
                                  activebackground=BORDER, highlightbackground=BORDER)
            self.macro_status.stop_pulse(fg=MUTED)
            self.macro_status.config(text="Stopped")

    def macro_playback_loop(self):
        # Virtual-screen bounds for clamping (handles multi-monitor too)
        vx = ctypes.windll.user32.GetSystemMetrics(76)   # SM_XVIRTUALSCREEN
        vy = ctypes.windll.user32.GetSystemMetrics(77)   # SM_YVIRTUALSCREEN
        vw = ctypes.windll.user32.GetSystemMetrics(78)   # SM_CXVIRTUALSCREEN
        vh = ctypes.windll.user32.GetSystemMetrics(79)   # SM_CYVIRTUALSCREEN

        # Offset = where the mouse is now minus where it was when recording started
        cx, cy   = get_real_cursor()
        ox       = cx - self._record_origin[0]
        oy       = cy - self._record_origin[1]

        SetCursorPos = ctypes.windll.user32.SetCursorPos

        while self.macro_playing:
            last_t = 0
            speed  = self._speed
            for ev in self.macro_events:
                if not self.macro_playing: break
                delta = (ev[-1] - last_t) / speed
                if delta > 0:
                    time.sleep(delta)
                last_t = ev[-1]
                kind = ev[0]
                if kind in ('m_move', 'm_click'):
                    # SetCursorPos uses raw physical pixel coords — no scaling math needed
                    x = max(vx, min(vx + vw - 1, int(ev[1]) + ox))
                    y = max(vy, min(vy + vh - 1, int(ev[2]) + oy))
                    SetCursorPos(x, y)
                    if kind == 'm_click':
                        bs = ev[3]
                        if "right" in bs:
                            d_flag, u_flag = MOUSEEVENTF_RIGHTDOWN,  MOUSEEVENTF_RIGHTUP
                        elif "middle" in bs:
                            d_flag, u_flag = MOUSEEVENTF_MIDDLEDOWN, MOUSEEVENTF_MIDDLEUP
                        else:
                            d_flag, u_flag = MOUSEEVENTF_LEFTDOWN,   MOUSEEVENTF_LEFTUP
                        flag = d_flag if ev[4] else u_flag
                        ctypes.windll.user32.mouse_event(flag, 0, 0, 0, 0)
                elif kind == 'm_scroll':
                    x = max(vx, min(vx + vw - 1, int(ev[1]) + ox))
                    y = max(vy, min(vy + vh - 1, int(ev[2]) + oy))
                    SetCursorPos(x, y)
                    ctypes.windll.user32.mouse_event(0x0800, 0, 0, int(ev[4] * 120), 0)
                elif kind in ('k_down', 'k_up'):
                    k_str = ev[1].strip("'")
                    try:
                        key_obj = (getattr(keyboard.Key, k_str.split(".")[-1])
                                   if "Key." in k_str else k_str)
                        if kind == 'k_down': self.kb_ctrl.press(key_obj)
                        else:                self.kb_ctrl.release(key_obj)
                    except Exception: pass
            if not self._loop: break
        self.macro_playing = False
        self._ui(lambda: self.play_btn.config(
            text="▶   PLAY MACRO", bg=HOVER, fg=GOLD,
            activebackground=BORDER, highlightbackground=BORDER))
        self._ui(lambda: self.macro_status.stop_pulse(fg=MUTED))
        self._ui(lambda: self.macro_status.config(text="Finished"))

    # ══════════════════════════════════════════════════════════════ CLICKER ══

    def clicker_loop(self):
        k_map = {"Space":   keyboard.Key.space,
                   "Shift":   keyboard.Key.shift,
                   "Control": keyboard.Key.ctrl,
                   "Enter":   keyboard.Key.enter}
        while True:
            if self.clicker_running:
                try:
                    delay = self._delay
                    if self._randomize:
                        delay += random.uniform(0, 0.01)

                    winclick(self._click_btn)

                    choice = self._extra_key
                    if choice != "None":
                        target = k_map.get(choice, choice)
                        self.kb_ctrl.press(target)
                        self.kb_ctrl.release(target)

                    self.total_clicks += 1
                    now = time.time()
                    self._cps_times.append(now)
                    self._cps_times = [t for t in self._cps_times if now - t <= 1.0]
                    cps = len(self._cps_times)

                    limit = self._limit
                    if limit > 0 and self.total_clicks >= limit:
                        self.clicker_running = False
                        self._ui(lambda: self.clicker_dot.stop_pulse(fg=MUTED))
                        self._ui(lambda: self.clicker_dot.config(text="●  LIMIT REACHED"))

                    if self.total_clicks % 3 == 0 or not self.clicker_running:
                        tc = self.total_clicks
                        self._ui(lambda tc=tc, cps=cps: (
                            self.click_count_lbl.config(text=f"Clicks: {tc}"),
                            self.cps_lbl.config(text=f"   {cps} CPS"),
                        ))
                    time.sleep(delay)
                except Exception as e:
                    err = str(e)
                    self._ui(lambda err=err: self.clicker_dot.config(
                        text=f"Error: {err}", fg=RED))
                    time.sleep(0.5)
            else:
                if self._cps_times:
                    self._cps_times = []
                    self._ui(lambda: self.cps_lbl.config(text="   0 CPS"))
                time.sleep(0.05)

    # ══════════════════════════════════════════════════════════════ FILE OPS ══

    def _macro_summary(self):
        clicks  = sum(1 for e in self.macro_events if e[0] == 'm_click' and e[4])
        keys    = sum(1 for e in self.macro_events if e[0] == 'k_down')
        moves   = sum(1 for e in self.macro_events if e[0] == 'm_move')
        scrolls = sum(1 for e in self.macro_events if e[0] == 'm_scroll')
        return f"Clicks: {clicks}   Keys: {keys}   Moves: {moves}   Scrolls: {scrolls}"

    def save_macro_file(self):
        p = filedialog.asksaveasfilename(
            defaultextension=".json",
            filetypes=[("JSON macro", "*.json"), ("All files", "*.*")])
        if not p: return
        try:
            with open(p, 'w') as f:
                json.dump([list(e) for e in self.macro_events], f, indent=2)
            self.macro_status.config(text="Saved ✓", fg=GOLD)
        except Exception as ex:
            self.macro_status.config(text=f"Save error: {ex}", fg=RED)

    def load_macro_file(self):
        p = filedialog.askopenfilename(
            filetypes=[("JSON macro", "*.json"), ("All files", "*.*")])
        if not p: return
        try:
            with open(p, 'r') as f:
                self.macro_events = [tuple(x) for x in json.load(f)]
            detail = self._macro_summary()
            self.macro_status.config(text=f"Loaded {len(self.macro_events)} events", fg=GOLD)
            self.macro_detail.config(text=detail)
        except Exception as ex:
            self.macro_status.config(text=f"Load error: {ex}", fg=RED)

    def clear_macro(self):
        self.macro_events = []
        self.macro_status.stop_pulse(fg=MUTED)
        self.macro_status.config(text="No macro loaded")
        self.macro_detail.config(text="")


if __name__ == "__main__":
    root = tk.Tk()
    UltimateAutomationPro(root)
    root.mainloop()
