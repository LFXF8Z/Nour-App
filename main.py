# -*- coding: utf-8 -*-
"""
NOUR v4 - Apprendre l'islam en profondeur (Kivy : Android + PC)

Interface « jeu mobile » : parcours en chemin (type Mario / Candy Crush), boutons à relief,
fonds chaleureux de La Mecque, mini-jeux (Halal/Haram/Makrouh/Mubah) et apprentissage de l'arabe.

Test PC :  py -3.12 -m pip install -r requirements.txt  puis  py -3.12 main.py
"""
from kivy.config import Config
from kivy.utils import platform

if platform not in ("android", "ios"):
    # Sur PC, la fenêtre s'ouvre au format téléphone (redimensionnable).
    Config.set("graphics", "width", "430")
    Config.set("graphics", "height", "720")
    Config.set("graphics", "minimum_width", "320")
    Config.set("graphics", "minimum_height", "520")
    Config.set("graphics", "resizable", "1")

import datetime
import hashlib
import json
import os
import random
import ssl
import threading
import time
import urllib.parse
import urllib.request

from kivy.animation import Animation
from kivy.app import App
from kivy.clock import Clock
from kivy.core.window import Window
from kivy.graphics import Color, Ellipse, Line, Rectangle, RoundedRectangle
from kivy.metrics import dp, sp
from kivy.properties import NumericProperty
from kivy.uix.anchorlayout import AnchorLayout
from kivy.uix.boxlayout import BoxLayout
from kivy.uix.floatlayout import FloatLayout
from kivy.uix.gridlayout import GridLayout
from kivy.uix.label import Label
from kivy.uix.modalview import ModalView
from kivy.uix.screenmanager import FadeTransition, Screen, ScreenManager
from kivy.uix.scrollview import ScrollView
from kivy.uix.textinput import TextInput
from kivy.uix.widget import Widget
from kivy.utils import escape_markup
from kivy.utils import get_color_from_hex as hx

from ui import (BASE, ASSETS, Background, Bar, GameButton, RoundLabel, big_button, fixed_label, flow_label,
                fs, ic, icm, icon_label, lighten, pill, rich, shade, shape_arabic, MAX_W,
                CARD, CARD_SEL, CREAM, EMERALD, GOLD, GOLD_D, GREEN, INK, LOCKED, MUTED, ORANGE, PAPER,
                PLUM, BLUE, RED, TEXT, TRACK, TRANSPARENT)
import arabic_data
import status_data
from content_prophets import CHAPTERS as PROPHETS
from questions import CHAPTERS as HISTORY

LEVEL_SIZE = 4
OFFSETS = [0.5, 0.76, 0.5, 0.24]
GOLDHEX = "ffc857"

# ----------------------------------------------------------------------------
#  ORGANISATION DU CONTENU : Prophète ﷺ -> prophètes -> califes et histoire -> foi et pratique
# ----------------------------------------------------------------------------
H = {c["id"]: c for c in HISTORY}
P = {c["id"]: c for c in PROPHETS}
SECTIONS = [
    {"title": "La vie du Prophète Muhammad", "short": "VIE DU PROPHÈTE", "suffix": " [font=ar]ﷺ[/font]",
     "sub": "De sa naissance à son décès, étape par étape", "color": "#ffc857",
     "chapters": [H[i] for i in ("elephant", "enfance", "revelation", "epreuves", "isra", "hegire", "medine", "conquete")]},
    {"title": "Les prophètes", "short": "LES PROPHÈTES", "suffix": "",
     "sub": "D'Adam à Isa : leurs choix, leurs épreuves, leurs récits", "color": "#7fd1b9",
     "chapters": list(PROPHETS)},
    {"title": "Les califes et l'histoire de l'islam", "short": "HISTOIRE DE L'ISLAM", "suffix": "",
     "sub": "Des compagnons aux grands empires", "color": "#f2993d",
     "chapters": [H[i] for i in ("abubakr", "khalid", "omar", "uthman", "fitna", "omeyyades", "abbassides", "andalus",
                                  "croisades", "empires", "moderne")]},
    {"title": "Foi et pratique", "short": "FOI ET PRATIQUE", "suffix": "", "sub": "Anges, piliers de l'islam, halal et haram",
     "color": "#c9a0e6", "chapters": [H[i] for i in ("anges", "piliers", "halal")]},
]


