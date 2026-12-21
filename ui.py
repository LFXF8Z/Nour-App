# -*- coding: utf-8 -*-
"""Nour - briques visuelles : thème chaleureux, icônes, boutons « jeu », fonds."""
import os
import re

from kivy.animation import Animation
from kivy.core.image import Image as CoreImage
from kivy.core.text import LabelBase
from kivy.core.window import Window
from kivy.graphics import (Color, Ellipse, Line, PopMatrix, PushMatrix, Rectangle,
                           RoundedRectangle, Scale)
from kivy.metrics import dp, sp
from kivy.properties import (BooleanProperty, ColorProperty, NumericProperty,
                             StringProperty)
from kivy.uix.behaviors import ButtonBehavior
from kivy.uix.label import Label
from kivy.uix.widget import Widget
from kivy.utils import escape_markup
from kivy.utils import get_color_from_hex as hx

BASE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(BASE, "assets")

# ---------------------------------------------------------------- polices
LabelBase.register("fa", os.path.join(ASSETS, "fonts", "fa-solid-900.ttf"))
LabelBase.register("ar", fn_regular=os.path.join(ASSETS, "fonts", "Amiri-Regular.ttf"),
                   fn_bold=os.path.join(ASSETS, "fonts", "Amiri-Bold.ttf"))

try:
    import arabic_reshaper
    from bidi.algorithm import get_display

    def shape_arabic(value):
        return get_display(arabic_reshaper.reshape(value))
except Exception:  # bibliothèques absentes : texte brut
    def shape_arabic(value):
        return value

ICONS = {
    "star": "\uf005", "lock": "\uf023", "check": "\uf00c", "xmark": "\uf00d", "fire": "\uf06d",
    "bolt": "\uf0e7", "heart": "\uf004", "gear": "\uf013", "user": "\uf007", "book": "\uf02d",
    "bookopen": "\uf518", "mosque": "\uf678", "kaaba": "\uf66b", "gamepad": "\uf11b",
    "volume": "\uf028", "play": "\uf04b", "trophy": "\uf091", "gem": "\uf3a5", "left": "\uf060",
    "bookmark": "\uf02e", "route": "\uf4d7", "language": "\uf1ab", "praying": "\uf683",
    "moon": "\uf186", "clock": "\uf017", "rotate": "\uf2f9", "flag": "\uf024", "scale": "\uf24e",
    "map": "\uf279", "crown": "\uf521", "circlecheck": "\uf058", "circlex": "\uf057",
    "home": "\uf015", "warn": "\uf071", "ban": "\uf05e", "thumb": "\uf164", "right": "\uf061",
    "magnify": "\uf002", "hourglass": "\uf254", "circle": "\uf111", "mountain": "\uf6fc",
}


def ic(name):
    return ICONS[name]


def icm(name, color=None, size=None):
    """Icône au format markup, à insérer dans un texte."""
    s = f"[font=fa]{ICONS[name]}[/font]"
    if size:
        s = f"[size={int(size)}]{s}[/size]"
    if color:
        s = f"[color={color}]{s}[/color]"
    return s


def fs(value):
    from kivy.app import App
    app = App.get_running_app()
    scale = 1.12 if app and getattr(app, "progress", {}).get("settings", {}).get("large_text") else 1.0
    return sp(value * scale)


# ---------------------------------------------------------------- couleurs
CREAM = hx("#fff3de")
INK = hx("#3b2218")
MUTED = hx("#d9c0a4")
GOLD = hx("#ffc857")
GOLD_D = hx("#d99a1c")
GREEN = hx("#3fbf74")
RED = hx("#ee5a55")
ORANGE = hx("#f2993d")
BLUE = hx("#4aa3df")
PLUM = hx("#8d4a73")
CARD = hx("#3d2622")
CARD_SEL = hx("#5a3a2e")
PAPER = hx("#fff3de")
TRACK = hx("#2a1714")
LOCKED = hx("#6e5750")
TRANSPARENT = (0, 0, 0, 0)
EMERALD = GREEN
TEXT = CREAM


def shade(c, k=0.64):
    return [c[0] * k, c[1] * k, c[2] * k, c[3] if len(c) > 3 else 1]