def split_in_lessons(questions, size=LEVEL_SIZE):
    n = len(questions)
    parts = max(1, -(-n // size))
    base, rest = divmod(n, parts)
    out, i = [], 0
    for p in range(parts):
        k = base + (1 if p < rest else 0)
        out.append(questions[i:i + k])
        i += k
    return out


QMAP = {}
LESSONS = []
for _si, _sec in enumerate(SECTIONS):
    for _ch in _sec["chapters"]:
        for _q in _ch["q"]:
            _q["id"] = hashlib.md5(_q["q"].encode("utf-8")).hexdigest()[:10]
            _q["chapter_title"] = _ch["title"]
            QMAP[_q["id"]] = _q
        _parts = split_in_lessons(_ch["q"])
        for _k, _qs in enumerate(_parts):
            LESSONS.append({"id": f"{_ch['id']}-{_k + 1}", "chapter": _ch, "part": _k + 1, "questions": _qs,
                            "section": _si, "first": not LESSONS})
        # évaluation : toutes les questions vues dans le chapitre
        LESSONS.append({"id": f"{_ch['id']}-eval", "kind": "eval", "chapter": _ch, "part": len(_parts) + 1,
                        "questions": list(_ch["q"]), "section": _si, "first": False})

ALESSONS = arabic_data.build_lessons()
for _l in ALESSONS:
    for _q in _l["questions"]:
        QMAP[_q["id"]] = _q
for _q in status_data.QUESTIONS:
    QMAP[_q["id"]] = _q

# ----------------------------------------------------------------------------
#  HEURES DE PRIÈRE
# ----------------------------------------------------------------------------
PRAYERS = [("Fajr", "Fajr"), ("Sunrise", "Chourouk"), ("Dhuhr", "Dhuhr"),
           ("Asr", "Asr"), ("Maghrib", "Maghrib"), ("Isha", "Isha")]
NEXT_KEYS = ("Fajr", "Dhuhr", "Asr", "Maghrib", "Isha")
PRAYER_FR = dict(PRAYERS)
DEFAULT_METHOD = 12  # méthode France (modifiable dans les paramètres)


def _ssl_context():
    try:
        import certifi
        return ssl.create_default_context(cafile=certifi.where())
    except Exception:
        return ssl.create_default_context()


def http_json(url, timeout=8):
    req = urllib.request.Request(url, headers={"User-Agent": "NourIslamApp/2.0"})
    with urllib.request.urlopen(req, timeout=timeout, context=_ssl_context()) as r:
        return json.loads(r.read().decode("utf-8"))


def fetch_prayer(address=None, method=DEFAULT_METHOD):
    if not address:
        raise RuntimeError("Choisis une ville pour calculer les horaires de prière.")
    today = datetime.date.today().strftime("%d-%m-%Y")
    url = f"https://api.aladhan.com/v1/timingsByAddress/{today}?address={urllib.parse.quote(address)}&method={int(method)}"
    d = http_json(url)
    if d.get("code") != 200:
        raise RuntimeError("Réponse invalide")
    t = d["data"]["timings"]
    hijri_data = d.get("data", {}).get("date", {}).get("hijri", {})
    month_data = hijri_data.get("month", {})
    month_name = month_data.get("en", "") if isinstance(month_data, dict) else str(month_data)
    hijri = " ".join(str(v) for v in (hijri_data.get("day", ""), month_name, hijri_data.get("year", "")) if v).strip()
    return {"city": address, "date": today, "hijri": hijri, "timings": {k: t[k][:5] for k, _ in PRAYERS}}


# ----------------------------------------------------------------------------
#  FENÊTRES (popups) AU STYLE DE L'APPLICATION
# ----------------------------------------------------------------------------
class NPopup(ModalView):
    """Remplace Popup : carte arrondie chaleureuse, centrée, largeur « téléphone »."""

    def __init__(self, title="", content=None, **kw):
        kw.pop("separator_height", None)
        kw.setdefault("size_hint", (0.92, 0.8))
        kw.setdefault("size_hint_max_x", MAX_W)
        super().__init__(background="", background_color=(0, 0, 0, 0), overlay_color=(0.05, 0.02, 0.02, 0.68), **kw)
        self.content = content
        card = BoxLayout(orientation="vertical", padding=dp(14), spacing=dp(10))
        with card.canvas.before:
            Color(*shade(CARD, 0.7))
            self._sh = RoundedRectangle(radius=[dp(24)])
            Color(*CARD)
            self._bg = RoundedRectangle(radius=[dp(24)])
            Color(1, 0.78, 0.34, 0.35)
            self._bd = Line(rounded_rectangle=(0, 0, 1, 1, dp(24)), width=dp(1.4))

        def upd(*_):
            self._sh.pos, self._sh.size = (card.x, card.y - dp(4)), card.size
            self._bg.pos, self._bg.size = card.pos, card.size
            self._bd.rounded_rectangle = (card.x, card.y, card.width, card.height, dp(24))
        card.bind(pos=upd, size=upd)
        if title:
            card.add_widget(Label(text=title, color=GOLD, bold=True, font_size=fs(18), size_hint_y=None, height=dp(30)))
        if content is not None:
            card.add_widget(content)
        self.add_widget(card)
        self.card = card


Popup = NPopup


class Sheet(ModalView):
    """Feuille qui monte du bas de l'écran (résumé d'un niveau)."""

    def __init__(self, content, accent=GOLD, **kw):
        w = min(Window.width, MAX_W)
        super().__init__(size_hint=(None, None), width=w, height=dp(300), pos_hint={"center_x": 0.5, "y": 0},
                         background="", background_color=(0, 0, 0, 0), overlay_color=(0.05, 0.02, 0.02, 0.62), **kw)
        self.box = content
        self.accent = accent
        with content.canvas.before:
            Color(*shade(CARD, 0.7))
            self._sh = RoundedRectangle(radius=[dp(28), dp(28), 0, 0])
            Color(*CARD)
            self._bg = RoundedRectangle(radius=[dp(28), dp(28), 0, 0])
            Color(*accent)
            self._top = RoundedRectangle(radius=[dp(28), dp(28), 0, 0])

        def upd(*_):
            self._sh.pos, self._sh.size = (content.x, content.y - dp(3)), content.size
            self._bg.pos, self._bg.size = content.pos, content.size
            self._top.pos = (content.x, content.top - dp(8))
            self._top.size = (content.width, dp(8))
        content.bind(pos=upd, size=upd)
        content.bind(minimum_height=lambda i, h: setattr(self, "height", h))
        self.add_widget(content)

    def on_open(self):
        self.box.opacity = 0
        Animation(opacity=1, d=0.18).start(self.box)


# ----------------------------------------------------------------------------
#  CARTE DU PARCOURS (chemin tracé, niveaux en zigzag)
# ----------------------------------------------------------------------------
class Pulse(Widget):
    """Anneau qui pulse derrière le prochain niveau à jouer."""
    phase = NumericProperty(0.0)

    def __init__(self, color, **kw):
        super().__init__(size_hint=(None, None), **kw)
        with self.canvas:
            self._c = Color(*color[:3], 0.0)
            self._e = Ellipse(pos=self.pos, size=self.size)
        self._rgb = color[:3]
        self.bind(pos=self._u, size=self._u)
        self._anim = Animation(phase=1.0, d=1.5) + Animation(phase=0.0, d=0.001)
        self._anim.repeat = True
        self._anim.start(self)
        self.bind(phase=self._u)

    def _u(self, *a):
        grow = dp(18) * self.phase
        self._e.pos = (self.x - grow, self.y - grow)
        self._e.size = (self.width + 2 * grow, self.height + 2 * grow)
        self._c.rgba = (*self._rgb, 0.55 * (1 - self.phase))


class MapView(FloatLayout):
    offset = NumericProperty(0)
    NODE_W, NODE_H = dp(70), dp(76)

    def __init__(self, groups, lessons, done, unlocked, on_open, **kw):
        super().__init__(size_hint_y=None, **kw)
        self.items = []
        self.current_off = 0
        self.nodes = []
        k = 0
        off = dp(12)
        current_set = False
        for g in groups:
            if g.get("header"):
                hd = self._header(g["header"])
                self.items.append((hd, off, dp(56), "wide"))
                off += dp(56) + dp(10)
            bn = self._banner(g)
            self.items.append((bn, off, dp(74), "wide"))
            off += dp(74) + dp(58)
            for gi, lesson in g["lessons"]:
                lid = lesson["id"]
                is_done = lid in done
                is_open = unlocked(gi)
                stars = done.get(lid, 0)
                color = hx(g["color"])
                is_eval = lesson.get("kind") == "eval"
                if is_done:
                    bg, txt = GOLD, icm("check", "3b2218", sp(26))
                elif is_open and is_eval:
                    bg, txt = hx("#e8743b"), icm("crown", "fff3de", sp(26))
                elif is_open:
                    bg, txt = color, f"[b]{lesson['part']}[/b]"
                else:
                    bg, txt = hx("#7a625a"), icm("lock", "d9c0a4", sp(22))
                node = GameButton(text=txt, markup=True, bg=bg, color=INK if is_done else CREAM, circle=True,
                                  font_size=fs(24), depth=dp(6), size_hint=(None, None),
                                  size=(dp(64), dp(64) + dp(6)))
                node.bind(on_release=lambda *_, i=gi, f=on_open: f(i))
                st = "".join(f"[color={'ffc857' if i < stars else '6b4a3e'}]{icm('star')}[/color]" for i in range(3))
                star_lbl = Label(text=st, markup=True, font_size=sp(14), size_hint=(None, None), size=(dp(70), dp(18)))
                star_lbl.opacity = 1 if (is_open or is_done) else 0.0
                cx_idx = k
                self.nodes.append((node, star_lbl, cx_idx, off, is_done, is_open))
                if is_open and not is_done and not current_set:
                    current_set = True
                    self.current_off = off
                    self.pulse = Pulse(color, size=(dp(64), dp(64)))
                    self.bubble = RoundLabel(text="[b]COMMENCER[/b]", markup=True, bg=PAPER, color=INK, bold=True,
                                             font_size=sp(11), size_hint=(None, None), size=(dp(92), dp(26)),
                                             radius=dp(13))
                    self.add_widget(self.pulse)
                    self.add_widget(self.bubble)
                    Animation.stop_all(self.bubble)
                    self._bob = Animation(offset=dp(5), d=0.6, t="in_out_quad") + Animation(offset=0, d=0.6, t="in_out_quad")
                    self._bob.repeat = True
                self.add_widget(node)
                self.add_widget(star_lbl)
                off += dp(104)
                k += 1
            off += dp(14)
        self.total = off + dp(30)
        self.height = self.total
        self.bind(pos=self._layout, size=self._layout)
        for w, *_ in self.items:
            self.add_widget(w)
        if hasattr(self, "bubble"):
            self.remove_widget(self.bubble)
            self.add_widget(self.bubble)
        with self.canvas.before:
            Color(0.18, 0.07, 0.08, 0.50)
            self._l_border = Line(points=[], width=dp(25), cap="round", joint="round")
            Color(0.97, 0.84, 0.60, 1)
            self._l_road = Line(points=[], width=dp(18), cap="round", joint="round")
            Color(1, 0.80, 0.34, 1)
            self._l_done = Line(points=[], width=dp(18), cap="round", joint="round")
            Color(1, 1, 1, 0.55)
            self._l_dash = Line(points=[], width=dp(2), dash_length=dp(9), dash_offset=dp(8))
        Clock.schedule_once(self._layout, 0)

    def on_offset(self, _w, v):
        if hasattr(self, "bubble") and hasattr(self, "_bubble_base"):
            self.bubble.y = self._bubble_base + v

    def _header(self, section):
        title = f"[b]{escape_markup(section['title'])}[/b]{section.get('suffix', '')}\n[size={int(sp(11))}]{escape_markup(section['sub'])}[/size]"
        hd = RoundLabel(text=title, markup=True, bg=(0.1, 0.04, 0.05, 0.78), color=hx(section["color"]),
                        font_size=fs(17), halign="center", valign="middle", radius=dp(18),
                        border=(*hx(section["color"])[:3], 0.55), size_hint=(None, None))
        hd.bind(size=lambda w, s: setattr(w, "text_size", (s[0] - dp(16), s[1])))
        return hd

    def _banner(self, g):
        color = hx(g["color"])
        n_done = g.get("n_done", 0)
        n_all = len(g["lessons"])
        text = (f"[size={int(sp(10))}][color=ffe2a8]{g.get('tag', '')} · CHAPITRE {g['number']:02d}[/color][/size]\n"
                f"[b]{escape_markup(g['title'])}[/b]\n"
                f"[size={int(sp(11))}]{escape_markup(g['sub'])}[/size]")
        bn = RoundLabel(text=text, markup=True, bg=shade(color, 0.78), color=CREAM, font_size=fs(15),
                        halign="left", valign="middle", radius=dp(18), border=(1, 1, 1, 0.28),
                        size_hint=(None, None), padding=[dp(18), dp(6), dp(84), dp(6)])
        bn.bind(size=lambda w, s: setattr(w, "text_size", s))
        badge = RoundLabel(text=f"{icm('star')} {n_done}/{n_all}", markup=True, bg=(0, 0, 0, 0.30), color=GOLD,
                           bold=True, font_size=sp(12), radius=dp(12), size_hint=(None, None), size=(dp(60), dp(26)))
        bn.badge = badge
        return bn

    def _layout(self, *a):
        w = self.width
        if w < 10:
            return
        margin = dp(14)
        pts, done_pts = [], []
        last_done = -1
        for idx, (node, star, k, off, is_done, is_open) in enumerate(self.nodes):
            if is_done:
                last_done = idx
        centers = []
        for idx, (node, star, k, off, is_done, is_open) in enumerate(self.nodes):
            cx = self.x + max(dp(54), min(w - dp(54), w * OFFSETS[k % 4]))
            top = self.top - off
            node.pos = (cx - node.width / 2, top - node.height)
            star.pos = (cx - star.width / 2, node.y - star.height - dp(2))
            cy = node.y + dp(6) + dp(32)
            centers.append((cx, cy))
            if getattr(self, "pulse", None) is not None and is_open and not is_done and abs(off - self.current_off) < 1:
                self.pulse.pos = (cx - dp(32), cy - dp(32))
                self._bubble_base = cy + dp(32) + dp(14)
                self.bubble.x = cx - self.bubble.width / 2
                self.bubble.y = self._bubble_base + self.offset
                if not getattr(self, "_bob_started", False):
                    self._bob_started = True
                    self._bob.start(self)
        for widget, off, h, kind in self.items:
            widget.size = (w - 2 * margin, h)
            widget.pos = (self.x + margin, self.top - off - h)
            if hasattr(widget, "badge"):
                b = widget.badge
                if b.parent is None:
                    self.add_widget(b)
                b.pos = (widget.right - b.width - dp(12), widget.y + (h - b.height) / 2)
        def bez(p0, p1):
            (x0, y0), (x1, y1) = p0, p1
            ym = (y0 + y1) / 2
            out = []
            for i in range(0, 21):
                t = i / 20
                mt = 1 - t
                x = mt ** 3 * x0 + 3 * mt * mt * t * x0 + 3 * mt * t * t * x1 + t ** 3 * x1
                y = mt ** 3 * y0 + 3 * mt * mt * t * ym + 3 * mt * t * t * ym + t ** 3 * y1
                out += [x, y]
            return out
        for i in range(len(centers) - 1):
            seg = bez(centers[i], centers[i + 1])
            pts += seg
            if i < last_done:
                done_pts += seg
        self._l_border.points = pts
        self._l_road.points = pts
        self._l_dash.points = pts
        self._l_done.points = done_pts


class MapScreen(Screen):
    """Parcours principal (histoire) ou parcours de l'arabe."""

    def build(self, app, kind="history"):
        self.app, self.kind = app, kind
        self.clear_widgets()
        root = BoxLayout(orientation="vertical", padding=[dp(10), dp(8), dp(10), 0], spacing=dp(8))
        head = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(8))
        if kind == "arabic":
            back = GameButton(text=icm("left"), markup=True, bg=hx("#5a3a2e"), size_hint=(None, None),
                              size=(dp(44), dp(44) + dp(4)), depth=dp(4), radius=dp(14), font_size=fs(17))
            back.bind(on_release=lambda *_: app.open_tab("games"))
            head.add_widget(back)
            title = "Apprendre l'arabe"
        else:
            title = "Nour"
        head.add_widget(Label(text=(f"[font=ar][size={int(sp(34))}]{shape_arabic('نور')}[/size][/font]  [b]Nour[/b]"
                                    if kind != "arabic" else f"[b]{title}[/b]"),
                              markup=True, color=GOLD, font_size=fs(24), halign="left", valign="middle", size_hint_x=1))
        head.children[0].bind(size=lambda i, s: setattr(i, "text_size", s))
        streak = app.current_streak()
        head.add_widget(pill(f"{icm('fire', 'ffc857' if streak else 'a58f80')} {streak}", (0.1, 0.04, 0.05, 0.72),
                             GOLD if streak else MUTED, 13, 30))
        head.add_widget(pill(f"{icm('gem', '7fd9ff')} {app.progress['xp']} XP", (0.1, 0.04, 0.05, 0.72), CREAM, 13, 30))
        root.add_widget(head)

        if kind == "history":
            tools = BoxLayout(size_hint_y=None, height=dp(44) + dp(4), spacing=dp(8))
            for text, bg, fg, cb in (
                (f"{icm('rotate')}  Réviser · {len(app.progress['mistakes'])}", hx("#c94a4a"), CREAM, app.show_revisions),
                (f"{icm('clock')}  Chronologie", hx("#5a3a2e"), CREAM, app.show_timeline),
                (f"{icm('language')}  Arabe", GOLD, INK, app.open_arabic),
            ):
                b = GameButton(text=text, markup=True, bg=bg, color=fg, font_size=fs(12), radius=dp(14), depth=dp(4))
                b.bind(on_release=lambda *_, c=cb: c())
                tools.add_widget(b)
            root.add_widget(tools)

        if kind == "history":
            lessons, done = LESSONS, app.progress["done"]
            groups = []
            by_chapter = {}
            for gi, lesson in enumerate(LESSONS):
                by_chapter.setdefault(lesson["chapter"]["id"], []).append((gi, lesson))
            for si, section in enumerate(SECTIONS):
                for ci, ch in enumerate(section["chapters"]):
                    ls = by_chapter.get(ch["id"], [])
                    groups.append({"header": None, "tag": section["short"], "title": ch["title"], "sub": ch["sub"],
                                   "color": ch["color"], "number": ci + 1, "lessons": ls,
                                   "n_done": sum(1 for _, l in ls if l["id"] in done)})
            unlocked, on_open = app.is_unlocked, app.open_lesson
        else:
            lessons, done = ALESSONS, app.progress["done"]
            groups = [{"header": None, "tag": "ALPHABET ARABE",
                       "title": l["chapter"]["title"].replace("Arabe · ", ""), "sub": l["chapter"]["sub"],
                       "color": l["chapter"]["color"], "number": gi + 1, "lessons": [(gi, l)],
                       "n_done": 1 if l["id"] in done else 0} for gi, l in enumerate(ALESSONS)]
            unlocked, on_open = app.is_unlocked_ar, app.open_lesson_ar

        self.sv = ScrollView(do_scroll_x=False, bar_width=dp(3), scroll_type=["bars", "content"])
        self.map = MapView(groups, lessons, done, unlocked, on_open)
        self.sv.add_widget(self.map)
        root.add_widget(self.sv)
        self.add_widget(root)
        Clock.schedule_once(self._scroll_to_current, 0.15)

    def _scroll_to_current(self, *_):
        m, sv = self.map, self.sv
        if m.height <= sv.height or not m.current_off:
            sv.scroll_y = 1
            return
        target = m.current_off - sv.height * 0.35
        sv.scroll_y = max(0.0, min(1.0, 1 - target / (m.height - sv.height)))


# ----------------------------------------------------------------------------
#  ÉCRAN D'ACCUEIL DES MINI-JEUX
# ----------------------------------------------------------------------------
class GameCard(GameButton):
    pass


class HubScreen(Screen):
    def build(self, app):
        self.clear_widgets()
        root = BoxLayout(orientation="vertical", padding=[dp(14), dp(12), dp(14), dp(6)], spacing=dp(10))
        root.add_widget(Label(text=f"[b]Mini-jeux[/b]", markup=True, color=GOLD, font_size=fs(26),
                              size_hint_y=None, height=dp(44), halign="left", valign="middle"))
        root.children[0].bind(size=lambda i, s: setattr(i, "text_size", s))
        sv = ScrollView(do_scroll_x=False, bar_width=dp(3))
        col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(12), padding=[0, 0, 0, dp(16)])
        col.bind(minimum_height=col.setter("height"))
        best = app.progress.get("status_best", 0)
        done_ar = sum(1 for l in ALESSONS if l["id"] in app.progress["done"])
        cards = [
            ("scale", "Halal, Haram, Makrouh ou Mubah ?", "Tu choisis le statut de chaque acte. 10 actes par partie.",
             f"Meilleur score : {best}/10", hx("#d9822b"), app.start_status),
            ("language", "Apprendre l'arabe", "Lettres, prononciation avec le son, et rôle dans les phrases.",
             f"{done_ar}/{len(ALESSONS)} niveaux terminés", hx("#3aa0a8"), app.open_arabic),
            ("rotate", "Mes erreurs à réviser", "Rejoue les questions qui t'ont posé problème.",
             f"{len(app.progress['mistakes'])} question(s)", hx("#c94a4a"), app.show_revisions),
        ]
        for icon, title, desc, meta, color, cb in cards:
            col.add_widget(self._card(icon, title, desc, meta, color, cb))
        sv.add_widget(col)
        root.add_widget(sv)
        self.add_widget(root)

    def _card(self, icon, title, desc, meta, color, cb):
        btn = GameButton(bg=hx("#fff3de"), radius=dp(22), depth=dp(6), size_hint_y=None, height=dp(142))
        inner = BoxLayout(orientation="horizontal", spacing=dp(12), padding=[dp(14), dp(10), dp(14), dp(16)])
        medal = BoxLayout(size_hint=(None, 1), width=dp(64))
        disc = GameButton(text=icm(icon), markup=True, circle=True, bg=color, font_size=sp(26),
                          size_hint=(None, None), size=(dp(60), dp(66)), depth=dp(5))
        disc.disabled = False
        disc.bind(on_release=lambda *_: cb())
        medal.add_widget(AnchorLayout(anchor_x="center", anchor_y="center"))
        medal.children[0].add_widget(disc)
        txt = BoxLayout(orientation="vertical", spacing=dp(2))
        for t, c, s, b in ((title, INK, 16, True), (desc, hx("#6b4a3e"), 12, False), (meta, hx("#b36b16"), 11, True)):
            l = fixed_label(t, color=c, font_size=fs(s), bold=b, halign="left")
            txt.add_widget(l)
        inner.add_widget(medal)
        inner.add_widget(txt)
        btn.add_widget(inner)
        btn.bind(pos=lambda *_: setattr(inner, "pos", (btn.x, btn.y + btn.depth)),
                 size=lambda *_: setattr(inner, "size", (btn.width, btn.height - btn.depth)))
        btn.bind(on_release=lambda *_: cb())
        inner.pos, inner.size = (btn.x, btn.y + btn.depth), (btn.width, btn.height - btn.depth)
        return btn


# ----------------------------------------------------------------------------
#  QUIZ
# ----------------------------------------------------------------------------
def hearts_markup(n, total=3):
    return " ".join(icm("heart", "ee5a55" if i < n else "6b4a3e") for i in range(total))