def lighten(c, k=0.18):
    return [min(1, c[0] + k), min(1, c[1] + k), min(1, c[2] + k), c[3] if len(c) > 3 else 1]


MAX_W = dp(480)  # largeur « téléphone » ; au-delà (PC) le contenu reste centré


# ---------------------------------------------------------------- fond
class Background(Widget):
    """Image plein écran type « cover », choisie selon l'orientation de la fenêtre."""

    def __init__(self, **kw):
        super().__init__(**kw)
        self.key = "mecca"
        self._tex = {}
        with self.canvas:
            Color(1, 1, 1, 1)
            self._rect = Rectangle(pos=self.pos, size=self.size)
        self.bind(pos=self._upd, size=self._upd)

    def _texture(self, name):
        if name not in self._tex:
            self._tex[name] = CoreImage(os.path.join(ASSETS, name + ".png")).texture
        return self._tex[name]

    def set_image(self, key):
        if key != self.key:
            self.key = key
            self._upd()

    def _upd(self, *a):
        w, h = self.size
        if w < 2 or h < 2:
            return
        if self.key == "mecca":
            tex = self._texture("bg_mecca_wide" if w > h else "bg_mecca_tall")
            anchor_bottom = True
        else:
            tex = self._texture("bg_pattern")
            anchor_bottom = False
        tw, th = tex.size
        s = max(w / tw, h / th)
        uw, vh = min(1.0, w / (tw * s)), min(1.0, h / (th * s))
        u0 = (1 - uw) / 2
        v0 = 0 if anchor_bottom else (1 - vh) / 2
        self._rect.texture = tex
        self._rect.pos, self._rect.size = self.pos, self.size
        vb, vt = 1 - v0, 1 - (v0 + vh)  # les textures chargées sont à l'envers
        self._rect.tex_coords = (u0, vb, u0 + uw, vb, u0 + uw, vt, u0, vt)