class QuizScreen(Screen):
    def load(self, app, lesson):
        self.app = app
        self.lesson = lesson
        self.ch = lesson["chapter"]
        self.review = bool(lesson.get("review"))
        qs = []
        for q in lesson["questions"]:
            order = list(range(len(q["opts"])))
            random.shuffle(order)
            qs.append(dict(q, shuffled=[q["opts"][i] for i in order], correct=order.index(0)))
        self.qs = qs
        self.qi = 0
        self.hearts = 3
        self.mistakes = 0
        self.errors = {}
        self.sel = None
        self.checked = False
        color = hx(self.ch["color"])

        self.clear_widgets()
        root = BoxLayout(orientation="vertical", padding=[dp(14), dp(10), dp(14), dp(12)], spacing=dp(10))
        top = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(10))
        close = GameButton(text=icm("xmark"), markup=True, bg=hx("#5a3a2e"), size_hint=(None, None),
                           size=(dp(44), dp(44) + dp(4)), depth=dp(4), radius=dp(14), font_size=fs(17))
        close.bind(on_release=lambda *_: app.ask_quit())
        self.bar = Bar(size_hint_y=None, height=dp(16), pos_hint={"center_y": 0.5}, fill=color)
        self.timer_lbl = Label(text="", markup=True, color=GOLD, bold=True, font_size=fs(13), size_hint=(None, 1), width=0)
        self.hearts_lbl = Label(text="", markup=True, font_size=sp(15), size_hint=(None, 1), width=dp(66))
        top.add_widget(close)
        top.add_widget(self.bar)
        top.add_widget(self.timer_lbl)
        top.add_widget(self.hearts_lbl)
        root.add_widget(top)

        self.sv = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10), padding=[0, 0, 0, dp(14)])
        self.col.bind(minimum_height=self.col.setter("height"))
        self.sv.add_widget(self.col)
        root.add_widget(self.sv)
        self.main_btn = GameButton(text="VÉRIFIER", bold=True, font_size=fs(17), size_hint_y=None,
                                   height=dp(56) + dp(5), bg=GREEN, disabled=True)
        self.main_btn.bind(on_release=lambda *_: self.on_main())
        root.add_widget(self.main_btn)
        self.add_widget(root)
        self.show_question()

    def _set_hearts(self):
        self.hearts_lbl.text = hearts_markup(self.hearts)

    def _countdown(self, _dt):
        if self.checked:
            return False
        self.remaining -= 1
        self._set_timer()
        if self.remaining <= 0:
            self.timeout_question()
            return False
        return True

    def _set_timer(self):
        col = "ee5a55" if self.remaining <= 5 else GOLDHEX
        self.timer_lbl.text = f"[color={col}]{icm('clock')} {self.remaining}[/color]"

    def set_btn(self, text, bg, fg=CREAM, enabled=True):
        self.main_btn.text = text
        self.main_btn.bg = bg
        self.main_btn.color = fg
        self.main_btn.disabled = not enabled

    def _extras(self, q):
        body = ""
        if q.get("source_fr"):
            body += f"\n\n[b]Extrait en français :[/b]\n{rich(q['source_fr'])}"
        if q.get("source_phonetic"):
            body += f"\n\n[b]Phonétique :[/b]\n{rich(q['source_phonetic'])}"
        body += f"\n\n[i][color=ffc857]Référence : {rich(q['src'])}[/color][/i]"
        return body

    def _feedback(self, head, color_hex, q, bg, with_good=False):
        good = rich(q["shuffled"][q["correct"]])
        body = f"[b][color={color_hex}]{head}[/color][/b]\n"
        if with_good:
            body += f"\nBonne réponse : [b]{good}[/b]\n"
        body += f"\n{rich(q['expl'])}{self._extras(q)}"
        fb = flow_label(body, pad=dp(16), cls=RoundLabel, markup=True, color=CREAM, font_size=fs(14), bg=bg,
                        radius=dp(20), border=(1, 1, 1, 0.14))
        fb.opacity = 0
        self.col.add_widget(fb)
        Animation(opacity=1, d=0.25).start(fb)
        if q.get("ex"):
            ex = RoundLabel(text=shape_arabic(q["ex"]), font_name="ar", font_size=sp(40), color=INK, bg=PAPER,
                            size_hint_y=None, height=dp(78), radius=dp(18))
            self.col.add_widget(ex)
        Clock.schedule_once(lambda dt: Animation(scroll_y=0, d=0.35, t="out_quad").start(self.sv), 0.25)

    def timeout_question(self):
        if self.checked:
            return
        self.checked = True
        q = self.qs[self.qi]
        self.hearts -= 1
        self.mistakes += 1
        self.errors[q["id"]] = "Temps écoulé"
        self.app.progress["mistakes"][q["id"]] = {"wrong": "Temps écoulé"}
        self.app.save_progress()
        self.opts[q["correct"]].bg = hx("#bff0cf")
        self.opts[q["correct"]].border = GREEN
        self._set_hearts()
        self._feedback(f"{icm('hourglass')}  Temps écoulé !", "ff8a85", q, hx("#5a2424"), with_good=True)
        self.set_btn("CONTINUER", RED)

    def show_question(self):
        q = self.qs[self.qi]
        self.sel = None
        self.checked = False
        self.timer_lbl.text = ""
        self.col.clear_widgets()
        self._set_hearts()
        color = hx(self.ch["color"])
        kind = self.lesson.get("kind")
        tag = (self.ch["title"].upper() if self.review else
               f"{self.ch['title'].upper()} · {'ÉVALUATION' if kind == 'eval' else 'NIVEAU ' + str(self.lesson['part'])}")
        self.col.add_widget(flow_label(f"{escape_markup(tag)}   ({self.qi + 1}/{len(self.qs)})", markup=True,
                                       color=lighten(color, 0.25), bold=True, font_size=fs(11)))
        if q.get("big"):
            holder = FloatLayout(size_hint_y=None, height=dp(170))
            holder.add_widget(RoundLabel(text=q["big"], font_name="ar", font_size=sp(110), color=INK, bg=PAPER,
                                         radius=dp(24), size_hint=(1, 1), pos_hint={"x": 0, "y": 0}))
            if q.get("audio"):
                snd = GameButton(text=icm("volume"), markup=True, circle=True, bg=GOLD, color=INK, font_size=sp(22),
                                 size_hint=(None, None), size=(dp(54), dp(60)), depth=dp(5),
                                 pos_hint={"right": 0.97, "top": 0.95})
                snd.bind(on_release=lambda *_: self.app.play_letter(arabic_data.BY_ID[q["audio"]]))
                holder.add_widget(snd)
            self.col.add_widget(holder)
        favs = self.app.progress.setdefault("favorites", [])
        is_fav = q["id"] in favs
        qrow = BoxLayout(size_hint_y=None, spacing=dp(8))
        qlabel = flow_label(rich(q["q"]), pad=dp(16), cls=RoundLabel, markup=True, color=INK, bg=PAPER, bold=True,
                            font_size=fs(18), radius=dp(20))
        qrow.add_widget(qlabel)
        qlabel.bind(height=lambda i, h: setattr(qrow, "height", h))
        qrow.height = qlabel.height
        anchor = AnchorLayout(anchor_y="top", size_hint_x=None, width=dp(50))
        self.favorite_btn = GameButton(text=icm("star"), markup=True, bg=GOLD if is_fav else hx("#7a625a"),
                                       color=INK if is_fav else CREAM, size_hint=(None, None),
                                       size=(dp(48), dp(48) + dp(4)), depth=dp(4), radius=dp(14), font_size=sp(19))
        self.favorite_btn.bind(on_release=lambda *_: self.toggle_favorite(q["id"]))
        anchor.add_widget(self.favorite_btn)
        qrow.add_widget(anchor)
        self.col.add_widget(qrow)
        self.opts = []
        for i, opt in enumerate(q["shuffled"]):
            b = GameButton(text=rich(opt), markup=True, bg=PAPER, color=INK, bold=False, halign="left",
                           font_size=fs(15), radius=dp(18), depth=dp(5), size_hint_y=None, auto_height=True,
                           min_h=dp(58) + dp(5), pad=dp(16))
            b.height = dp(58) + dp(5)
            b.bind(on_release=lambda inst, k=i: self.select(k))
            self.col.add_widget(b)
            self.opts.append(b)
        self.set_btn("VÉRIFIER", GREEN, enabled=False)
        Animation(value=self.qi / len(self.qs), d=0.3, t="out_quad").start(self.bar)
        self.sv.scroll_y = 1

    def toggle_favorite(self, qid):
        favs = self.app.progress.setdefault("favorites", [])
        if qid in favs:
            favs.remove(qid)
            self.favorite_btn.bg, self.favorite_btn.color = hx("#7a625a"), CREAM
        else:
            favs.append(qid)
            self.favorite_btn.bg, self.favorite_btn.color = GOLD, INK
        self.app.save_progress()

    def select(self, i):
        if self.checked:
            return
        self.sel = i
        for k, b in enumerate(self.opts):
            b.bg = hx("#ffe3a6") if k == i else PAPER
            b.border = GOLD_D if k == i else (1, 1, 1, 0)
        self.set_btn("VÉRIFIER", GREEN, enabled=True)

    def on_main(self):
        if not self.checked:
            self.check()
        else:
            self.next_step()

    def check(self):
        if self.sel is None:
            return
        q = self.qs[self.qi]
        self.checked = True
        if getattr(self, "_timer_event", None):
            self._timer_event.cancel()
        ok = self.sel == q["correct"]
        mistakes = self.app.progress["mistakes"]
        for k, b in enumerate(self.opts):
            if k == q["correct"]:
                b.bg, b.border = hx("#bff0cf"), GREEN
            elif k == self.sel:
                b.bg, b.border = hx("#f7c2bd"), RED
            else:
                b.bg, b.border = hx("#d9c9b0"), (1, 1, 1, 0)
        if ok:
            if self.review:
                mistakes.pop(q["id"], None)
            self._feedback(f"{icm('circlecheck')}  Bonne réponse !", "6fe39b", q, hx("#1c4a30"))
            self.set_btn("CONTINUER", GREEN)
        else:
            self.hearts -= 1
            self.mistakes += 1
            chosen = q["shuffled"][self.sel]
            self.errors[q["id"]] = chosen
            mistakes[q["id"]] = {"wrong": chosen}
            self._set_hearts()
            self._feedback(f"{icm('circlex')}  Mauvaise réponse", "ff8a85", q, hx("#5a2424"), with_good=True)
            self.set_btn("CONTINUER", RED)
        self.app.save_progress()
        Animation(value=(self.qi + 1) / len(self.qs), d=0.3, t="out_quad").start(self.bar)

    def next_step(self):
        if getattr(self, "_timer_event", None):
            self._timer_event.cancel()
        if self.hearts <= 0:
            self.app.show_fail(self.lesson, self.errors)
        elif self.qi + 1 >= len(self.qs):
            self.app.finish_lesson(self.lesson, self.mistakes, len(self.qs), self.errors)
        else:
            self.qi += 1
            self.show_question()


# ----------------------------------------------------------------------------
#  LEÇON D'ARABE (cartes à parcourir avant l'exercice)
# ----------------------------------------------------------------------------
class LearnScreen(Screen):
    LABELS = ["Seule", "Début", "Milieu", "Fin"]

    def load(self, app, lesson):
        self.app, self.lesson, self.idx = app, lesson, 0
        self.letters = lesson["letters"]
        self.clear_widgets()
        root = BoxLayout(orientation="vertical", padding=[dp(14), dp(10), dp(14), dp(12)], spacing=dp(10))
        top = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(10))
        close = GameButton(text=icm("xmark"), markup=True, bg=hx("#5a3a2e"), size_hint=(None, None),
                           size=(dp(44), dp(44) + dp(4)), depth=dp(4), radius=dp(14), font_size=fs(17))
        close.bind(on_release=lambda *_: app.go_arabic())
        self.bar = Bar(size_hint_y=None, height=dp(16), pos_hint={"center_y": 0.5}, fill=hx(lesson["chapter"]["color"]))
        top.add_widget(close)
        top.add_widget(self.bar)
        root.add_widget(top)
        self.sv = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10), padding=[0, 0, 0, dp(14)])
        self.col.bind(minimum_height=self.col.setter("height"))
        self.sv.add_widget(self.col)
        root.add_widget(self.sv)
        self.btn = GameButton(text="SUIVANT", font_size=fs(17), size_hint_y=None, height=dp(56) + dp(5), bg=GREEN)
        self.btn.bind(on_release=lambda *_: self.next())
        root.add_widget(self.btn)
        self.add_widget(root)
        self.show()

    def show(self):
        L = self.letters[self.idx]
        self.col.clear_widgets()
        n = len(self.letters)
        Animation(value=(self.idx + 1) / (n + 1), d=0.3).start(self.bar)
        self.col.add_widget(flow_label(f"LEÇON · LETTRE {self.idx + 1}/{n}", color=GOLD, bold=True, font_size=fs(11)))
        holder = FloatLayout(size_hint_y=None, height=dp(190))
        holder.add_widget(RoundLabel(text=L["ch"], font_name="ar", font_size=sp(124), color=INK, bg=PAPER,
                                     radius=dp(26), size_hint=(1, 1), pos_hint={"x": 0, "y": 0}))
        snd = GameButton(text=icm("volume"), markup=True, circle=True, bg=GOLD, color=INK, font_size=sp(24),
                         size_hint=(None, None), size=(dp(58), dp(64)), depth=dp(5), pos_hint={"right": 0.96, "top": 0.94})
        snd.bind(on_release=lambda *_: self.app.play_letter(L))
        holder.add_widget(snd)
        self.col.add_widget(holder)
        head = (f"[b][size={int(fs(24))}]{escape_markup(L['name'])}[/size][/b]   "
                f"[font=ar][size={int(fs(26))}]{escape_markup(shape_arabic(L['name_ar']))}[/size][/font]\n"
                f"[color=ffc857]Phonétique :[/color] {rich(L['phon'])}\n\n{rich(L['tip'])}")
        self.col.add_widget(flow_label(head, pad=dp(16), cls=RoundLabel, markup=True, color=CREAM, bg=CARD,
                                       font_size=fs(14), radius=dp(20), border=(1, 1, 1, 0.12)))
        forms = GridLayout(cols=4, spacing=dp(8), size_hint_y=None, height=dp(96))
        for lab, glyph in zip(self.LABELS, L["forms"]):
            cell = BoxLayout(orientation="vertical", spacing=dp(2))
            cell.add_widget(RoundLabel(text=glyph, font_name="ar", font_size=sp(40), color=INK, bg=PAPER, radius=dp(14)))
            cell.add_widget(Label(text=lab, color=MUTED, font_size=fs(11), size_hint_y=None, height=dp(18)))
            forms.add_widget(cell)
        self.col.add_widget(forms)
        if not L["joins"]:
            self.col.add_widget(flow_label("Cette lettre ne se lie pas à la lettre qui la suit.", color=MUTED,
                                           font_size=fs(12), halign="center"))
        ex = (f"[color=ffc857]EXEMPLE[/color]\n[font=ar][size={int(fs(36))}]{escape_markup(shape_arabic(L['ex']))}[/size][/font]\n"
              f"[b]{escape_markup(L['ex_tr'])}[/b] : {escape_markup(L['ex_fr'])}")
        self.col.add_widget(flow_label(ex, pad=dp(14), cls=RoundLabel, markup=True, color=CREAM, bg=CARD,
                                       font_size=fs(14), radius=dp(20), halign="center", border=(1, 1, 1, 0.12)))
        role = f"[color=ffc857]{icm('book')}  À QUOI ÇA SERT DANS UNE PHRASE ?[/color]\n\n{rich(L['role'])}"
        self.col.add_widget(flow_label(role, pad=dp(16), cls=RoundLabel, markup=True, color=CREAM, bg=hx("#5a3a2e"),
                                       font_size=fs(14), radius=dp(20), border=(1, 0.78, 0.34, 0.4)))
        self.btn.text = "COMMENCER L'EXERCICE" if self.idx == n - 1 else "SUIVANT"
        self.sv.scroll_y = 1

    def next(self):
        if self.idx + 1 >= len(self.letters):
            self.app.start_lesson(self.lesson)
        else:
            self.idx += 1
            self.show()


# ----------------------------------------------------------------------------
#  JEU : HALAL / HARAM / MAKROUH / MUBAH  (façon « tu préfères »)
# ----------------------------------------------------------------------------
STATUS_STYLE = {
    "halal": ("check", hx("#3fbf74")),
    "haram": ("xmark", hx("#ee5a55")),
    "makrouh": ("warn", hx("#f2993d")),
    "mubah": ("scale", hx("#4aa3df")),
}


class StatusScreen(Screen):
    def load(self, app):
        self.app = app
        self.qs = status_data.draw_round(10)
        self.i, self.score, self.combo, self.errors, self.answered = 0, 0, 0, {}, False
        self.clear_widgets()
        root = BoxLayout(orientation="vertical", padding=[dp(14), dp(10), dp(14), dp(12)], spacing=dp(10))
        top = BoxLayout(size_hint_y=None, height=dp(46), spacing=dp(10))
        close = GameButton(text=icm("xmark"), markup=True, bg=hx("#5a3a2e"), size_hint=(None, None),
                           size=(dp(44), dp(44) + dp(4)), depth=dp(4), radius=dp(14), font_size=fs(17))
        close.bind(on_release=lambda *_: app.open_tab("games"))
        self.bar = Bar(size_hint_y=None, height=dp(16), pos_hint={"center_y": 0.5}, fill=hx("#f2993d"))
        self.score_lbl = Label(text="", markup=True, color=GOLD, bold=True, font_size=fs(14), size_hint=(None, 1), width=dp(70))
        top.add_widget(close)
        top.add_widget(self.bar)
        top.add_widget(self.score_lbl)
        root.add_widget(top)
        root.add_widget(Label(text="QUEL EST LE STATUT DE CET ACTE ?", color=hx("#ffe2a8"), bold=True,
                              font_size=fs(12), size_hint_y=None, height=dp(20)))
        self.card = RoundLabel(text="", markup=True, color=INK, bg=PAPER, bold=True, font_size=fs(22), radius=dp(26),
                               halign="center", valign="middle", size_hint_y=None, height=dp(190), padding=[dp(18), dp(10)])
        self.card.bind(size=lambda i, s: setattr(i, "text_size", (s[0] - dp(36), s[1])))
        root.add_widget(self.card)
        self.fsv = ScrollView(do_scroll_x=False, bar_width=dp(3))
        self.fcol = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(8))
        self.fcol.bind(minimum_height=self.fcol.setter("height"))
        self.fsv.add_widget(self.fcol)
        root.add_widget(self.fsv)
        grid = GridLayout(cols=2, spacing=dp(10), size_hint_y=None, height=dp(2 * 92 + 10))
        self.btns = {}
        for key in status_data.ORDER:
            icon, color = STATUS_STYLE[key]
            b = GameButton(text=(f"{icm(icon, None, sp(24))}\n[b]{status_data.STATUS[key].upper()}[/b]\n"
                                 f"[size={int(sp(10))}]{status_data.HINTS[key]}[/size]"),
                           markup=True, bg=color, color=CREAM, font_size=fs(15), radius=dp(20), depth=dp(6))
            b.bind(on_release=lambda inst, k=key: self.answer(k))
            self.btns[key] = b
            grid.add_widget(b)
        root.add_widget(grid)
        self.next_btn = GameButton(text="SUIVANT", font_size=fs(16), size_hint_y=None, height=0, bg=GREEN)
        self.next_btn.opacity = 0
        self.next_btn.bind(on_release=lambda *_: self.next())
        root.add_widget(self.next_btn)
        self.add_widget(root)
        self.show()

    def show(self):
        q = self.qs[self.i]
        self.answered = False
        self.card.text = f"[b]{rich(q['status_text'])}[/b]"
        self.fcol.clear_widgets()
        self.score_lbl.text = f"{icm('check')} {self.score}"
        Animation(value=self.i / len(self.qs), d=0.3).start(self.bar)
        for key, b in self.btns.items():
            b.bg = STATUS_STYLE[key][1]
            b.border = (1, 1, 1, 0)
            b.opacity = 1
        self.next_btn.height, self.next_btn.opacity = 0, 0
        self.card.opacity = 0
        Animation(opacity=1, d=0.2).start(self.card)

    def answer(self, key):
        if self.answered:
            return
        self.answered = True
        q = self.qs[self.i]
        ok = key == q["status_key"]
        for k, b in self.btns.items():
            if k == q["status_key"]:
                b.border = (1, 1, 1, 0.95)
            elif k == key:
                b.bg = shade(b.bg, 0.55)
            else:
                b.opacity = 0.45
        if ok:
            self.score += 1
            self.combo += 1
            head = f"[b][color=6fe39b]{icm('circlecheck')}  Bravo ! C'est {status_data.STATUS[q['status_key']].upper()}[/color][/b]"
            bg = hx("#1c4a30")
        else:
            self.combo = 0
            self.errors[q["id"]] = status_data.STATUS[key]
            self.app.progress["mistakes"][q["id"]] = {"wrong": status_data.STATUS[key]}
            head = f"[b][color=ff8a85]{icm('circlex')}  C'était {status_data.STATUS[q['status_key']].upper()}[/color][/b]"
            bg = hx("#5a2424")
        self.score_lbl.text = f"{icm('check')} {self.score}"
        body = f"{head}\n\n{rich(q['expl'])}\n\n[i][color=ffc857]Source : {rich(q['src'])}[/color][/i]"
        fb = flow_label(body, pad=dp(14), cls=RoundLabel, markup=True, color=CREAM, bg=bg, font_size=fs(13),
                        radius=dp(18), border=(1, 1, 1, 0.14))
        self.fcol.add_widget(fb)
        last = self.i + 1 >= len(self.qs)
        self.next_btn.text = "VOIR MON SCORE" if last else "SUIVANT"
        self.next_btn.bg = GREEN if ok else RED
        self.next_btn.height, self.next_btn.opacity = dp(56) + dp(5), 1
        self.app.save_progress()

    def next(self):
        if not self.answered:
            return
        if self.i + 1 >= len(self.qs):
            self.app.finish_status(self.score, len(self.qs), self.errors)
        else:
            self.i += 1
            self.show()


# ----------------------------------------------------------------------------
#  RÉSULTAT, ERREURS
# ----------------------------------------------------------------------------
class ResultScreen(Screen):
    def _stars(self, n, size=56):
        row = BoxLayout(size_hint_y=None, height=dp(78), spacing=dp(10))
        row.add_widget(Widget())
        for i in range(3):
            lit = i < n
            l = Label(text=ic("star"), font_name="fa", font_size=sp(2), color=GOLD if lit else hx("#6b4a3e"),
                      size_hint=(None, 1), width=dp(66))
            Clock.schedule_once(lambda dt, w=l: Animation(font_size=sp(size), d=0.45, t="out_back").start(w), 0.25 * (i + 1))
            row.add_widget(l)
        row.add_widget(Widget())
        return row

    def _stat(self, text, bg):
        return RoundLabel(text=text, markup=True, bg=bg, color=CREAM, bold=True, font_size=fs(15), radius=dp(18),
                          size_hint_y=None, height=dp(58), border=(1, 1, 1, 0.2))

    def load_success(self, app, lesson, stars, correct, total, gained, errors, title=None):
        self.clear_widgets()
        review = bool(lesson.get("review"))
        box = BoxLayout(orientation="vertical", padding=[dp(22), dp(18), dp(22), dp(18)], spacing=dp(12))
        box.add_widget(Widget())
        box.add_widget(flow_label(title or ("Révision terminée !" if review else ("Évaluation réussie !" if lesson.get("kind") == "eval" else "Niveau terminé !")), color=GOLD,
                                  bold=True, font_size=fs(30), halign="center"))
        box.add_widget(self._stars(stars))
        stats = BoxLayout(size_hint_y=None, height=dp(58), spacing=dp(10))
        stats.add_widget(self._stat(f"{icm('circlecheck')}  {correct}/{total}", hx("#1c4a30")))
        stats.add_widget(self._stat(f"{icm('gem', '7fd9ff')}  +{gained} XP", hx("#3d2a5a")))
        box.add_widget(stats)
        box.add_widget(Widget())
        if errors:
            b = big_button(f"VOIR MES ERREURS ({len(errors)})", hx("#5a3a2e"), CREAM, h=52)
            b.bind(on_release=lambda *_: app.show_errors(list(errors.items()), "Erreurs de ce niveau", "result"))
            box.add_widget(b)
        again = big_button("REJOUER", hx("#5a3a2e"), CREAM, h=52)
        again.bind(on_release=lambda *_: app.replay(lesson))
        box.add_widget(again)
        go = big_button("CONTINUER", GREEN)
        go.bind(on_release=lambda *_: app.go_back_from_result(lesson))
        box.add_widget(go)
        self.add_widget(box)

    def load_fail(self, app, lesson, errors):
        self.clear_widgets()
        box = BoxLayout(orientation="vertical", padding=[dp(22), dp(18), dp(22), dp(18)], spacing=dp(12))
        box.add_widget(Widget())
        box.add_widget(Label(text=ic("heart"), font_name="fa", font_size=sp(64), color=hx("#6b4a3e"), size_hint_y=None, height=dp(80)))
        box.add_widget(flow_label("Plus de vies !", color=RED, bold=True, font_size=fs(30), halign="center"))
        box.add_widget(flow_label("Regarde tes erreurs pour comprendre, puis réessaie.", color=MUTED,
                                  font_size=fs(15), halign="center"))
        box.add_widget(Widget())
        if errors:
            b = big_button(f"VOIR MES ERREURS ({len(errors)})", hx("#5a3a2e"), CREAM, h=52)
            b.bind(on_release=lambda *_: app.show_errors(list(errors.items()), "Erreurs de ce niveau", "result"))
            box.add_widget(b)
        retry = big_button("RÉESSAYER", GREEN)
        retry.bind(on_release=lambda *_: app.replay(lesson))
        back = big_button("Retour au parcours", hx("#5a3a2e"), CREAM, h=48)
        back.bind(on_release=lambda *_: app.go_back_from_result(lesson))
        box.add_widget(retry)
        box.add_widget(back)
        self.add_widget(box)


class IntroScreen(Screen):
    PAGES = [
        ("mosque", "#ffc857", "Bienvenue sur Nour",
         "Apprends l'islam pas à pas, comme dans un jeu : de courtes questions, des explications et des sources."),
        ("route", "#3fbf74", "Comment ça marche ?",
         "Chaque chapitre est un petit chemin de niveaux. Touche un niveau pour voir son programme, puis réponds aux questions. "
         "Tu as 3 cœurs par niveau, et aucune limite de temps : prends ton temps pour lire."),
        ("star", "#f2993d", "Étoiles et évaluation",
         "Moins tu fais d'erreurs, plus tu gagnes d'étoiles et d'XP. À la fin de chaque chapitre, "
         "une évaluation reprend tout ce que tu as vu : réussis-la pour débloquer la suite."),
        ("kaaba", "#4aa3df", "Par où commencer ?",
         "On commence par la vie du Prophète [font=ar]ﷺ[/font], de sa naissance à son décès : 8 chapitres. "
         "Ensuite se débloquent les prophètes, puis les califes et l'histoire de l'islam. "
         "Tes erreurs vont dans « Réviser » ; le jeu halal / haram et l'arabe sont dans l'onglet Jeux."),
    ]

    def load(self, app):
        self.app, self.idx = app, 0
        self.show()

    def show(self):
        app = self.app
        self.clear_widgets()
        icon, color, title, text = self.PAGES[self.idx]
        last = self.idx == len(self.PAGES) - 1
        root = BoxLayout(orientation="vertical", padding=[dp(24), dp(20), dp(24), dp(20)], spacing=dp(14))
        skip = GameButton(text="Passer", bg=TRANSPARENT, depth=0, color=MUTED, bold=False, size_hint=(None, None),
                          size=(dp(90), dp(34)), pos_hint={"right": 1}, font_size=fs(13))
        skip.bind(on_release=lambda *_: app.end_intro())
        top = BoxLayout(size_hint_y=None, height=dp(34))
        top.add_widget(Widget())
        top.add_widget(skip)
        root.add_widget(top)
        root.add_widget(Widget())
        disc = GameButton(text=icm(icon), markup=True, circle=True, bg=hx(color), font_size=sp(44),
                          size_hint=(None, None), size=(dp(110), dp(118)), depth=dp(8))
        holder = AnchorLayout(size_hint_y=None, height=dp(130))
        holder.add_widget(disc)
        root.add_widget(holder)
        root.add_widget(flow_label(f"[b]{title}[/b]", markup=True, color=GOLD, font_size=fs(26), halign="center"))
        card = flow_label(text, pad=dp(16), cls=RoundLabel, markup=True, color=CREAM, bg=(0.1, 0.04, 0.05, 0.78),
                          font_size=fs(15), radius=dp(22), halign="center", border=(1, 0.78, 0.34, 0.35))
        root.add_widget(card)
        root.add_widget(Widget())
        dots = BoxLayout(size_hint_y=None, height=dp(14), spacing=dp(8))
        dots.add_widget(Widget())
        for i in range(len(self.PAGES)):
            dots.add_widget(RoundLabel(bg=GOLD if i == self.idx else (1, 1, 1, 0.3), radius=dp(5),
                                       size_hint=(None, None), size=(dp(26 if i == self.idx else 10), dp(10))))
        dots.add_widget(Widget())
        root.add_widget(dots)
        nxt = big_button("C'EST PARTI !" if last else "SUIVANT", GREEN, h=56)
        nxt.bind(on_release=lambda *_: self.next())
        root.add_widget(nxt)
        self.add_widget(root)

    def next(self):
        if self.idx + 1 >= len(self.PAGES):
            self.app.end_intro()
        else:
            self.idx += 1
            self.show()