# ---------------------------------------------------------------- bouton « jeu »
class GameButton(ButtonBehavior, Widget):
    """Bouton à relief (type Duolingo). Rétrécit au survol, s'enfonce au clic, puis reprend sa forme."""
    text = StringProperty("")
    color = ColorProperty(CREAM)
    bg = ColorProperty(GREEN)
    font_size = NumericProperty(sp(16))
    font_name = StringProperty("Roboto")
    bold = BooleanProperty(True)
    markup = BooleanProperty(False)
    halign = StringProperty("center")
    radius = NumericProperty(dp(16))
    depth = NumericProperty(dp(5))
    scale = NumericProperty(1.0)
    pressed = NumericProperty(0.0)
    border = ColorProperty((1, 1, 1, 0))
    auto_height = BooleanProperty(False)
    min_h = NumericProperty(dp(54))
    pad = NumericProperty(dp(14))
    circle = BooleanProperty(False)

    def __init__(self, **kw):
        self._hovering = False
        self._skip_hover = False
        super().__init__(**kw)
        self.lbl = Label(text=self.text, color=self.color, font_size=self.font_size, bold=self.bold,
                         markup=self.markup, halign=self.halign, valign="middle", font_name=self.font_name)
        with self.canvas.before:
            PushMatrix()
            self._sc = Scale(1, 1, 1)
            self._csh = Color(0, 0, 0, 1)
            self._rsh = Ellipse() if self.circle else RoundedRectangle(radius=[self.radius])
            self._cface = Color(1, 1, 1, 1)
            self._rface = Ellipse() if self.circle else RoundedRectangle(radius=[self.radius])
            self._cgloss = Color(1, 1, 1, 0.14)
            self._rgloss = Ellipse() if self.circle else RoundedRectangle(radius=[self.radius])
            self._cbd = Color(1, 1, 1, 0)
            self._lbd = Line(rounded_rectangle=(0, 0, 1, 1, 1), width=dp(2.2))
        with self.canvas.after:
            PopMatrix()
        self.add_widget(self.lbl)
        for p in ("text", "color", "font_size", "bold", "markup", "halign", "font_name"):
            self.fbind(p, self._sync_label)
        for p in ("pos", "size", "bg", "scale", "pressed", "depth", "radius", "border", "disabled", "pad"):
            self.fbind(p, self._upd)
        self.lbl.bind(texture_size=self._on_tex)
        self.bind(parent=self._on_parent)
        self._sync_label()
        self._upd()

    def _sync_label(self, *a):
        l = self.lbl
        l.text, l.font_size, l.bold, l.markup = self.text, self.font_size, self.bold, self.markup
        l.halign, l.font_name = self.halign, self.font_name
        self._upd()

    def _on_tex(self, *a):
        if self.auto_height and self.lbl.texture_size[1] > 0:
            h = max(self.min_h, self.lbl.texture_size[1] + dp(26) + self.depth)
            if abs(h - self.height) > 1:
                self.height = h

    def _upd(self, *a):
        d = self.depth
        p = self.pressed
        face_y = self.y + d * (1 - p)
        face_h = max(1, self.height - d)
        dis = self.disabled
        base = [0.43, 0.33, 0.29, 1] if dis else list(self.bg)
        self._sc.origin = self.center
        self._sc.x = self._sc.y = self.scale
        self._csh.rgba = shade(base, 0.62)
        self._cface.rgba = base
        self._cgloss.rgba = (1, 1, 1, 0.0 if dis or base[3] < 0.2 else 0.13)
        if self.circle:
            s = min(self.width, face_h)
            ox = self.x + (self.width - s) / 2
            self._rsh.pos, self._rsh.size = (ox, self.y), (s, s)
            self._rface.pos, self._rface.size = (ox, face_y), (s, s)
            self._rgloss.pos, self._rgloss.size = (ox + s * 0.16, face_y + s * 0.5), (s * 0.5, s * 0.34)
        else:
            self._rsh.pos, self._rsh.size = (self.x, self.y), (self.width, face_h)
            self._rface.pos, self._rface.size = (self.x, face_y), (self.width, face_h)
            self._rsh.radius = self._rface.radius = [self.radius]
            gh = min(face_h * 0.42, dp(18))
            self._rgloss.pos = (self.x + dp(4), face_y + face_h - gh - dp(3))
            self._rgloss.size = (max(1, self.width - dp(8)), gh)
            self._rgloss.radius = [max(dp(4), self.radius * 0.7)]
        self._cbd.rgba = self.border
        inset = dp(1.5)
        self._lbd.rounded_rectangle = (self.x + inset, face_y + inset, max(1, self.width - 2 * inset),
                                       max(1, face_h - 2 * inset), max(1, self.radius))
        l = self.lbl
        l.pos = (self.x + self.pad, face_y)
        l.size = (max(1, self.width - 2 * self.pad), face_h)
        l.text_size = (l.width, None if self.auto_height else l.height)
        l.color = (self.color[0], self.color[1], self.color[2], 0.55 if dis else self.color[3])

    # ---- animations : survol (rétrécit), clic (s'enfonce), retour à la forme initiale
    def _on_parent(self, _w, parent):
        if parent is None:
            Window.unbind(mouse_pos=self._on_mouse)
        else:
            Window.bind(mouse_pos=self._on_mouse)

    def _on_mouse(self, _win, pos):
        if not self.get_root_window() or self.disabled or self.opacity < 0.05:
            return
        inside = self.collide_point(*self.to_widget(*pos))
        if inside and not self._hovering and not self._skip_hover:
            self._hovering = True
            Animation.cancel_all(self, "scale")
            Animation(scale=0.95, d=0.10, t="out_quad").start(self)
        elif not inside:
            if self._hovering:
                self._hovering = False
                Animation.cancel_all(self, "scale")
                Animation(scale=1.0, d=0.12, t="out_quad").start(self)
            self._skip_hover = False

    def on_state(self, inst, value):
        Animation.cancel_all(self, "scale", "pressed")
        if value == "down":
            Animation(pressed=1.0, scale=0.92, d=0.07, t="out_quad").start(self)
        else:
            self._hovering = False
            self._skip_hover = True  # reste à taille normale tant que la souris n'est pas ressortie
            Animation(pressed=0.0, scale=1.0, d=0.22, t="out_back").start(self)


def big_button(text, bg=GREEN, fg=CREAM, h=56, **kw):
    kw.setdefault("markup", "[font=fa]" in text)
    return GameButton(text=text, bg=bg, color=fg, font_size=fs(16), size_hint_y=None,
                      height=dp(h) + dp(5), **kw)