class ErrorsScreen(Screen):
    def load(self, app, items, title, back):
        self.clear_widgets()
        root = BoxLayout(orientation="vertical", padding=[dp(14), dp(10), dp(14), dp(12)], spacing=dp(10))
        top = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(12))
        b = GameButton(text=icm("left"), markup=True, bg=hx("#5a3a2e"), size_hint=(None, None),
                       size=(dp(44), dp(44) + dp(4)), depth=dp(4), radius=dp(14), font_size=fs(17))
        b.bind(on_release=lambda *_: app.leave_errors())
        top.add_widget(b)
        top.add_widget(fixed_label(title, color=GOLD, bold=True, font_size=fs(20)))
        root.add_widget(top)
        valid = [(qid, wrong) for qid, wrong in items if qid in QMAP]
        if not valid:
            root.add_widget(Label(text="Aucune erreur à afficher. Bravo !", color=GREEN, font_size=fs(17)))
        else:
            sv = ScrollView(do_scroll_x=False, bar_width=dp(3))
            col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(10), padding=[0, 0, 0, dp(16)])
            col.bind(minimum_height=col.setter("height"))
            for qid, wrong in valid:
                q = QMAP[qid]
                txt = (f"[size={int(fs(11))}][color=d9c0a4]{rich(q['chapter_title'].upper())}[/color][/size]\n"
                       f"[b]{rich(q['q'])}[/b]\n\n"
                       f"[color=ff8a85]Ta réponse : {rich(wrong)}[/color]\n"
                       f"[color=6fe39b]Bonne réponse : {rich(q['opts'][0])}[/color]\n\n"
                       f"{rich(q['expl'])}\n\n"
                       f"[i][color=ffc857]Source : {rich(q['src'])}[/color][/i]")
                col.add_widget(flow_label(txt, pad=dp(16), cls=RoundLabel, markup=True, color=CREAM, font_size=fs(14),
                                          bg=CARD, radius=dp(20), border=(1, 1, 1, 0.12)))
            sv.add_widget(col)
            root.add_widget(sv)
            rev = big_button("RÉVISER CES ERREURS", GREEN)
            rev.bind(on_release=lambda *_: app.start_review([qid for qid, _ in valid]))
            root.add_widget(rev)
        self.add_widget(root)


# ----------------------------------------------------------------------------
#  ÉCRANS DES RUBRIQUES
# ----------------------------------------------------------------------------
class PrayerBar(BoxLayout):
    def __init__(self, app, **kw):
        super().__init__(orientation="vertical", size_hint_y=None, height=dp(112), padding=dp(12), spacing=dp(6), **kw)
        self.app = app
        with self.canvas.before:
            Color(*CARD)
            self._r = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(20)])
            Color(1, 1, 1, 0.12)
            self._l = Line(rounded_rectangle=(0, 0, 1, 1, dp(20)), width=dp(1.2))
        self.bind(pos=self._u, size=self._u)
        top = BoxLayout(size_hint_y=None, height=dp(28))
        self.city = GameButton(text="", color=MUTED, font_size=fs(13), halign="left", bg=TRANSPARENT, depth=0, bold=False)
        self.city.bind(on_release=lambda *_: app.ask_city())
        self.next = fixed_label("", halign="right", color=GOLD, bold=True, font_size=fs(13))
        top.add_widget(self.city)
        top.add_widget(self.next)
        self.add_widget(top)
        row = BoxLayout()
        self.cells = {}
        for key, label in PRAYERS:
            col = BoxLayout(orientation="vertical")
            n = Label(text=label, color=MUTED, font_size=fs(11))
            t = Label(text="--:--", color=TEXT, bold=True, font_size=fs(15))
            col.add_widget(n)
            col.add_widget(t)
            row.add_widget(col)
            self.cells[key] = (n, t)
        self.add_widget(row)

    def _u(self, *a):
        self._r.pos, self._r.size = self.pos, self.size
        self._l.rounded_rectangle = (self.x, self.y, self.width, self.height, dp(20))

    def refresh(self):
        app = self.app
        t = app.prayer.get("timings")
        city = app.prayer.get("city")
        if app.prayer_status == "loading" and not t:
            self.city.text = "Localisation..."
        elif city:
            self.city.text = f"{city}  (modifier)"
        else:
            self.city.text = "Choisir une ville  (modifier)"
        nxt = app.next_prayer()
        for key, (n, tl) in self.cells.items():
            tl.text = t[key] if t else "--:--"
            is_next = bool(nxt and nxt[0] == key)
            tl.color = GOLD if is_next else TEXT
            n.color = GOLD if is_next else MUTED
        if nxt:
            delta = max(0, int((nxt[1] - datetime.datetime.now()).total_seconds()))
            h, rem = divmod(delta, 3600)
            m, s = divmod(rem, 60)
            self.next.text = f"{PRAYER_FR[nxt[0]]} dans " + (f"{h}h{m:02d}" if h else f"{m} min {s:02d}s")
        else:
            self.next.text = "Hors ligne" if app.prayer_status == "error" else ""


class TabScreen(Screen):
    """Écran de rubrique reconstruit à chaque ouverture pour afficher les données à jour."""

    def __init__(self, **kwargs):
        super().__init__(**kwargs)
        self.app = None

    def show(self, app):
        self.app = app
        self.clear_widgets()
        root = BoxLayout(orientation="vertical", padding=[dp(14), dp(12), dp(14), dp(8)], spacing=dp(10))
        self.content = BoxLayout(orientation="vertical", spacing=dp(10), size_hint_y=None, padding=[0, 0, 0, dp(16)])
        self.content.bind(minimum_height=self.content.setter("height"))
        scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        scroll.add_widget(self.content)
        root.add_widget(scroll)
        self.add_widget(root)
        self.app.sm.current = self.name
        return self.content

    def heading(self, text, subtitle=""):
        self.content.add_widget(flow_label(text, color=GOLD, bold=True, font_size=fs(26)))
        if subtitle:
            self.content.add_widget(flow_label(subtitle, color=MUTED, font_size=fs(13)))


# ----------------------------------------------------------------------------
#  APPLICATION
# ----------------------------------------------------------------------------
class NourApp(App):
    title = "Nour"

    def build(self):
        Window.clearcolor = hx("#2a1714")
        Window.softinput_mode = "pan"
        self.progress = self.load_progress()
        today = datetime.date.today().strftime("%d-%m-%Y")
        cached = self.progress.get("prayer")
        if cached and cached.get("date") == today:
            self.prayer, self.prayer_status = cached, "ok"
        else:
            self.prayer = {"city": (cached or {}).get("city"), "date": None, "timings": None}
            self.prayer_status = "loading"
        self._fetching = False
        self._last_try = 0
        self.errors_back = "home"
        self.last_review_ids = []
        self.progress.setdefault("prayer_log", {})
        self.progress.setdefault("habits", {})
        self.progress.setdefault("favorites", [])
        self.progress.setdefault("quran_cache", {})
        self.progress.setdefault("dhikr_count", {})
        self.progress.setdefault("xp_log", {})
        self.progress.setdefault("status_best", 0)
        self.progress.setdefault("settings", {"theme": "dark", "large_text": False, "daily_reminder": True})

        # Fond plein écran + colonne « téléphone » centrée (sur PC, le fond occupe toute la fenêtre)
        self.root_layout = FloatLayout()
        self.bg = Background(size_hint=(1, 1))
        self.root_layout.add_widget(self.bg)
        self.column = BoxLayout(orientation="vertical", size_hint=(None, 1), pos_hint={"center_x": 0.5})
        with self.column.canvas.before:
            Color(0.08, 0.03, 0.04, 0.30)
            self._shade = Rectangle(pos=self.column.pos, size=self.column.size)
        self.column.bind(pos=lambda *_: setattr(self._shade, "pos", self.column.pos),
                         size=lambda *_: setattr(self._shade, "size", self.column.size))
        self.root_layout.add_widget(self.column)

        self.sm = ScreenManager(transition=FadeTransition(duration=0.14))
        self.home = MapScreen(name="home")
        self.arabic_map = MapScreen(name="arabic")
        self.intro = IntroScreen(name="intro")
        self.hub = HubScreen(name="games")
        self.quiz = QuizScreen(name="quiz")
        self.learn = LearnScreen(name="learn")
        self.status = StatusScreen(name="status")
        self.result = ResultScreen(name="result")
        self.errors_screen = ErrorsScreen(name="errors")
        self.tabs = {name: TabScreen(name=name) for name in ("prayers", "quran", "revisions", "profile", "settings", "timeline")}
        for screen in (self.home, self.arabic_map, self.intro, self.hub, self.quiz, self.learn, self.status, self.result,
                       self.errors_screen, *self.tabs.values()):
            self.sm.add_widget(screen)
        self.sm.bind(current=self._on_screen)
        self.home.build(self)
        self.column.add_widget(self.sm)

        self.nav = BoxLayout(size_hint_y=None, height=dp(66), padding=[dp(6), dp(4), dp(6), dp(6)], spacing=dp(4))
        with self.nav.canvas.before:
            Color(0.10, 0.04, 0.05, 0.94)
            self._nav_bg = Rectangle(pos=self.nav.pos, size=self.nav.size)
            Color(1, 0.78, 0.34, 0.30)
            self._nav_line = Rectangle(pos=self.nav.pos, size=(self.nav.width, dp(1)))
        self.nav.bind(pos=self._upd_nav, size=self._upd_nav)
        self.nav_buttons = {}
        items = [("prayers", "mosque", "Prières"), ("quran", "bookopen", "Coran"), ("play", "route", "Parcours"),
                 ("games", "gamepad", "Jeux"), ("profile", "user", "Profil")]
        for key, icon, label in items:
            btn = GameButton(text=self._nav_text(icon, label), markup=True, bg=TRANSPARENT, depth=0, color=MUTED,
                             bold=True, font_size=fs(10), radius=dp(14), pad=dp(2))
            btn.bind(on_release=lambda _b, k=key: self.open_tab(k))
            self.nav.add_widget(btn)
            self.nav_buttons[key] = (btn, icon, label)
        self.column.add_widget(self.nav)
        Window.bind(size=self._resize)
        Window.bind(on_keyboard=self.on_key)
        Clock.schedule_interval(self.tick, 1)
        self._resize()
        self.start_prayer()
        self.open_tab("play")  # on arrive directement sur les quiz islamiques
        if not self.progress.get("onboarded"):
            Clock.schedule_once(lambda dt: self.show_intro(), 0.2)
        return self.root_layout

    # ---------------------------------------------------------- mise en page
    def _nav_text(self, icon, label):
        return f"{icm(icon, None, sp(21))}\n[size={int(sp(10))}]{label}[/size]"

    def _upd_nav(self, *a):
        self._nav_bg.pos, self._nav_bg.size = self.nav.pos, self.nav.size
        self._nav_line.pos = (self.nav.x, self.nav.top)
        self._nav_line.size = (self.nav.width, dp(1))

    def _resize(self, *_):
        self.column.width = min(Window.width, MAX_W)
        self.bg._upd()

    def _on_screen(self, _sm, name):
        self.bg.set_image("mecca" if name in ("home", "arabic", "games", "intro") else "pattern")

    def set_nav(self, visible):
        self.nav.height = dp(66) if visible else 0
        self.nav.opacity = 1 if visible else 0
        self.nav.disabled = not visible

    def open_tab(self, key):
        self.set_nav(True)
        if key == "play":
            self.home.build(self)
            self.sm.current = "home"
        elif key == "games":
            self.hub.build(self)
            self.sm.current = "games"
        elif key == "prayers":
            self.show_prayers()
        elif key == "quran":
            self.show_quran()
        elif key == "revisions":
            self.show_revisions()
        elif key == "profile":
            self.show_profile()
        elif key == "settings":
            self.show_settings()
        for k, (btn, icon, label) in self.nav_buttons.items():
            active = (k == key)
            btn.color = GOLD if active else MUTED
            btn.bg = (1, 0.78, 0.34, 0.16) if active else TRANSPARENT
        self.active_tab = key

    # ---------------------------------------------------------- contenu retenu (révisions, prières…)
    def _add_card(self, parent, text, bg=CARD, color=TEXT, font_size=14):
        card = flow_label(text, pad=dp(14), cls=RoundLabel, markup=True, color=color,
                          font_size=fs(font_size), bg=bg, radius=dp(16))
        parent.add_widget(card)
        return card

    def search_content(self, query):
        query = (query or "").strip().casefold()
        if not query:
            self.toast("Saisis un mot ou un sujet à rechercher.")
            return
        matches = []
        for q in QMAP.values():
            if query in q["q"].casefold() or query in q["expl"].casefold() or query in q["chapter_title"].casefold():
                matches.append(q)
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(6))
        scroll = ScrollView(); col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(6)); col.bind(minimum_height=col.setter("height"))
        pop = Popup(title=f"Résultats ({len(matches)})", content=box, size_hint=(0.92, 0.82))
        if not matches:
            col.add_widget(flow_label("Aucun résultat trouvé dans les questions disponibles.", color=MUTED, font_size=fs(14)))
        for q in matches[:40]:
            b = big_button(f"{q['chapter_title']}\n{q['q']}", CARD, TEXT, h=64)
            b.bind(on_release=lambda *_ , question=q: (pop.dismiss(), self.show_question_detail(question)))
            col.add_widget(b)
        scroll.add_widget(col); box.add_widget(scroll); pop.open()

    def show_question_detail(self, q):
        body = f"[b]{rich(q['q'])}[/b]\n\n{rich(q['expl'])}\n\n[i]Source : {rich(q['src'])}[/i]"
        wrap = BoxLayout(orientation="vertical", padding=dp(12))
        scroll = ScrollView(do_scroll_x=False, bar_width=dp(3))
        scroll.add_widget(flow_label(body, pad=dp(12), cls=RoundLabel, markup=True, color=TEXT, bg=CARD,
                                     radius=dp(16), font_size=fs(14)))
        wrap.add_widget(scroll)
        pop = Popup(title=q["chapter_title"], content=wrap, size_hint=(0.92, 0.65))
        pop.open()

    def show_prayers(self, selected_day=None):
        self.prayer_view_day = selected_day or datetime.date.today().isoformat()
        c = self.tabs["prayers"].show(self)
        self.tabs["prayers"].heading("Prières", "Horaires, suivi quotidien et calendrier islamique")
        bar = PrayerBar(self)
        c.add_widget(bar)
        bar.refresh()
        city = big_button("Modifier ma ville", CARD, MUTED, h=42)
        city.bind(on_release=lambda *_: self.ask_city())
        c.add_widget(city)
        day = self.prayer_view_day
        try:
            display_day = datetime.date.fromisoformat(day).strftime("%d/%m/%Y")
        except ValueError:
            day = datetime.date.today().isoformat(); display_day = datetime.date.today().strftime("%d/%m/%Y")
        log = self.progress["prayer_log"].setdefault(day, {})
        c.add_widget(flow_label(f"Mes prières · {display_day}", color=TEXT, bold=True, font_size=fs(18)))
        date_btn = big_button("Consulter / corriger une autre date", CARD, MUTED, h=42)
        date_btn.bind(on_release=lambda *_: self.choose_prayer_day(day))
        c.add_widget(date_btn)
        for key, label in (("Fajr", "Fajr"), ("Dhuhr", "Dhuhr"), ("Asr", "Asr"), ("Maghrib", "Maghrib"), ("Isha", "Isha")):
            done = key in log
            btn = big_button((icm("check", "ffc857") + "  " if done else icm("circle", "d9c0a4") + "  ") + label + (f"  ·  {log[key]}" if done else ""),
                             hx("#1e6b43") if done else CARD, TEXT if done else MUTED, h=48)
            def toggle(_b, prayer=key, label_text=label):
                current = self.progress["prayer_log"].setdefault(day, {})
                if prayer in current:
                    current.pop(prayer, None)
                else:
                    current[prayer] = datetime.datetime.now().strftime("%H:%M")
                self.save_progress()
                self.show_prayers(day)
            btn.bind(on_release=toggle)
            c.add_widget(btn)
        c.add_widget(flow_label("Calendrier islamique", color=TEXT, bold=True, font_size=fs(18)))
        hijri = self.prayer.get("hijri") if self.prayer else None
        if hijri:
            self._add_card(c, f"Date hégirienne : [b]{escape_markup(hijri)}[/b]\nLes dates des fêtes peuvent varier selon l'observation lunaire.")
        else:
            self._add_card(c, "La date hégirienne sera affichée lorsque les horaires de prière auront été récupérés.", color=MUTED)
        events = "• 1er Muharram : nouvel an hégirien\n• 10 Muharram : Achoura\n• 12 Rabi al-Awwal : Mawlid (commémoré selon les traditions)\n• 27 Rajab : Isra et Mi'raj (date traditionnelle)\n• Derniers jours du Ramadan : Laylat al-Qadr (date exacte non fixée)\n• 1er Ramadan : début du Ramadan\n• 1er Chawwal : Aïd al-Fitr\n• 10 Dhou al-Hijja : Aïd al-Adha"
        self._add_card(c, events, font_size=13)
        c.add_widget(flow_label("Habitudes d'apprentissage", color=TEXT, bold=True, font_size=fs(18)))
        habits = self.progress.setdefault("habits", {}).setdefault(day, {})
        for habit_key, habit_label in (("quran", "Lire un passage du Coran"), ("dhikr", "Faire ses adhkâr"), ("study", "Apprendre une notion")):
            done = bool(habits.get(habit_key))
            hb = big_button((icm("check", "ffc857") + "  " if done else icm("circle", "d9c0a4") + "  ") + habit_label, hx("#1e6b43") if done else CARD, TEXT if done else MUTED, h=44)
            def toggle_habit(_b, key=habit_key):
                day_habits = self.progress.setdefault("habits", {}).setdefault(day, {})
                day_habits[key] = not bool(day_habits.get(key))
                self.save_progress(); self.show_prayers(day)
            hb.bind(on_release=toggle_habit); c.add_widget(hb)
        c.add_widget(flow_label("Compteur de dhikr", color=TEXT, bold=True, font_size=fs(18)))
        dhikr_total = int(self.progress.setdefault("dhikr_count", {}).get(day, 0))
        self._add_card(c, f"[size=26][b]{dhikr_total}[/b][/size]\nInvocations comptées aujourd'hui", bg=CARD_SEL)
        dhikr_row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(8))
        add_dhikr = big_button("+ Ajouter", EMERALD, h=46)
        reset_dhikr = big_button("Réinitialiser", CARD, MUTED, h=46)
        def add_one(*_):
            self.progress["dhikr_count"][day] = int(self.progress["dhikr_count"].get(day, 0)) + 1
            self.save_progress(); self.show_prayers()
        def reset_one(*_):
            self.progress["dhikr_count"][day] = 0
            self.save_progress(); self.show_prayers(day)
        add_dhikr.bind(on_release=add_one); reset_dhikr.bind(on_release=reset_one)
        dhikr_row.add_widget(add_dhikr); dhikr_row.add_widget(reset_dhikr); c.add_widget(dhikr_row)
        c.add_widget(flow_label("Historique des prières", color=TEXT, bold=True, font_size=fs(18)))
        history = self.progress.get("prayer_log", {})
        if history:
            for d in sorted(history.keys(), reverse=True)[:14]:
                entries = history[d]
                summary = " · ".join(f"{name} {tm}" for name, tm in entries.items()) or "Aucune prière enregistrée"
                self._add_card(c, f"[b]{d}[/b]\n{escape_markup(summary)}", font_size=13)
        else:
            self._add_card(c, "Tes validations apparaîtront ici au fil des jours.", color=MUTED)

    def choose_prayer_day(self, current_day):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        label = Label(text="Date au format AAAA-MM-JJ (ex. 2026-12-08)", color=TEXT, font_size=fs(14))
        field = TextInput(text=current_day, multiline=False, size_hint_y=None, height=dp(44), font_size=fs(16))
        box.add_widget(label); box.add_widget(field)
        pop = Popup(title="Consulter une date", content=box, size_hint=(0.9, None), height=dp(210))
        row = BoxLayout(size_hint_y=None, height=dp(44), spacing=dp(8))
        ok = big_button("Afficher", EMERALD, h=42)
        cancel = big_button("Annuler", CARD, MUTED, h=42)
        def apply_date(*_):
            try:
                chosen = datetime.date.fromisoformat(field.text.strip()).isoformat()
            except ValueError:
                self.toast("Date invalide. Utilise AAAA-MM-JJ.")
                return
            pop.dismiss(); self.show_prayers(chosen)
        ok.bind(on_release=apply_date); cancel.bind(on_release=lambda *_: pop.dismiss())
        row.add_widget(ok); row.add_widget(cancel); box.add_widget(row); pop.open()

    def show_quran(self, surah_number=1, surah_data=None):
        if surah_data is None:
            surah_data = self.progress.setdefault("quran_cache", {}).get(str(surah_number))
        c = self.tabs["quran"].show(self)
        self.tabs["quran"].heading("Coran", "Choisis une sourate pour lire le texte et sa traduction française.")
        names = ["Al-Fatiha", "Al-Baqara", "Al-Imran", "An-Nisa", "Al-Maida", "Al-Anam", "Al-Araf", "Al-Anfal", "At-Tawba", "Yunus", "Hud", "Yusuf", "Ar-Rad", "Ibrahim", "Al-Hijr", "An-Nahl", "Al-Isra", "Al-Kahf", "Maryam", "Ta-Ha", "Al-Anbiya", "Al-Hajj", "Al-Muminun", "An-Nur", "Al-Furqan", "Ash-Shuara", "An-Naml", "Al-Qasas", "Al-Ankabut", "Ar-Rum", "Luqman", "As-Sajda", "Al-Ahzab", "Saba", "Fatir", "Ya-Sin", "As-Saffat", "Sad", "Az-Zumar", "Ghafir", "Fussilat", "Ash-Shura", "Az-Zukhruf", "Ad-Dukhan", "Al-Jathiya", "Al-Ahqaf", "Muhammad", "Al-Fath", "Al-Hujurat", "Qaf", "Adh-Dhariyat", "At-Tur", "An-Najm", "Al-Qamar", "Ar-Rahman", "Al-Waqia", "Al-Hadid", "Al-Mujadila", "Al-Hashr", "Al-Mumtahana", "As-Saff", "Al-Jumua", "Al-Munafiqun", "At-Taghabun", "At-Talaq", "At-Tahrim", "Al-Mulk", "Al-Qalam", "Al-Haqqa", "Al-Maarij", "Nuh", "Al-Jinn", "Al-Muzzammil", "Al-Muddaththir", "Al-Qiyama", "Al-Insan", "Al-Mursalat", "An-Naba", "An-Naziat", "Abasa", "At-Takwir", "Al-Infitar", "Al-Mutaffifin", "Al-Inshiqaq", "Al-Buruj", "At-Tariq", "Al-Ala", "Al-Ghashiya", "Al-Fajr", "Al-Balad", "Ash-Shams", "Al-Layl", "Ad-Duha", "Ash-Sharh", "At-Tin", "Al-Alaq", "Al-Qadr", "Al-Bayyina", "Az-Zalzala", "Al-Adiyat", "Al-Qaria", "At-Takathur", "Al-Asr", "Al-Humaza", "Al-Fil", "Quraysh", "Al-Maun", "Al-Kawthar", "Al-Kafirun", "An-Nasr", "Al-Masad", "Al-Ikhlas", "Al-Falaq", "An-Nas"]
        picker = big_button(f"Sourate {surah_number} · {names[surah_number-1]}  (changer)", CARD, TEXT, h=48)
        picker.bind(on_release=lambda *_: self.choose_surah(names))
        c.add_widget(picker)
        if surah_data:
            for ayah in surah_data:
                self._add_card(c, f"[b]Verset {ayah['number']}[/b]\n[font=ar][size=26]{escape_markup(shape_arabic(ayah['arabic']))}[/size][/font]\n\n{escape_markup(ayah['french'])}", font_size=15)
        else:
            info = RoundLabel(text="Chargement du texte et de la traduction française…", bg=CARD, color=MUTED,
                              size_hint_y=None, height=dp(72), radius=dp(16))
            c.add_widget(info)
            threading.Thread(target=self._load_surah, args=(surah_number,), daemon=True).start()

    def choose_surah(self, names):
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(6))
        scroll = ScrollView()
        col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4))
        col.bind(minimum_height=col.setter("height"))
        pop = Popup(title="Choisir une sourate", content=box, size_hint=(0.9, 0.85))
        for i, name in enumerate(names, 1):
            b = big_button(f"{i}. {name}", CARD, TEXT, h=40)
            b.bind(on_release=lambda *_ , n=i: (pop.dismiss(), self.show_quran(n)))
            col.add_widget(b)
        scroll.add_widget(col); box.add_widget(scroll); pop.open()

    def _load_surah(self, number):
        try:
            ar = http_json(f"https://api.alquran.cloud/v1/surah/{number}/quran-uthmani", timeout=15)["data"]["ayahs"]
            fr = http_json(f"https://api.alquran.cloud/v1/surah/{number}/fr.hamidullah", timeout=15)["data"]["ayahs"]
            rows = [{"number": a["numberInSurah"], "arabic": a["text"], "french": b["text"]}
                    for a, b in zip(ar, fr)]
            self.progress.setdefault("quran_cache", {})[str(number)] = rows
            self.save_progress()
            Clock.schedule_once(lambda _dt: self.show_quran(number, rows))
        except Exception:
            Clock.schedule_once(lambda _dt: self.toast("Impossible de charger la sourate. Vérifie ta connexion."))

    def show_revisions(self):
        c = self.tabs["revisions"].show(self)
        self.tabs["revisions"].heading("Révisions", "Reprends les notions qui te posent le plus de difficultés.")
        mistakes = self.progress.get("mistakes", {})
        self._add_card(c, f"[b]{len(mistakes)}[/b] question(s) à revoir", font_size=16)
        b = big_button("RÉVISER MES ERREURS", EMERALD, h=52)
        b.bind(on_release=lambda *_: self.start_review(list(mistakes.keys())))
        c.add_widget(b)
        all_btn = big_button("Réviser tout un chapitre", CARD, TEXT, h=48)
        all_btn.bind(on_release=lambda *_: self.choose_revision_chapter())
        c.add_widget(all_btn)
        favorites = [qid for qid in self.progress.get("favorites", []) if qid in QMAP]
        fav_btn = big_button(f"Mes favoris ({len(favorites)})", CARD, GOLD, h=46)
        fav_btn.bind(on_release=lambda *_: self.show_favorites())
        c.add_widget(fav_btn)
        if mistakes:
            for qid, data in list(mistakes.items())[:30]:
                q = QMAP.get(qid)
                if q:
                    self._add_card(c, f"[b]{rich(q['chapter_title'])}[/b]\n{rich(q['q'])}\n[color=ff6b6b]Dernière réponse : {rich(data.get('wrong',''))}[/color]", font_size=13)
        else:
            self._add_card(c, "Aucune erreur enregistrée pour le moment. Tu peux aussi réviser un chapitre déjà étudié.", color=MUTED)

    def show_favorites(self):
        c = self.tabs["revisions"].show(self)
        self.tabs["revisions"].heading("Mes favoris", "Les questions que tu as enregistrées.")
        favorites = [QMAP[qid] for qid in self.progress.get("favorites", []) if qid in QMAP]
        if not favorites:
            self._add_card(c, "Tu n'as pas encore ajouté de question aux favoris.", color=MUTED)
        for q in favorites:
            self._add_card(c, f"[b]{rich(q['chapter_title'])}[/b]\n{rich(q['q'])}\n{rich(q['expl'])}\n[i]Source : {rich(q['src'])}[/i]", font_size=13)

    def choose_revision_chapter(self):
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(6))
        scroll = ScrollView(); col = BoxLayout(orientation="vertical", size_hint_y=None, spacing=dp(4)); col.bind(minimum_height=col.setter("height"))
        pop = Popup(title="Choisir un chapitre", content=box, size_hint=(0.9, 0.85))
        for ch in [ch for sec in SECTIONS for ch in sec["chapters"]]:
            b = big_button(ch["title"], CARD, TEXT, h=44)
            b.bind(on_release=lambda *_ , chapter=ch: (pop.dismiss(), self.start_review([q["id"] for q in chapter["q"]])))
            col.add_widget(b)
        scroll.add_widget(col); box.add_widget(scroll); pop.open()

    def show_profile(self):
        c = self.tabs["profile"].show(self)
        self.tabs["profile"].heading("Profil", "Ton parcours d'apprentissage")
        total_questions = sum(len(ch["q"]) for sec in SECTIONS for ch in sec["chapters"])
        completed = len(self.progress["done"])
        correct = max(0, self.progress.get("xp", 0) // 10)
        streak = self.current_streak()
        best_streak = int(self.progress.get("best_streak", 0))
        self._add_card(c, f"[size=30][b]{self.progress.get('xp',0)} XP[/b][/size]\nExpérience totale", bg=CARD_SEL)
        self._add_card(c, f"[b]{completed}[/b] niveaux terminés\n[b]{correct}[/b] bonnes réponses estimées\n[b]{len(self.progress.get('mistakes',{}))}[/b] questions à revoir")
        flame_state = f"{icm('fire', 'ffc857')} Flamme active : {streak} jour(s)" if streak else "Flamme éteinte : termine un quiz pour la rallumer"
        self._add_card(c, f"[b]{flame_state}[/b]\nMeilleure série : {best_streak} jour(s). Une journée sans terminer de quiz interrompt la série.", bg=CARD_SEL)
        c.add_widget(flow_label("Badges et récompenses", color=TEXT, bold=True, font_size=fs(18)))
        badge_defs = self.badge_definitions()
        unlocked_badges = self.progress.get("badges", {})
        badge_lines = []
        for badge_id, title, description, reward, condition in badge_defs:
            earned = badge_id in unlocked_badges
            badge_lines.append((icm("trophy", "ffc857") + " " if earned else icm("lock", "a58f80") + " ") + f"{title} — {description}" + (f" · +{reward} XP" if earned else f" · récompense : {reward} XP"))
        self._add_card(c, "\n".join(badge_lines), font_size=13)
        c.add_widget(flow_label("Progression par domaine", color=TEXT, bold=True, font_size=fs(18)))
        for sec in SECTIONS:
            total = sum(len(split_in_lessons(ch["q"])) + 1 for ch in sec["chapters"])
            done = sum(1 for ch in sec["chapters"] for i in list(range(1, len(split_in_lessons(ch["q"])) + 1)) + ["eval"] if f"{ch['id']}-{i}" in self.progress["done"])
            self._add_card(c, f"[b]{escape_markup(sec['title'])}[/b]\n{done} / {total} niveaux terminés", font_size=13)
        c.add_widget(flow_label("Bilan de la semaine", color=TEXT, bold=True, font_size=fs(18)))
        today = datetime.date.today()
        days = [(today - datetime.timedelta(days=i)).isoformat() for i in range(7)]
        prayer_count = sum(len(self.progress.get("prayer_log", {}).get(d, {})) for d in days)
        weekly_xp = sum(self.progress.get("xp_log", {}).get(d, 0) for d in days)
        self._add_card(c, f"XP gagnés cette semaine : [b]{weekly_xp}[/b]\nPrières enregistrées cette semaine : [b]{prayer_count}[/b]\nContinue à ton rythme : l'objectif est d'apprendre progressivement.", font_size=13)

    def show_settings(self):
        c = self.tabs["settings"].show(self)
        self.tabs["settings"].heading("Paramètres", "Personnalise l'application")
        settings = self.progress.setdefault("settings", {})
        def toggle_setting(key, label):
            value = bool(settings.get(key, True))
            b = big_button(f"{label} : {'Activé' if value else 'Désactivé'}", CARD, TEXT, h=48)
            def change(*_):
                settings[key] = not bool(settings.get(key, True))
                self.save_progress(); self.show_settings()
            b.bind(on_release=change); c.add_widget(b)
        toggle_setting("daily_reminder", "Rappel éducatif quotidien")
        toggle_setting("large_text", "Texte agrandi")
        self._add_card(c, "Les préférences sont enregistrées sur cet appareil. Les notifications système seront ajoutées dans une prochaine étape.", color=MUTED, font_size=13)
        method_btn = big_button("Méthode de calcul des prières", CARD, TEXT, h=48)
        method_btn.bind(on_release=lambda *_: self.choose_prayer_method())
        c.add_widget(method_btn)
        city = big_button("Modifier la ville des horaires de prière", CARD, TEXT, h=48)
        city.bind(on_release=lambda *_: self.ask_city()); c.add_widget(city)
        arabic = big_button("Ouvrir l'apprentissage de l'arabe", CARD, GOLD, h=48)
        arabic.bind(on_release=lambda *_: self.open_arabic()); c.add_widget(arabic)
        intro = big_button("Revoir l'introduction", CARD, TEXT, h=48)
        intro.bind(on_release=lambda *_: self.show_intro()); c.add_widget(intro)

    def choose_prayer_method(self):
        methods = [(12, "France (UOIF)"), (3, "Muslim World League"), (2, "ISNA"), (1, "Karachi"), (4, "Umm al-Qura"), (5, "Égypte"), (13, "Turquie") ]
        box = BoxLayout(orientation="vertical", padding=dp(10), spacing=dp(6))
        pop = Popup(title="Méthode de calcul", content=box, size_hint=(0.9, 0.75))
        for number, name in methods:
            b = big_button(name, CARD, TEXT, h=44)
            def choose(*_, value=number):
                self.progress.setdefault("settings", {})["prayer_method"] = value
                self.save_progress(); pop.dismiss()
                self.prayer_status = "loading"; self.start_prayer(force=True)
                self.show_settings()
            b.bind(on_release=choose); box.add_widget(b)
        pop.open()

    def show_timeline(self):
        c = self.tabs["timeline"].show(self)
        self.tabs["timeline"].heading("Chronologie", "Quelques repères pour replacer les chapitres dans le temps.")
        events = [("Avant l'islam", "Les récits des prophètes antérieurs"), ("Vers 570", "Naissance du Prophète Muhammad — date traditionnelle approximative"), ("610", "Début de la révélation selon la tradition musulmane"), ("622", "Hégire : départ vers Médine et début du calendrier hégirien"), ("632", "Décès du Prophète Muhammad"), ("VIIe siècle", "Période des premiers califes"), ("VIIIe–XIIIe siècles", "Développement des dynasties omeyyade et abbasside") ]
        for date, event in events:
            self._add_card(c, f"[b]{date}[/b]\n{event}", font_size=14)

    def on_pause(self):
        return True

    # ---------------------------------------------------------- sauvegarde

    def progress_path(self):
        return os.path.join(self.user_data_dir, "progress.json")

    def load_progress(self):
        try:
            with open(self.progress_path(), encoding="utf-8") as f:
                d = json.load(f)
        except Exception:
            d = {}
        d.setdefault("xp", 0)
        d.setdefault("done", {})
        d.setdefault("mistakes", {})
        d.setdefault("last_errors", {})
        d.setdefault("address", None)
        d.setdefault("prayer", None)
        d.setdefault("prayer_log", {})
        d.setdefault("habits", {})
        d.setdefault("favorites", [])
        d.setdefault("quran_cache", {})
        d.setdefault("dhikr_count", {})
        d.setdefault("xp_log", {})
        d.setdefault("last_quiz_date", None)
        d.setdefault("streak", 0)
        d.setdefault("best_streak", 0)
        d.setdefault("badges", {})
        d.setdefault("settings", {"theme": "dark", "large_text": False, "daily_reminder": True})
        return d

    @staticmethod
    def badge_definitions():
        # (identifiant, titre, description, bonus XP, condition)
        return [
            ("first_quiz", "Premier pas", "Premier quiz terminé", 20, "first"),
            ("streak_3", "Petite flamme", "3 jours de suite", 30, "streak:3"),
            ("streak_7", "Flamme fidèle", "7 jours de suite", 60, "streak:7"),
            ("streak_30", "Flamme légendaire", "30 jours de suite", 150, "streak:30"),
            ("levels_5", "Curieux", "5 niveaux terminés", 25, "levels:5"),
            ("levels_15", "Persévérant", "15 niveaux terminés", 50, "levels:15"),
            ("levels_50", "Grand explorateur", "50 niveaux terminés", 120, "levels:50"),
            ("xp_500", "Connaisseur", "Atteindre 500 XP", 30, "xp:500"),
            ("xp_1000", "Expert", "Atteindre 1 000 XP", 60, "xp:1000"),
        ]

    def current_streak(self):
        last = self.progress.get("last_quiz_date")
        if not last:
            return 0
        try:
            gap = (datetime.date.today() - datetime.date.fromisoformat(last)).days
        except (TypeError, ValueError):
            return 0
        # La série reste visible le lendemain, mais s'éteint dès qu'un jour entier est manqué.
        return int(self.progress.get("streak", 0)) if gap in (0, 1) else 0

    def record_quiz_day(self):
        today = datetime.date.today()
        today_key = today.isoformat()
        last = self.progress.get("last_quiz_date")
        if last != today_key:
            try:
                previous = datetime.date.fromisoformat(last) if last else None
            except (TypeError, ValueError):
                previous = None
            if previous == today - datetime.timedelta(days=1):
                self.progress["streak"] = int(self.progress.get("streak", 0)) + 1
            else:
                self.progress["streak"] = 1
            self.progress["last_quiz_date"] = today_key
            self.progress["best_streak"] = max(int(self.progress.get("best_streak", 0)), self.progress["streak"])
        self.award_badges()

    def award_badges(self):
        badges = self.progress.setdefault("badges", {})
        completed = len(self.progress.get("done", {}))
        streak = int(self.progress.get("streak", 0))
        xp = int(self.progress.get("xp", 0))
        newly_earned = []
        for badge_id, title, description, reward, condition in self.badge_definitions():
            if badge_id in badges:
                continue
            kind, _, threshold = condition.partition(":")
            if kind == "first":
                eligible = completed >= 1 or self.progress.get("last_quiz_date") is not None
            elif kind == "streak":
                eligible = streak >= int(threshold)
            elif kind == "levels":
                eligible = completed >= int(threshold)
            elif kind == "xp":
                eligible = xp >= int(threshold)
            else:
                eligible = False
            if eligible:
                badges[badge_id] = {"date": datetime.date.today().isoformat(), "reward_xp": reward}
                self.progress["xp"] = int(self.progress.get("xp", 0)) + reward
                newly_earned.append(f"{title} (+{reward} XP)")
        if newly_earned:
            self.toast("Badge débloqué : " + ", ".join(newly_earned))

    def save_progress(self):
        try:
            with open(self.progress_path(), "w", encoding="utf-8") as f:
                json.dump(self.progress, f, ensure_ascii=False)
        except Exception:
            pass

    # ---------------------------------------------------------- navigation

    def show_all_errors(self):
        items = [(qid, m.get("wrong", "")) for qid, m in self.progress["mistakes"].items()]
        self.show_errors(items, "Mes erreurs", "home")

    def ask_city(self):
        box = BoxLayout(orientation="vertical", padding=dp(12), spacing=dp(10))
        lbl = Label(text="Ville et pays (ex : Paris, France).\nLa localisation n'est pas récupérée automatiquement.", font_size=fs(14),
                    halign="center", valign="middle")
        lbl.bind(size=lambda i, s: setattr(i, "text_size", s))
        box.add_widget(lbl)
        ti = TextInput(multiline=False, size_hint_y=None, height=dp(44), font_size=fs(16),
                       text=self.progress.get("address") or "")
        box.add_widget(ti)
        row = BoxLayout(size_hint_y=None, height=dp(48), spacing=dp(10))
        pop = Popup(title="Ville", content=box, size_hint=(0.92, None), height=dp(290))
        ok = RoundButton(text="OK", bg=EMERALD, color=(1, 1, 1, 1), bold=True)
        cancel = RoundButton(text="Annuler", bg=CARD, color=TEXT)

        def do_ok(*_):
            chosen = ti.text.strip()
            if not chosen:
                self.toast("Saisis une ville et un pays pour continuer.")
                return
            self.progress["address"] = chosen
            self.save_progress()
            self.prayer_status = "loading"
            pop.dismiss()
            self.refresh_bar()
            self.start_prayer(force=True)

        ok.bind(on_release=do_ok)
        cancel.bind(on_release=lambda *_: pop.dismiss())
        row.add_widget(ok)
        row.add_widget(cancel)
        box.add_widget(row)
        pop.open()

    # ---------------------------------------------------------- prières

    def start_prayer(self, force=False):
        if self._fetching and not force:
            return
        self._fetching = True
        self._last_try = time.time()
        address = self.progress.get("address")
        method = self.progress.get("settings", {}).get("prayer_method", DEFAULT_METHOD)
        if not address:
            self._fetching = False
            self.prayer_status = "idle"
            self.refresh_bar()
            return

        def work():
            try:
                res = ("ok", fetch_prayer(address, method))
            except Exception as e:  # noqa
                res = ("err", str(e))
            Clock.schedule_once(lambda dt: self.on_prayer_result(res))

        threading.Thread(target=work, daemon=True).start()

    def on_prayer_result(self, res):
        self._fetching = False
        if res[0] == "ok":
            self.prayer = res[1]
            self.prayer_status = "ok"
            self.progress["prayer"] = res[1]
            self.save_progress()
        else:
            self.prayer_status = "error"
        self.refresh_bar()

    def refresh_bar(self):
        if self.sm.current == "home" and hasattr(self.home, "bar"):
            self.home.bar.refresh()
        if self.sm.current == "prayers":
            self.show_prayers(getattr(self, "prayer_view_day", None))

    def next_prayer(self):
        t = self.prayer.get("timings")
        if not t:
            return None
        now = datetime.datetime.now()
        for key in NEXT_KEYS:
            h, m = map(int, t[key].split(":"))
            dt = datetime.datetime.combine(now.date(), datetime.time(h, m))
            if dt > now:
                return key, dt
        h, m = map(int, t["Fajr"].split(":"))
        return "Fajr", datetime.datetime.combine(now.date() + datetime.timedelta(days=1), datetime.time(h, m))

    def tick(self, dt):
        today = datetime.date.today().strftime("%d-%m-%Y")
        if self.prayer.get("date") != today and not self._fetching and time.time() - self._last_try > 120:
            self.start_prayer()
        self.refresh_bar()

    # ---------------------------------------------------------- navigation du parcours
    def is_unlocked(self, gi):
        return LESSONS[gi]["first"] or LESSONS[gi - 1]["id"] in self.progress["done"]

    def is_unlocked_ar(self, gi):
        return ALESSONS[gi]["first"] or ALESSONS[gi - 1]["id"] in self.progress["done"]

    def show_intro(self):
        self.set_nav(False)
        self.intro.load(self)
        self.sm.current = "intro"

    def end_intro(self):
        self.progress["onboarded"] = True
        self.save_progress()
        self.open_tab("play")

    def go_home(self):
        self.open_tab("play")

    def go_arabic(self):
        self.open_arabic()

    def go_back_from_result(self, lesson):
        kind = lesson.get("kind")
        if kind == "arabic":
            self.open_arabic()
        elif kind == "status":
            self.open_tab("games")
        else:
            self.open_tab("play")

    def open_arabic(self):
        self.set_nav(True)
        self.arabic_map.build(self, "arabic")
        self.sm.current = "arabic"
        for k, (btn, icon, label) in self.nav_buttons.items():
            btn.color = GOLD if k == "games" else MUTED
            btn.bg = (1, 0.78, 0.34, 0.16) if k == "games" else TRANSPARENT

    def open_lesson(self, gi):
        lesson = LESSONS[gi]
        if not self.is_unlocked(gi):
            self.toast("Termine d'abord le niveau précédent pour débloquer celui-ci.")
            return
        self.level_menu(lesson)

    def open_lesson_ar(self, gi):
        lesson = ALESSONS[gi]
        if not self.is_unlocked_ar(gi):
            self.toast("Termine d'abord le niveau précédent pour débloquer celui-ci.")
            return
        self.level_menu(lesson)

    def level_menu(self, lesson):
        """Résumé du niveau : de quoi il parle, XP à gagner, étoiles, erreurs."""
        is_ar = lesson.get("kind") == "arabic"
        errs = self.progress["last_errors"].get(lesson["id"], {})
        stars = self.progress["done"].get(lesson["id"], 0)
        nq = len(lesson["questions"])
        ch = lesson["chapter"]
        color = hx(ch["color"])
        box = BoxLayout(orientation="vertical", padding=[dp(20), dp(24), dp(20), dp(18)], spacing=dp(10),
                        size_hint_y=None)
        box.bind(minimum_height=box.setter("height"))
        is_eval = lesson.get("kind") == "eval"
        tag = "ÉVALUATION DU CHAPITRE" if is_eval else f"NIVEAU {lesson['part']}"
        box.add_widget(pill(tag, shade(color, 0.85), CREAM, 11, 24))
        box.add_widget(flow_label(f"[b]{rich(ch['title'])}[/b]", markup=True, color=CREAM, font_size=fs(22)))
        box.add_widget(flow_label(rich(ch.get("sub", "")), markup=True, color=MUTED, font_size=fs(13)))
        if is_ar:
            glyphs = "    ".join(f"[font=ar][size={int(fs(34))}]{l['ch']}[/size][/font]" for l in lesson["letters"])
            prog = f"[color=ffc857][b]AU PROGRAMME[/b][/color]\n\n{glyphs}\n\n" + ", ".join(escape_markup(l["name"]) for l in lesson["letters"])
            prog += "\nÉcoute le son, apprends la forme, puis réponds aux questions."
        else:
            stems = [q["q"] for q in lesson["questions"][:3]]
            if is_eval:
                stems = ["Toutes les questions vues dans ce chapitre, mélangées", "Il te faut garder au moins une vie jusqu'à la fin",
                         "Réussis-la pour débloquer le chapitre suivant"]
            stems = [(s[:78] + "…") if len(s) > 80 else s for s in stems]
            prog = "[color=ffc857][b]AU PROGRAMME[/b][/color]\n" + "\n".join(f"{icm('circle', 'ffc857', sp(7))}  {rich(s)}" for s in stems)
            if nq > 3 and not is_eval:
                prog += f"\n[color=d9c0a4]… et {nq - 3} autres questions[/color]"
        box.add_widget(flow_label(prog, pad=dp(14), cls=RoundLabel, markup=True, color=CREAM, bg=(0, 0, 0, 0.22),
                                  font_size=fs(13), radius=dp(18)))
        chips = BoxLayout(size_hint_y=None, height=dp(30), spacing=dp(8))
        star_txt = "".join(f"[color={'ffc857' if i < stars else '6b4a3e'}]{icm('star')}[/color]" for i in range(3))
        for t, bg in ((f"{icm('book')}  {nq} questions", hx("#3d4a66")), (f"{icm('gem', '7fd9ff')}  +{nq * 10} XP max", hx("#3d2a5a")),
                      (star_txt, hx("#5a3a2e"))):
            chips.add_widget(RoundLabel(text=t, markup=True, bg=bg, color=CREAM, bold=True, font_size=sp(11), radius=dp(15)))
        box.add_widget(chips)
        if errs:
            box.add_widget(flow_label(f"[color=ff8a85]{len(errs)} erreur(s) à la dernière tentative[/color]", markup=True,
                                      font_size=fs(12)))
        sheet = Sheet(box, accent=color)
        label = (("REJOUER" if stars else "COMMENCER") + (" L'ÉVALUATION" if is_eval else " LE NIVEAU" if stars else "")) if not is_ar else ("REVOIR LES LETTRES" if stars else "COMMENCER")
        begin = big_button(label, GREEN, h=54)
        begin.bind(on_release=lambda *_: (sheet.dismiss(), self.start_lesson_or_learn(lesson)))
        box.add_widget(begin)
        if errs:
            see = big_button("VOIR MES ERREURS", hx("#c94a4a"), CREAM, h=46)
            see.bind(on_release=lambda *_: (sheet.dismiss(), self.show_errors(list(errs.items()), "Erreurs de ce niveau", "home")))
            box.add_widget(see)
        sheet.open()

    def start_lesson_or_learn(self, lesson):
        if lesson.get("kind") == "arabic":
            self.set_nav(False)
            self.learn.load(self, lesson)
            self.sm.current = "learn"
        else:
            self.start_lesson(lesson)

    def start_lesson(self, lesson):
        self.set_nav(False)
        self.quiz.load(self, lesson)
        self.sm.current = "quiz"

    def replay(self, lesson):
        if lesson.get("review"):
            self.start_review(self.last_review_ids)
        elif lesson.get("kind") == "status":
            self.start_status()
        else:
            self.start_lesson(lesson)

    def start_review(self, qids):
        qs = [QMAP[i] for i in qids if i in QMAP]
        qs = qs[:LEVEL_SIZE]
        if not qs:
            self.toast("Aucune erreur à réviser.")
            return
        self.last_review_ids = list(qids)
        self.start_lesson({"id": "review", "review": True, "part": 1, "questions": qs,
                           "chapter": {"title": "Révision des erreurs", "color": "#c94f7c"}})

    def start_status(self):
        self.set_nav(False)
        self.status.load(self)
        self.sm.current = "status"

    def finish_status(self, score, total, errors):
        gained = score * 5
        stars = 3 if score >= total - 1 else (2 if score >= int(total * 0.7) else 1)
        self.progress["status_best"] = max(int(self.progress.get("status_best", 0)), score)
        self.progress["xp"] += gained
        self.record_quiz_day()
        key = datetime.date.today().isoformat()
        self.progress.setdefault("xp_log", {})[key] = self.progress["xp_log"].get(key, 0) + gained
        self.save_progress()
        self.result.load_success(self, {"id": "status", "kind": "status"}, stars, score, total, gained, errors,
                                 title="Partie terminée !")
        self.sm.current = "result"

    def finish_lesson(self, lesson, mistakes, total, errors):
        stars = max(1, 3 - mistakes)
        correct = total - mistakes
        gained = correct * 10
        if not lesson.get("review"):
            lid = lesson["id"]
            self.progress["done"][lid] = max(stars, self.progress["done"].get(lid, 0))
            if errors:
                self.progress["last_errors"][lid] = errors
            else:
                self.progress["last_errors"].pop(lid, None)
        self.progress["xp"] += gained
        self.record_quiz_day()
        today_key = datetime.date.today().isoformat()
        self.progress.setdefault("xp_log", {})[today_key] = self.progress["xp_log"].get(today_key, 0) + gained
        self.save_progress()
        self.result.load_success(self, lesson, stars, correct, total, gained, errors)
        self.sm.current = "result"
        if lesson["id"] == "conquete-eval" and not self.progress.get("seerah_done"):
            self.progress["seerah_done"] = True
            self.save_progress()
            Clock.schedule_once(lambda dt: self.info_popup(
                "Bravo !", "Tu connais maintenant la vie du Prophète [font=ar]ﷺ[/font], de sa naissance à son décès.\n\n"
                "Le parcours continue avec les prophètes, puis les califes et l'histoire de l'islam."), 0.7)

    def info_popup(self, title, text, button="Continuer"):
        box = BoxLayout(orientation="vertical", spacing=dp(12))
        lbl = Label(text=text, markup=True, font_size=fs(15), color=CREAM, halign="center", valign="middle")
        lbl.bind(size=lambda i, s: setattr(i, "text_size", s))
        box.add_widget(lbl)
        pop = NPopup(title=title, content=box, size_hint=(0.9, None), height=dp(300))
        b = big_button(button, GREEN, h=50)
        b.bind(on_release=lambda *_: pop.dismiss())
        box.add_widget(b)
        pop.open()

    def show_fail(self, lesson, errors):
        if not lesson.get("review") and errors:
            self.progress["last_errors"][lesson["id"]] = errors
            self.save_progress()
        self.result.load_fail(self, lesson, errors)
        self.sm.current = "result"

    def show_errors(self, items, title, back):
        self.errors_back = back
        self.set_nav(False)
        self.errors_screen.load(self, items, title, back)
        self.sm.current = "errors"

    def leave_errors(self):
        if self.errors_back == "result":
            self.sm.current = "result"
        else:
            self.go_home()

    def on_key(self, window, key, *args):
        if key == 27:
            cur = self.sm.current
            if cur == "intro":
                self.end_intro()
                return True
            if cur in ("quiz", "learn", "status"):
                self.ask_quit()
                return True
            if cur == "result":
                self.go_home()
                return True
            if cur == "errors":
                self.leave_errors()
                return True
            if cur in self.tabs or cur in ("arabic", "games"):
                self.open_tab("play")
                return True
        return False

    # ---------------------------------------------------------- son des lettres
    def play_letter(self, L):
        """Joue le son d'une lettre : fichier fourni dans assets/audio/, sinon voix en ligne mise en cache."""
        try:
            from kivy.core.audio import SoundLoader
        except Exception:
            self.toast("Le son n'est pas disponible sur cet appareil.")
            return
        cache = os.path.join(self.user_data_dir, "audio")
        os.makedirs(cache, exist_ok=True)
        cands = [os.path.join(ASSETS, "audio", L["id"] + ext) for ext in (".ogg", ".mp3", ".wav")]
        cands.append(os.path.join(cache, L["id"] + ".mp3"))
        for path in cands:
            if os.path.exists(path) and os.path.getsize(path) > 500:
                snd = SoundLoader.load(path)
                if snd:
                    snd.play()
                    return
        dest = os.path.join(cache, L["id"] + ".mp3")
        self.toast("Chargement du son…")

        def work():
            try:
                url = ("https://translate.google.com/translate_tts?ie=UTF-8&client=tw-ob&tl=ar&q="
                       + urllib.parse.quote(L["name_ar"]))
                req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                with urllib.request.urlopen(req, timeout=10, context=_ssl_context()) as r:
                    data = r.read()
                with open(dest, "wb") as f:
                    f.write(data)
                Clock.schedule_once(lambda dt: self._play_file(dest))
            except Exception:
                Clock.schedule_once(lambda dt: self.toast("Son indisponible : vérifie ta connexion (ou ajoute "
                                                          f"assets/audio/{L['id']}.mp3)."))
        threading.Thread(target=work, daemon=True).start()

    def _play_file(self, path):
        from kivy.core.audio import SoundLoader
        snd = SoundLoader.load(path)
        if snd:
            snd.play()
        else:
            self.toast("Format audio non lu sur cet appareil.")

    # ---------------------------------------------------------- fenêtres
    def toast(self, text):
        pop = NPopup(title="", content=Label(text=text, font_size=fs(15), halign="center", valign="middle", color=CREAM),
                     size_hint=(0.86, None), height=dp(110), auto_dismiss=True)
        pop.content.bind(size=lambda i, s: setattr(i, "text_size", s))
        pop.open()
        Clock.schedule_once(lambda dt: pop.dismiss(), 1.9)

    def ask_quit(self):
        box = BoxLayout(orientation="vertical", spacing=dp(12))
        lbl = Label(text="Quitter ? Ta progression sur ce niveau sera perdue.", font_size=fs(15), color=CREAM,
                    halign="center", valign="middle")
        lbl.bind(size=lambda i, s: setattr(i, "text_size", s))
        box.add_widget(lbl)
        row = BoxLayout(size_hint_y=None, height=dp(54), spacing=dp(10))
        pop = NPopup(title="Quitter", content=box, size_hint=(0.88, None), height=dp(220))
        stay = GameButton(text="Continuer", bg=GREEN, bold=True)
        stay.bind(on_release=lambda *_: pop.dismiss())
        leave = GameButton(text="Quitter", bg=hx("#c94a4a"), bold=True)

        def do_leave(*_):
            pop.dismiss()
            if getattr(self, "_timer_event", None):
                pass
            cur = self.sm.current
            if cur == "learn":
                self.open_arabic()
            elif cur == "status":
                self.open_tab("games")
            else:
                self.go_home()

        leave.bind(on_release=do_leave)
        row.add_widget(stay)
        row.add_widget(leave)
        box.add_widget(row)
        pop.open()


if __name__ == "__main__":
    NourApp().run()