# ---------------------------------------------------------------- cartes et libellés
class RoundLabel(Label):
    bg = ColorProperty(TRANSPARENT)
    radius = NumericProperty(dp(16))
    border = ColorProperty(TRANSPARENT)

    def __init__(self, **kw):
        super().__init__(**kw)
        with self.canvas.before:
            self._col = Color(*self.bg)
            self._rect = RoundedRectangle(pos=self.pos, size=self.size, radius=[self.radius])
            self._bcol = Color(*self.border)
            self._line = Line(rounded_rectangle=(self.x, self.y, self.width, self.height, self.radius), width=dp(1.4))
        self.bind(pos=self._upd, size=self._upd, bg=self._upd, radius=self._upd, border=self._upd)

    def _upd(self, *a):
        self._col.rgba = self.bg
        self._rect.pos, self._rect.size, self._rect.radius = self.pos, self.size, [self.radius]
        self._bcol.rgba = self.border
        self._line.rounded_rectangle = (self.x, self.y, self.width, self.height, self.radius)


class Bar(Widget):
    value = NumericProperty(0.0)
    fill = ColorProperty(GREEN)

    def __init__(self, **kw):
        super().__init__(**kw)
        with self.canvas:
            Color(0, 0, 0, 0.35)
            self._track = RoundedRectangle(pos=self.pos, size=self.size, radius=[dp(8)])
            self._fcol = Color(*self.fill)
            self._fill = RoundedRectangle(pos=self.pos, size=(0, self.height), radius=[dp(8)])
            Color(1, 1, 1, 0.28)
            self._shine = RoundedRectangle(pos=self.pos, size=(0, 0), radius=[dp(3)])
        self.bind(pos=self._upd, size=self._upd, value=self._upd, fill=self._upd)

    def _upd(self, *a):
        self._track.pos, self._track.size = self.pos, self.size
        self._fcol.rgba = self.fill
        w = max(0, self.width * min(1.0, self.value))
        w = w if w > self.height else (self.height if w > 0 else 0)
        self._fill.pos, self._fill.size = self.pos, (w, self.height)
        self._shine.pos = (self.x + dp(6), self.y + self.height * 0.58)
        self._shine.size = (max(0, w - dp(12)), self.height * 0.22)


def fixed_label(text="", halign="left", **kw):
    l = Label(text=text, halign=halign, valign="middle", **kw)
    l.bind(size=lambda i, s: setattr(i, "text_size", s))
    return l


def flow_label(text="", pad=0, cls=Label, **kw):
    kw.setdefault("halign", "left")
    l = cls(text=text, valign="middle", size_hint_y=None, **kw)
    l.bind(width=lambda i, w: setattr(i, "text_size", (w - 2 * pad, None)))
    l.bind(texture_size=lambda i, s: setattr(i, "height", s[1] + 2 * pad + (dp(4) if pad == 0 else 0)))
    return l


def icon_label(name, size=20, color=CREAM, **kw):
    return Label(text=ICONS[name], font_name="fa", font_size=sp(size), color=color, **kw)


def pill(text, bg, fg=CREAM, size=11, h=24, w=None):
    l = RoundLabel(text=text, markup=True, bg=bg, color=fg, bold=True, font_size=sp(size),
                   size_hint=(None, None), radius=dp(h / 2))
    l.height = dp(h)
    l.width = dp(w) if w else 0
    if not w:
        l.bind(texture_size=lambda i, s: setattr(i, "width", s[0] + dp(20)))
    return l


_AR = "\u0600-\u06FF\u0750-\u077F\uFB50-\uFDFF\uFE70-\uFEFF"
_AR_RUN = re.compile(f"[{_AR}]+(?:[ \u00A0]+[{_AR}]+)*")


def rich(text):
    """Échappe le markup et affiche les passages en arabe (et le signe ﷺ) avec la police arabe."""
    text = text or ""
    out, last = [], 0
    for m in _AR_RUN.finditer(text):
        out.append(escape_markup(text[last:m.start()]))
        out.append("[font=ar]" + escape_markup(shape_arabic(m.group())) + "[/font]")
        last = m.end()
    out.append(escape_markup(text[last:]))
    return "".join(out)
