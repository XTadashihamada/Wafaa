#!/usr/bin/env python3
"""STICK-01 animated booking-tips draft reel (review-only, do not publish).
1080x1920, 28.4s, 30fps. Adapted from make-stick01-ferry-2026-12-29.py.
Voice: stick01-booking-voice-v2.wav (28.12s). Panels timed to voice.
Usage: python3 make-stick01-booking-2026-12-30.py [--sheet|--render]
"""
import math, os, subprocess, sys
import numpy as np
from PIL import Image, ImageDraw, ImageFont, ImageFilter

HERE = os.path.dirname(os.path.abspath(__file__))
W, H, FPS, DUR = 1080, 1920, 30, 28.4
S = 1.25                      # supersample factor for antialiasing
OUT = os.path.join(HERE, "stick01-booking-draft-2026-12-30.mp4")
SHEET = os.path.join(HERE, "stick01-booking-contact-sheet-2026-12-30.png")
VOICE = os.path.join(HERE, "stick01-booking-voice-v2.wav")
BACKING = os.path.join(HERE, "stick01-booking-backing-2026-12-30.wav")

# identity
OFFWHITE = (250, 247, 240); NAVY = (23, 38, 79); RED = (211, 32, 39)
WHITE = (255, 255, 255); YELLOW = (255, 201, 40); CHAR = (20, 20, 20)
BLUE = (37, 99, 235); SKY = (147, 197, 253); GRID = (214, 220, 232)
GRAY = (100, 108, 124); GOLD = (212, 164, 55)

# ---------------------------------------------------------------- fonts
_font_cache = {}
def font(kind, size):
    key = (kind, int(size * S))
    if key not in _font_cache:
        if kind == "cairo":
            f = ImageFont.truetype(os.path.join(HERE, "fonts/Cairo-Black.ttf"), key[1])
            try: f.set_variation_by_axes([900, 0])
            except Exception: pass
        elif kind == "taj":
            f = ImageFont.truetype(os.path.join(HERE, "fonts/Tajawal-Bold.ttf"), key[1])
        else:
            f = ImageFont.truetype(os.path.join(HERE, "fonts/Tajawal-Medium.ttf"), key[1])
        _font_cache[key] = f
    return _font_cache[key]

# ---------------------------------------------------------------- logo: white bg -> transparent (flood from edges)
def make_logo_transparent():
    im = Image.open(os.path.join(HERE, "logo.jpg")).convert("RGB")
    a = np.array(im).astype(int)
    h, w, _ = a.shape
    near_white = (a.min(axis=2) > 240)
    # flood fill from border through near-white only (circle outline stops it)
    from collections import deque
    seen = np.zeros((h, w), bool); dq = deque()
    for x in range(w):
        for y in (0, h - 1):
            if near_white[y, x] and not seen[y, x]: seen[y, x] = True; dq.append((y, x))
    for y in range(h):
        for x in (0, w - 1):
            if near_white[y, x] and not seen[y, x]: seen[y, x] = True; dq.append((y, x))
    while dq:
        y, x = dq.popleft()
        for dy, dx in ((1,0),(-1,0),(0,1),(0,-1)):
            ny, nx = y + dy, x + dx
            if 0 <= ny < h and 0 <= nx < w and not seen[ny, nx] and near_white[ny, nx]:
                seen[ny, nx] = True; dq.append((ny, nx))
    alpha = np.where(seen, 0, 255).astype(np.uint8)
    out = Image.fromarray(np.dstack([np.array(im), alpha]), "RGBA")
    # feather edge slightly
    al = out.split()[3].filter(ImageFilter.GaussianBlur(1.2))
    out.putalpha(al)
    bbox = out.getbbox()
    if bbox: out = out.crop(bbox)
    out.save(os.path.join(HERE, "logo-transparent-2026-12-29.png"))
    return out

LOGO = make_logo_transparent()

# ---------------------------------------------------------------- easing / math
def clamp(v, a=0.0, b=1.0): return max(a, min(b, v))
def lerp(a, b, k): return a + (b - a) * k
def ease_out(k): k = clamp(k); return 1 - (1 - k) ** 3
def ease_inout(k): k = clamp(k); return k * k * (3 - 2 * k)
def pop(k):  # overshoot
    k = clamp(k); c = 1.9
    return 1 + (c + 1) * (k - 1) ** 3 + c * (k - 1) ** 2
def seg(t, a, b): return clamp((t - a) / (b - a)) if b > a else 1.0
def bounce_drop(k):  # 0..1 fall with bounce settle
    k = clamp(k)
    if k < 0.55: return (k / 0.55) ** 2
    u = (k - 0.55) / 0.45
    return 1 - 0.18 * math.sin(u * math.pi * 2.2) * (1 - u) ** 2

# ---------------------------------------------------------------- scaled draw wrapper
class C:
    def __init__(self, img): self.d = ImageDraw.Draw(img, "RGBA")
    def _p(self, pts): return [(x * S, y * S) for x, y in pts]
    def line(self, pts, fill, width=4, joint="curve"):
        self.d.line(self._p(pts), fill=fill, width=max(1, int(width * S)), joint=joint)
    def ellipse(self, box, fill=None, outline=None, width=3):
        self.d.ellipse([v * S for v in box], fill=fill, outline=outline, width=max(1, int(width * S)))
    def circle(self, cx, cy, r, fill=None, outline=None, width=3):
        self.ellipse([cx - r, cy - r, cx + r, cy + r], fill, outline, width)
    def rect(self, box, fill=None, outline=None, width=3):
        self.d.rectangle([v * S for v in box], fill=fill, outline=outline, width=max(1, int(width * S)))
    def rrect(self, box, rad, fill=None, outline=None, width=3):
        self.d.rounded_rectangle([v * S for v in box], radius=rad * S, fill=fill,
                                 outline=outline, width=max(1, int(width * S)))
    def poly(self, pts, fill=None, outline=None, width=3):
        self.d.polygon(self._p(pts), fill=fill, outline=outline, width=max(1, int(width * S)))
    def arc(self, box, a0, a1, fill, width=4):
        self.d.arc([v * S for v in box], a0, a1, fill=fill, width=max(1, int(width * S)))
    def text(self, xy, s, fnt, fill, anchor="ma"):
        self.d.text((xy[0] * S, xy[1] * S), s, font=fnt, fill=fill, anchor=anchor,
                    direction="rtl", language="ar")
    def textlen(self, s, fnt):
        return self.d.textlength(s, font=fnt, direction="rtl", language="ar") / S

def rgba(col, a=255): return col + (int(a),)

# ---------------------------------------------------------------- background
def background(img, accent=BLUE, circle_xy=(880, 420), circle_r=330):
    img.paste(Image.new("RGB", img.size, OFFWHITE), (0, 0))
    c = C(img)
    c.circle(circle_xy[0], circle_xy[1], circle_r, fill=rgba(accent, 26))
    c.circle(circle_xy[0], circle_xy[1], circle_r * 0.72, fill=rgba(accent, 22))
    for gx in range(45, W, 90):
        for gy in range(45, H, 90):
            c.circle(gx, gy, 3.2, fill=rgba(GRID, 150))
    return c

def ground(c, y=1460, col=NAVY):
    c.line([(60, y), (1020, y)], rgba(col, 255), 6)
    for x in range(90, 1020, 120):
        c.line([(x, y + 16), (x + 46, y + 16)], rgba(GRAY, 110), 5)

# ---------------------------------------------------------------- word-by-word headline
def headline(c, words, y, t, t0, size=92, stagger=0.16, align_cx=W // 2, line_gap=None):
    """words: list of lines; each line list of (word, color) or (word,color,'pill').
    First word of a line is rightmost (RTL). Returns bottom y."""
    f = font("cairo", size)
    lh = line_gap or int(size * 1.32)
    idx = 0
    for line in words:
        widths = [c.textlen(w[0], f) for w in line]
        gap = size * 0.34
        total = sum(widths) + gap * (len(line) - 1)
        x = align_cx + total / 2          # right edge
        for (w, col, *rest), wd in zip(line, widths):
            k = pop(seg(t, t0 + idx * stagger, t0 + idx * stagger + 0.34))
            idx += 1
            if k <= 0.01:
                x -= wd + gap; continue
            cx = x - wd / 2
            fs = max(10, int(size * (0.55 + 0.45 * k)))
            ff = font("cairo", fs)
            wwd = c.textlen(w, ff)
            cy = y + size * 0.62
            if rest and rest[0] == "pill":
                pad_x, pad_y = size * 0.30, size * 0.16
                c.rrect([cx - wwd/2 - pad_x, cy - fs*0.48 - pad_y, cx + wwd/2 + pad_x, cy + fs*0.79 + pad_y],
                        (fs * 0.62 + pad_y), fill=rgba(NAVY))
                c.text((cx, cy - fs * 0.62), w, ff, rgba(col))
            else:
                c.text((cx, cy - fs * 0.62), w, ff, rgba(col))
            x -= wd + gap
        y += lh
    return y

def subline(c, s, y, t, t0, size=52, col=NAVY, cx=W // 2):
    k = ease_out(seg(t, t0, t0 + 0.45))
    if k <= 0: return y
    c.text((cx, y + (1 - k) * 26), s, font("taj", size), rgba(col, 255 * k))
    return y + int(size * 1.4)

# ---------------------------------------------------------------- STICK-01 character
def limb(c, p0, ang, l1, bend, l2, width, col=CHAR):
    """ang: 0=down, + = forward(right). bend added to ang for second segment."""
    p1 = (p0[0] + math.sin(ang) * l1, p0[1] + math.cos(ang) * l1)
    a2 = ang + bend
    p2 = (p1[0] + math.sin(a2) * l2, p1[1] + math.cos(a2) * l2)
    c.line([p0, p1, p2], rgba(col), width)
    c.circle(p0[0], p0[1], width / 2, fill=rgba(col))
    c.circle(p1[0], p1[1], width / 2, fill=rgba(col))
    c.circle(p2[0], p2[1], width / 2, fill=rgba(col))
    return p1, p2

def draw_char(c, cx, gy, h, t, pose):
    """pose dict: lean, bob, armL(ang,bend), armR, legL, legR, expr, face(-1..1),
    scarf('hang'|'flutter'|'up'), scarf_dir, head_tilt, squash"""
    lean = pose.get("lean", 0.0); bob = pose.get("bob", 0.0)
    squash = pose.get("squash", 1.0)
    hip = (cx, gy - 0.47 * h * squash + bob)
    sh_y = gy - 0.76 * h * squash + bob
    sh = (cx + math.sin(lean) * 0.30 * h, sh_y)
    r = 0.158 * h
    tilt = pose.get("head_tilt", 0.0)
    head = (sh[0] + math.sin(lean + tilt) * r * 0.55, sh_y - r * 0.88)
    lw = 0.082 * h; aw = 0.068 * h
    # back limbs (slightly lighter for depth)
    back = (52, 52, 56)
    legL = pose.get("legL", (0.06, 0.02)); legR = pose.get("legR", (-0.06, 0.02))
    armL = pose.get("armL", (0.18, -0.25)); armR = pose.get("armR", (-0.18, -0.25))
    hipL = (hip[0] - 0.055 * h, hip[1]); hipR = (hip[0] + 0.055 * h, hip[1])
    shL = (sh[0] - 0.13 * h, sh[1] + 0.02 * h); shR = (sh[0] + 0.13 * h, sh[1] + 0.02 * h)
    _, footL = limb(c, hipL, legL[0], 0.235 * h, legL[1], 0.235 * h, lw, back)
    # scarf tail behind body when fluttering
    scarf = pose.get("scarf", "hang"); sdir = pose.get("scarf_dir", -1)
    neck = (sh[0], sh_y + 0.015 * h)
    if scarf in ("flutter", "up"):
        pts_top, pts_bot = [], []
        L = 0.52 * h if scarf == "flutter" else 0.40 * h
        for i in range(9):
            u = i / 8
            wave = math.sin(t * 14 - u * 5.2) * 0.045 * h * u
            if scarf == "flutter":
                x = neck[0] + sdir * L * u
                y = neck[1] + 0.10 * h * u + wave - 0.05 * h * math.sin(u * math.pi)
            else:
                x = neck[0] + sdir * L * 0.55 * u
                y = neck[1] - L * 0.85 * u + wave
            wdt = 0.105 * h * (1 - 0.35 * u)
            pts_top.append((x, y - wdt / 2)); pts_bot.append((x, y + wdt / 2))
        c.poly(pts_top + pts_bot[::-1], fill=rgba(BLUE))
        ex, ey = pts_top[-1][0], (pts_top[-1][1] + pts_bot[-1][1]) / 2
        for k in (-1, 0, 1):
            c.line([(ex, ey + k * 0.03 * h), (ex + sdir * 0.05 * h, ey + k * 0.045 * h)], rgba(BLUE), 0.02 * h)
    # torso (filled, tapered, leaning)
    tw_top, tw_bot = 0.175 * h, 0.135 * h
    torso = [(sh[0] - tw_top, sh[1]), (sh[0] + tw_top, sh[1]),
             (hip[0] + tw_bot, hip[1] + 0.03 * h), (hip[0] - tw_bot, hip[1] + 0.03 * h)]
    c.poly(torso, fill=rgba(CHAR))
    c.circle(sh[0], sh[1], tw_top * 0.92, fill=rgba(CHAR))
    c.circle(hip[0], hip[1], tw_bot, fill=rgba(CHAR))
    _, footR = limb(c, hipR, legR[0], 0.235 * h, legR[1], 0.235 * h, lw, CHAR)
    # feet
    for f in (footL, footR):
        c.line([(f[0] - 0.02 * h, f[1]), (f[0] + 0.085 * h, f[1])], rgba(CHAR), lw * 0.8)
    _, handL = limb(c, shL, armL[0], 0.215 * h, armL[1], 0.205 * h, aw, back)
    _, handR = limb(c, shR, armR[0], 0.215 * h, armR[1], 0.205 * h, aw, CHAR)
    # head
    c.circle(head[0], head[1], r, fill=rgba(WHITE), outline=rgba(CHAR), width=max(4, 0.026 * h))
    # scarf wrap + hanging tail
    wrap_y = head[1] + r * 0.86
    c.poly([(head[0] - r * 0.98, wrap_y - 0.028 * h), (head[0] + r * 0.98, wrap_y - 0.028 * h),
            (sh[0] + 0.16 * h, wrap_y + 0.075 * h), (sh[0] - 0.16 * h, wrap_y + 0.075 * h)], fill=rgba(BLUE))
    if scarf == "hang":
        sway = math.sin(t * 2.6) * 0.02 * h + pose.get("scarf_sway", 0)
        tx = sh[0] + 0.045 * h
        top = wrap_y + 0.05 * h; ln = 0.30 * h
        pts = [(tx - 0.046 * h, top), (tx + 0.046 * h, top),
               (tx + 0.04 * h + sway, top + ln), (tx - 0.04 * h + sway, top + ln)]
        c.poly(pts, fill=rgba(BLUE))
        for k in (-0.03, 0, 0.03):
            c.line([(tx + k * h + sway, top + ln), (tx + k * h + sway, top + ln + 0.035 * h)], rgba(BLUE), 0.018 * h)
    # face
    expr = pose.get("expr", "smile"); face = pose.get("face", 0.35)
    blink = 1.0
    bt = (t * 0.55 + pose.get("blink_off", 0.3)) % 1.0
    if bt > 0.965: blink = 0.12
    ex_off = face * r * 0.34; eye_y = head[1] - r * 0.08; eye_dx = r * 0.36
    ew = max(3.5, 0.030 * h)
    for sgn in (-1, 1):
        ex = head[0] + ex_off + sgn * eye_dx
        if expr == "happy":
            c.arc([ex - r*0.17, eye_y - r*0.16, ex + r*0.17, eye_y + r*0.20], 200, 340, rgba(CHAR), ew)
        elif expr == "wide":
            c.circle(ex, eye_y, r * 0.20, fill=rgba(WHITE), outline=rgba(CHAR), width=ew * 0.7)
            c.circle(ex + face * r * 0.06, eye_y, r * 0.085, fill=rgba(CHAR))
        else:
            c.ellipse([ex - ew*0.62, eye_y - ew*1.05*blink, ex + ew*0.62, eye_y + ew*1.05*blink], fill=rgba(CHAR))
    # brows
    by = eye_y - r * 0.42
    if expr in ("worried", "puzzled"):
        c.line([(head[0]+ex_off-eye_dx-r*0.16, by+r*0.10), (head[0]+ex_off-eye_dx+r*0.14, by-r*0.06)], rgba(CHAR), ew*0.8)
        c.line([(head[0]+ex_off+eye_dx-r*0.14, by-r*0.06), (head[0]+ex_off+eye_dx+r*0.16, by+r*0.10)], rgba(CHAR), ew*0.8)
    elif expr in ("wide", "grin", "happy"):
        for sgn in (-1, 1):
            ex = head[0] + ex_off + sgn * eye_dx
            c.arc([ex - r*0.18, by - r*0.14, ex + r*0.18, by + r*0.16], 205, 335, rgba(CHAR), ew*0.8)
    # mouth
    mx, my = head[0] + ex_off, head[1] + r * 0.38
    if expr == "o":
        c.ellipse([mx - r*0.14, my - r*0.16, mx + r*0.14, my + r*0.20], fill=rgba(CHAR))
    elif expr in ("grin", "happy"):
        c.pieslice_mouth(mx, my, r)
    elif expr in ("worried", "puzzled"):
        pts = [(mx - r*0.26 + i * r*0.13, my + (r*0.07 if i % 2 else -r*0.02)) for i in range(5)]
        c.line(pts, rgba(CHAR), ew * 0.85)
    else:
        c.arc([mx - r*0.30, my - r*0.30, mx + r*0.30, my + r*0.26], 25, 155, rgba(CHAR), ew)

def _pieslice_mouth(self, mx, my, r):
    self.d.pieslice([(mx - r*0.34) * S, (my - r*0.30) * S, (mx + r*0.34) * S, (my + r*0.42) * S],
                    15, 165, fill=rgba(CHAR))
    self.d.rectangle([(mx - r*0.30) * S, (my - r*0.02) * S, (mx + r*0.30) * S, (my + r*0.10) * S],
                     fill=rgba(WHITE))
C.pieslice_mouth = _pieslice_mouth

def walk_pose(t, speed=2.2, amp=0.55, arm_amp=0.5, lean=0.06, expr="smile", scarf="flutter", face=0.6):
    ph = t * speed * math.pi
    s1, s2 = math.sin(ph), math.sin(ph + math.pi)
    return dict(lean=lean, bob=-abs(math.cos(ph)) * 14, expr=expr, scarf=scarf, face=face,
                legR=(amp * s1, -0.55 * max(0, -s1) - 0.08), legL=(amp * s2, -0.55 * max(0, -s2) - 0.08),
                armR=(-arm_amp * s1, -0.5), armL=(-arm_amp * s2, -0.5))

def run_pose(t, expr="grin"):
    ph = t * 3.4 * math.pi
    s1, s2 = math.sin(ph), math.sin(ph + math.pi)
    return dict(lean=0.34, bob=-abs(math.cos(ph)) * 22, expr=expr, scarf="flutter", face=0.75,
                legR=(0.95 * s1, -1.15 * max(0, -s1) - 0.15), legL=(0.95 * s2, -1.15 * max(0, -s2) - 0.15),
                armR=(-0.85 * s1 + 0.3, -1.5), armL=(-0.85 * s2 + 0.3, -1.5))

# ---------------------------------------------------------------- props
def draw_ferry(c, x, y, scale, t, horn=False):
    """x,y = waterline center. scale ~1 => ~560 wide."""
    s = scale
    # wake + waves
    for i in range(4):
        wx = x - (300 + i * 70) * s + math.sin(t * 3 + i) * 8
        c.arc([wx - 60*s, y + 6 + i*16*s, wx + 60*s, y + 40*s + i*16*s], 15, 165, rgba(BLUE, 160 - i*30), 6*s)
    hull = [(x-300*s, y-70*s), (x+250*s, y-70*s), (x+320*s, y-150*s), (x+300*s, y-20*s),
            (x+210*s, y+18*s), (x-230*s, y+18*s), (x-300*s, y-20*s)]
    c.poly(hull, fill=rgba(NAVY))
    c.poly([(x-300*s, y-70*s), (x+250*s, y-70*s), (x+262*s, y-92*s), (x-288*s, y-92*s)], fill=rgba(RED))
    # decks
    c.rrect([x-250*s, y-190*s, x+210*s, y-92*s], 14*s, fill=rgba(WHITE), outline=rgba(NAVY), width=5*s)
    c.rrect([x-190*s, y-268*s, x+130*s, y-190*s], 14*s, fill=rgba(WHITE), outline=rgba(NAVY), width=5*s)
    for i in range(7):
        wx = x - 215*s + i * 62*s
        c.rrect([wx, y-168*s, wx+36*s, y-118*s], 8*s, fill=rgba(SKY))
    for i in range(5):
        wx = x - 155*s + i * 58*s
        c.rrect([wx, y-246*s, wx+34*s, y-208*s], 8*s, fill=rgba(SKY))
    # funnel + mast
    c.poly([(x-150*s, y-268*s), (x-88*s, y-268*s), (x-96*s, y-352*s), (x-142*s, y-352*s)], fill=rgba(RED))
    c.rect([x-144*s, y-352*s, x-94*s, y-330*s], fill=rgba(NAVY))
    c.line([(x+170*s, y-190*s), (x+170*s, y-330*s)], rgba(NAVY), 7*s)
    c.poly([(x+170*s, y-330*s), (x+232*s, y-312*s), (x+170*s, y-292*s)], fill=rgba(BLUE))
    # portholes
    for i in range(6):
        c.circle(x - 190*s + i*72*s, y - 38*s, 11*s, fill=rgba(YELLOW))
    if horn:
        for i in range(3):
            rr = (40 + i * 34 + (t * 90) % 34) * s
            c.arc([x-120*s-rr, y-380*s-rr*0.7, x-120*s+rr, y-380*s+rr*0.7], 200, 320, rgba(RED, 200-i*55), 7*s)

def waves(c, y, t, col=BLUE, amp=10, wl=150, alpha=170, width=6, x0=40, x1=1040):
    pts = []
    x = x0
    while x <= x1:
        pts.append((x, y + math.sin((x / wl) * math.pi * 2 + t * 2.6) * amp)); x += 18
    c.line(pts, rgba(col, alpha), width)

def draw_suitcase(c, x, gy, t, rolling=True, scale=1.0):
    k = scale
    wdt, hgt = 150 * k, 196 * k
    y = gy - hgt - 26 * k
    c.line([(x - 34*k, y), (x - 34*k, y - 74*k), (x + 34*k, y - 74*k), (x + 34*k, y)], rgba(CHAR), 11*k)
    c.rrect([x - wdt/2, y, x + wdt/2, y + hgt], 26*k, fill=rgba(RED), outline=rgba(NAVY), width=6*k)
    c.line([(x, y + 8*k), (x, y + hgt - 8*k)], rgba(WHITE, 200), 7*k)
    c.rrect([x - wdt/2 + 18*k, y + 34*k, x - 16*k, y + 84*k], 10*k, fill=rgba(YELLOW))
    c.circle(x + 38*k, y + 128*k, 24*k, fill=rgba(WHITE))
    c.text((x + 38*k, y + 108*k), "✈", font("taj", int(34*k)), rgba(NAVY))
    for sgn in (-1, 1):
        wx = x + sgn * 46 * k
        c.circle(wx, gy - 16*k, 17*k, fill=rgba(CHAR))
        c.circle(wx, gy - 16*k, 6*k, fill=rgba(WHITE))
        if rolling:
            a = t * 9
            c.line([(wx, gy - 16*k), (wx + math.cos(a) * 13*k, gy - 16*k + math.sin(a) * 13*k)], rgba(WHITE), 4*k)

def draw_box(c, cx, cy, wdt, hgt, label_lines, col, rot=0.0, squash=1.0):
    hgt2 = hgt * squash
    # simple rotation around center for corners
    def R(px, py):
        ca, sa = math.cos(rot), math.sin(rot)
        return (cx + px * ca - py * sa, cy + px * sa + py * ca)
    corners = [R(-wdt/2, -hgt2/2), R(wdt/2, -hgt2/2), R(wdt/2, hgt2/2), R(-wdt/2, hgt2/2)]
    c.poly(corners, fill=rgba((219, 231, 250)), outline=rgba(NAVY), width=8)
    # tape cross
    c.line([R(0, -hgt2/2), R(0, hgt2/2)], rgba(col, 235), 20)
    c.line([R(-wdt/2, -hgt2/2 + 34), R(wdt/2, -hgt2/2 + 34)], rgba(col, 120), 8)
    # label plate
    plate = [R(-wdt/2 + 20, -hgt2/2 + 52), R(wdt/2 - 20, -hgt2/2 + 52),
             R(wdt/2 - 20, hgt2/2 - 20), R(-wdt/2 + 20, hgt2/2 - 20)]
    c.poly(plate, fill=rgba(OFFWHITE), outline=rgba(col), width=5)
    f = font("taj", 56)
    ty = cy - hgt2/2 + 60
    for ln in label_lines:
        c.text((cx, ty), ln, f, rgba(NAVY)); ty += 72

def check_badge(c, cx, cy, r, k, col=BLUE, bg=WHITE):
    k = clamp(k)
    if k <= 0: return
    if bg: c.circle(cx, cy, r, fill=rgba(bg))
    # arc draw-on
    sweep = 360 * min(1, k * 1.5)
    steps = max(2, int(sweep / 12))
    pts = []
    for i in range(steps + 1):
        a = math.radians(-90 + sweep * i / steps)
        pts.append((cx + math.cos(a) * r, cy + math.sin(a) * r))
    c.line(pts, rgba(col), max(6, r * 0.16))
    kk = clamp((k - 0.45) / 0.55)
    if kk > 0:
        p0 = (cx - r * 0.48, cy + r * 0.02); p1 = (cx - r * 0.13, cy + r * 0.40); p2 = (cx + r * 0.52, cy - r * 0.38)
        if kk < 0.4:
            u = kk / 0.4; end = (lerp(p0[0], p1[0], u), lerp(p0[1], p1[1], u))
            c.line([p0, end], rgba(col), max(6, r * 0.17))
        else:
            u = (kk - 0.4) / 0.6; end = (lerp(p1[0], p2[0], u), lerp(p1[1], p2[1], u))
            c.line([p0, p1, end], rgba(col), max(6, r * 0.17))

def speed_lines(c, t, y0, y1, n=9, col=GRAY):
    for i in range(n):
        y = y0 + (y1 - y0) * (i / max(1, n - 1)) + math.sin(i * 7.3) * 22
        x = ((i * 263 - t * 1500) % 1300) - 120
        ln = 90 + (i % 3) * 55
        c.line([(x, y), (x + ln, y)], rgba(col, 120), 7)

def confetti(c, t, t0, n=46):
    cols = [NAVY, RED, BLUE, YELLOW]
    for i in range(n):
        seed = i * 137.5
        x = (seed * 7.3) % W + math.sin(t * 2 + i) * 26
        fall = ((t - t0) * (150 + (i % 5) * 42) + seed) % (H * 0.92)
        y = fall - 40
        rot = t * (2 + (i % 4)) + i
        wdt, hgt = 20, 11
        ca, sa = math.cos(rot), math.sin(rot)
        pts = [(x + dx * ca - dy * sa, y + dx * sa + dy * ca)
               for dx, dy in ((-wdt/2, -hgt/2), (wdt/2, -hgt/2), (wdt/2, hgt/2), (-wdt/2, hgt/2))]
        c.poly(pts, fill=rgba(cols[i % 4], 225))

# ---------------------------------------------------------------- scenes
# Panels timed to voice v2 (28.12s):
# 1 hook 0-3.05 | 2 passport 3.05-6.80 | 3 exit/re-entry 6.80-9.80
# 4 weight 9.80-14.30 | 5 Umrah visa+Nusuk 14.30-19.25 | 6 finale 19.25-28.40
BOUNDS = [0, 3.05, 6.80, 9.80, 14.30, 19.25, 28.40]
TRANSITIONS = BOUNDS[1:-1]

def number_badge(c, n, cx=905, cy=640, k=1.0):
    k = pop(k)
    if k <= 0.02: return
    r = 74 * k
    c.circle(cx, cy, r, fill=rgba(RED), outline=rgba(WHITE), width=8)
    c.text((cx, cy - 70 * k), str(n), font("cairo", max(12, int(92 * k))), rgba(WHITE))

def draw_passport(c, cx, cy, wdt=360, hgt=500, label="جواز سفر", sub="ساري"):
    c.rrect([cx - wdt/2, cy - hgt/2, cx + wdt/2, cy + hgt/2], min(30, wdt*0.1),
            fill=rgba(NAVY), outline=rgba(CHAR), width=6)
    c.rrect([cx - wdt/2 + wdt*0.055, cy - hgt/2 + wdt*0.055, cx + wdt/2 - wdt*0.055, cy + hgt/2 - wdt*0.055], min(22, wdt*0.08),
            outline=rgba(GOLD), width=4)
    ey = cy - hgt * 0.18
    c.circle(cx, ey, wdt * 0.20, outline=rgba(GOLD), width=6)
    c.arc([cx - wdt*0.20, ey - wdt*0.20, cx + wdt*0.20, ey + wdt*0.20], 90, 270, rgba(GOLD), 4)
    c.line([(cx - wdt*0.20, ey), (cx + wdt*0.20, ey)], rgba(GOLD), 4)
    c.text((cx, cy + hgt * 0.10), label, font("cairo", int(wdt * 0.19)), rgba(GOLD))
    if sub:
        c.text((cx, cy + hgt * 0.10 + wdt * 0.27), sub, font("taj", int(wdt * 0.155)), rgba(WHITE))

def draw_phone(c, cx, cy, wdt=210, hgt=400, rot=0.0):
    def R(px, py):
        ca, sa = math.cos(rot), math.sin(rot)
        return (cx + px * ca - py * sa, cy + px * sa + py * ca)
    c.poly([R(-wdt/2, -hgt/2), R(wdt/2, -hgt/2), R(wdt/2, hgt/2), R(-wdt/2, hgt/2)],
           fill=rgba(CHAR), outline=rgba(NAVY), width=5)
    c.poly([R(-wdt/2+16, -hgt/2+34), R(wdt/2-16, -hgt/2+34),
            R(wdt/2-16, hgt/2-44), R(-wdt/2+16, hgt/2-44)], fill=rgba(SKY, 235))
    # plane glyph + lines on screen
    c.text((cx, cy - hgt*0.30), "✈", font("taj", 74), rgba(NAVY))
    for i in range(3):
        ly = cy - hgt*0.02 + i * 52
        c.line([(cx - wdt/2 + 38, ly), (cx + wdt/2 - 38 - (i % 2) * 46, ly)], rgba(WHITE, 235), 13)
    c.circle(cx, cy + hgt/2 - 22, 10, fill=rgba(WHITE))

def scene1(img, t):
    lt = t
    c = background(img, BLUE, (880, 380), 320)
    ground(c, 1460)
    gy = 1460
    # ticket (right, tilted) pops in
    tk = pop(seg(lt, 0.55, 1.05))
    if tk > 0.02:
        cx, cy, tw, th, rot = 752, 1135, 480 * tk, 262 * tk, -0.07
        def R(px, py):
            ca, sa = math.cos(rot), math.sin(rot)
            return (cx + px * ca - py * sa, cy + px * sa + py * ca)
        c.poly([R(-tw/2, -th/2), R(tw/2, -th/2), R(tw/2, th/2), R(-tw/2, th/2)],
               fill=rgba(WHITE), outline=rgba(NAVY), width=6)
        c.poly([R(-tw/2, -th/2), R(tw/2, -th/2), R(tw/2, -th/2 + 66*tk), R(-tw/2, -th/2 + 66*tk)],
               fill=rgba(BLUE))
        c.text((cx, cy - th/2 + 6*tk), "تذكرة سفر", font("cairo", max(12, int(46*tk))), rgba(WHITE))
        c.text((cx + 150*tk, cy - 18*tk), "✈", font("taj", max(12, int(76*tk))), rgba(RED))
        for i in range(2):
            ly = cy + (6 + i*52) * tk
            c.line([(cx - tw/2 + 36*tk, ly), (cx + 58*tk, ly)], rgba(GRID), max(3, 14*tk))
        # perforation + barcode
        for i in range(6):
            yy = cy - th/2 + (22 + i*42) * tk
            c.circle(cx + 118*tk, yy, 6*tk, fill=rgba(GRID))
        for i in range(7):
            bx = cx + (152 + i*18) * tk
            c.line([(bx, cy + 22*tk), (bx, cy + 96*tk)], rgba(CHAR), max(2, (7 if i % 2 else 4)*tk))
    # phone beside character
    pk = pop(seg(lt, 1.15, 1.6))
    if pk > 0.02:
        draw_phone(c, 436, 1115 + math.sin(t*2.6)*8, 178*pk, 340*pk, rot=0.06)
    # character walks in, then points at the big 3
    if lt < 1.0:
        cx = lerp(-90, 300, ease_out(seg(lt, 0, 1.0)))
        draw_char(c, cx, gy, 560, t, walk_pose(t, speed=2.4, amp=0.5, expr="smile"))
    else:
        u = pop(seg(lt, 1.55, 2.0))
        pose = dict(expr="grin", face=0.7, scarf="flutter", scarf_dir=-1,
                    armR=(lerp(0.3, 2.15, u), lerp(-0.4, -0.35, u)),
                    armL=(-0.55, -0.9), legR=(0.14, 0.05), legL=(-0.14, 0.05),
                    bob=math.sin(t*4.5)*6)
        draw_char(c, 300, gy, 560, t, pose)
    # big 3
    number_badge(c, 3, cx=845, cy=665, k=seg(lt, 1.7, 2.15))
    # sparkles round the 3
    if lt > 2.0:
        for i in range(4):
            a = t*2.2 + i*1.57
            sx, sy = 845 + math.cos(a)*118, 665 + math.sin(a)*104
            c.line([(sx-15, sy), (sx+15, sy)], rgba(GOLD), 7)
            c.line([(sx, sy-15), (sx, sy+15)], rgba(GOLD), 7)
    headline(c, [[("قبل", NAVY), ("ما", NAVY), ("تحجز", NAVY)],
                 [("تذكرتك..", RED)]], 235, t, 0.15, size=106)
    subline(c, "في 3 حاجات بتفرق", 545, t, 1.55, size=58, col=NAVY, cx=430)
    return c

def scene2(img, t):
    lt = t - BOUNDS[1]
    c = background(img, BLUE, (880, 400), 310)
    ground(c, 1460)
    gy = 1460
    # passport slides/pops in right
    pk = pop(seg(lt, 0.45, 1.0))
    if pk > 0.02:
        wdt, hgt = 380*pk, 530*pk
        draw_passport(c, 700, 1080 + math.sin(t*2.2)*7, wdt, hgt)
        check_badge(c, 700 + wdt/2 - 4, 1080 - hgt/2 + 4, 58, seg(lt, 1.7, 2.35), col=BLUE)
    # validity calendar chip under passport
    ck = pop(seg(lt, 2.15, 2.6))
    if ck > 0.02:
        cw, ch = 430*ck, 104*ck
        c.rrect([700-cw/2, 1408-ch/2, 700+cw/2, 1408+ch/2], ch/2, fill=rgba(WHITE), outline=rgba(BLUE), width=5)
        c.text((700, 1408 - 36*ck), "صلاحية كافية", font("taj", max(12, int(50*ck))), rgba(NAVY))
    number_badge(c, 1, cx=150, cy=660, k=seg(lt, 0.15, 0.55))
    # character points at passport, then thumbs-up-ish celebrate
    if lt < 2.3:
        pose = dict(expr="smile", face=0.8, scarf="hang", lean=0.10, head_tilt=0.16,
                    armR=(1.45 + math.sin(t*6)*0.06, -0.30), armL=(-0.40, -1.0),
                    legR=(0.10, 0.04), legL=(-0.12, 0.06), bob=math.sin(t*2.8)*6)
    else:
        u = pop(seg(lt, 2.3, 2.75))
        pose = dict(expr="happy", face=0.6, scarf="up", scarf_dir=-1,
                    armR=(lerp(1.45, 2.55, u), lerp(-0.30, -0.85, u)), armL=(-0.7, -0.8),
                    legR=(0.16, 0.05), legL=(-0.16, 0.05),
                    bob=-abs(math.sin((lt-2.3)*5.5))*26)
    draw_char(c, 300, gy, 600, t, pose)
    headline(c, [[("الأولى:", NAVY), ("الجواز", NAVY)],
                 [("ساري", YELLOW, "pill")]], 215, t, BOUNDS[1] + 0.15, size=100, line_gap=182)
    subline(c, "وصلاحيته كافية", 630, t, BOUNDS[1] + 1.15, size=56, col=GRAY, cx=470)
    return c

def scene3(img, t):
    lt = t - BOUNDS[2]
    c = background(img, RED, (860, 420), 300)
    ground(c, 1460)
    gy = 1460
    # circular exit / re-entry arrows (right)
    ak = ease_out(seg(lt, 0.35, 1.0))
    if ak > 0:
        cx, cy, r = 728, 1085, 202
        # top arc (exit, red) sweeping clockwise, bottom arc (return, blue)
        for a0, sweep, col in ((-160, 235*ak, RED), (20, 235*ak, BLUE)):
            steps = max(2, int(abs(sweep)/8))
            pts = []
            for i in range(steps+1):
                a = math.radians(a0 + sweep*i/steps)
                pts.append((cx + math.cos(a)*r, cy + math.sin(a)*r))
            c.line(pts, rgba(col), 30)
            # arrowhead at end
            ae = math.radians(a0 + sweep)
            ex, ey = cx + math.cos(ae)*r, cy + math.sin(ae)*r
            tang = ae + math.pi/2
            for da in (2.55, -2.55):
                c.line([(ex, ey), (ex + math.cos(tang+da)*74, ey + math.sin(tang+da)*74)], rgba(col), 26)
        if ak > 0.55:
            c.text((cx, cy - 108), "خروج", font("cairo", 72), rgba(RED))
            c.text((cx, cy + 6), "وعودة", font("cairo", 72), rgba(BLUE))
        check_badge(c, cx + r - 6, cy - r + 6, 54, seg(lt, 1.75, 2.35), col=BLUE)
    number_badge(c, 2, cx=128, cy=762, k=seg(lt, 0.1, 0.5))
    pose = dict(expr="grin" if lt > 1.6 else "smile", face=0.8, scarf="hang", lean=0.10,
                head_tilt=0.14, armR=(1.22 + math.sin(t*6)*0.06, -0.55), armL=(-0.40, -1.0),
                legR=(0.10, 0.04), legL=(-0.12, 0.06), bob=math.sin(t*2.8)*6)
    draw_char(c, 300, gy, 600, t, pose)
    headline(c, [[("التانية:", NAVY)],
                 [("الخروج", NAVY), ("والعودة", RED)]], 230, t, BOUNDS[2] + 0.12, size=102)
    subline(c, "لو إنت مقيم، راجعها قبل الحجز", 565, t, BOUNDS[2] + 0.9, size=54, col=GRAY, cx=500)
    return c

def scene4(img, t):
    lt = t - BOUNDS[3]
    c = background(img, BLUE, (880, 400), 310)
    ground(c, 1460)
    gy = 1460
    # scale platform (right) + suitcase drops onto it
    sx = 710
    c.rrect([sx-265, 1318, sx+265, 1396], 26, fill=rgba(NAVY))
    c.rrect([sx-150, 1340, sx+150, 1382], 14, fill=rgba(WHITE))
    c.text((sx, 1342), "الوزن المسموح", font("taj", 34), rgba(NAVY))
    for fx in (sx-205, sx+205):
        c.rrect([fx-42, 1396, fx+42, 1436], 10, fill=rgba(CHAR))
    dk = seg(lt, 0.55, 1.25)
    if dk > 0:
        drop_y = lerp(1010, 1318, bounce_drop(dk))
        draw_suitcase(c, sx, drop_y, t, rolling=False, scale=1.65)
    check_badge(c, sx + 205, 918, 56, seg(lt, 2.5, 3.15), col=BLUE)
    # crossed-out extra coins (no extra payment at airport)
    kk = pop(seg(lt, 2.9, 3.35))
    if kk > 0.02:
        for i, (ox, oy) in enumerate(((0, 0), (86, 30), (40, -52))):
            cx, cy = 918 + ox*kk, 1172 + oy*kk
            c.circle(cx, cy, 44*kk, fill=rgba(YELLOW), outline=rgba(GOLD), width=6)
            c.text((cx, cy - 34*kk), "ريال", font("taj", max(10, int(30*kk))), rgba(NAVY))
        c.line([(862, 1088), (1022, 1268)], rgba(RED, 235), 20)
        c.line([(1022, 1088), (862, 1268)], rgba(RED, 235), 20)
    # character: worried at scale, relieved after check
    if lt < 2.5:
        pose = dict(expr="worried", face=0.8, scarf="hang", lean=0.12, head_tilt=0.20,
                    armR=(0.85, -1.9), armL=(-0.35, -1.1),
                    legR=(0.10, 0.04), legL=(-0.12, 0.06), bob=math.sin(t*3.2)*5)
    else:
        u = pop(seg(lt, 2.5, 2.95))
        pose = dict(expr="happy", face=0.6, scarf="up", scarf_dir=-1,
                    armR=(lerp(0.85, 2.55, u), lerp(-1.9, -0.85, u)), armL=(-0.7, -0.8),
                    legR=(0.16, 0.05), legL=(-0.16, 0.05),
                    bob=-abs(math.sin((lt-2.5)*5.5))*26)
    draw_char(c, 295, gy, 600, t, pose)
    number_badge(c, 3, cx=128, cy=762, k=seg(lt, 0.1, 0.5))
    headline(c, [[("التالتة:", NAVY), ("الوزن", NAVY)],
                 [("المسموح", RED)]], 230, t, BOUNDS[3] + 0.12, size=102)
    subline(c, "عشان ما تدفع زيادة في المطار", 560, t, BOUNDS[3] + 1.6, size=54, col=GRAY, cx=500)
    return c

def draw_kaaba(c, cx, cy, s=1.0):
    wdt, hgt = 150*s, 128*s
    c.poly([(cx-wdt/2, cy-hgt/2+22*s), (cx-wdt/2+34*s, cy-hgt/2), (cx+wdt/2, cy-hgt/2),
            (cx+wdt/2-34*s, cy-hgt/2+22*s)], fill=rgba((52, 52, 56)))
    c.rect([cx-wdt/2, cy-hgt/2+22*s, cx+wdt/2-34*s, cy+hgt/2], fill=rgba(CHAR))
    c.poly([(cx+wdt/2-34*s, cy-hgt/2+22*s), (cx+wdt/2, cy-hgt/2), (cx+wdt/2, cy+hgt/2-22*s),
            (cx+wdt/2-34*s, cy+hgt/2)], fill=rgba((52, 52, 56)))
    c.rect([cx-wdt/2, cy-hgt/2+52*s, cx+wdt/2-34*s, cy-hgt/2+78*s], fill=rgba(GOLD))
    c.rect([cx+6*s, cy+6*s, cx+42*s, cy+hgt/2], outline=rgba(GOLD), width=max(3, int(5*s)))

def scene5(img, t):
    lt = t - BOUNDS[4]
    c = background(img, NAVY, (880, 400), 310)
    ground(c, 1640)
    # three documents row: passport | Umrah visa | Nusuk permit (NO iqama here)
    cards = [(215, 0.35), (540, 1.15), (865, 2.35)]
    cy = 1002
    for idx, (cx, t0) in enumerate(cards):
        k = pop(seg(lt, t0, t0 + 0.55))
        if k <= 0.02: continue
        wdt, hgt = 292*k, 428*k
        bob = math.sin(t*2.2 + idx*1.4)*7
        yy = cy + bob
        if idx == 0:
            draw_passport(c, cx, yy, wdt, hgt, label="جواز", sub="ساري")
        elif idx == 1:
            c.rrect([cx-wdt/2, yy-hgt/2, cx+wdt/2, yy+hgt/2], 26*k,
                    fill=rgba(WHITE), outline=rgba(NAVY), width=6)
            c.rrect([cx-wdt/2+18*k, yy-hgt/2+18*k, cx+wdt/2-18*k, yy-hgt/2+118*k], 16*k, fill=rgba(RED))
            c.text((cx, yy-hgt/2+28*k), "تأشيرة", font("cairo", max(12, int(54*k))), rgba(WHITE))
            c.text((cx, yy-hgt/2+128*k), "عمرة", font("cairo", max(12, int(62*k))), rgba(NAVY))
            for i in range(3):
                ly = yy + (28 + i*52)*k
                c.line([(cx-wdt/2+34*k, ly), (cx+wdt/2-34*k-(i % 2)*56*k, ly)], rgba(GRID), max(3, 13*k))
            c.text((cx, yy+hgt/2-72*k), "سارية", font("taj", max(12, int(46*k))), rgba(BLUE))
        else:
            c.rrect([cx-wdt/2, yy-hgt/2, cx+wdt/2, yy+hgt/2], 34*k,
                    fill=rgba(CHAR), outline=rgba(NAVY), width=5)
            c.rrect([cx-wdt/2+16*k, yy-hgt/2+16*k, cx+wdt/2-16*k, yy+hgt/2-16*k], 26*k, fill=rgba(OFFWHITE))
            c.text((cx, yy-hgt/2+34*k), "تصريح", font("cairo", max(12, int(54*k))), rgba(NAVY))
            c.text((cx, yy-hgt/2+104*k), "نسك", font("cairo", max(12, int(66*k))), rgba(RED))
            draw_kaaba(c, cx, yy + 62*k, s=k)
            c.text((cx, yy+hgt/2-74*k), "قبل ما تتحرك", font("taj", max(12, int(40*k))), rgba(GRAY))
        check_badge(c, cx + wdt/2 - 2, yy - hgt/2 + 2, 50, seg(lt, t0 + 0.75, t0 + 1.35), col=BLUE)
    # character foreground left, pointing up at documents, celebrates at end
    gy = 1640
    if lt < 3.9:
        pose = dict(expr="smile", face=0.75, scarf="hang", lean=0.10, head_tilt=0.18,
                    armR=(2.05 + math.sin(t*5)*0.07, -0.35), armL=(-0.45, -0.9),
                    legR=(0.10, 0.04), legL=(-0.12, 0.06), bob=math.sin(t*2.8)*6)
    else:
        u = pop(seg(lt, 3.9, 4.35))
        pose = dict(expr="happy", face=0.6, scarf="up", scarf_dir=-1,
                    armR=(lerp(1.9, 2.7, u), -0.5), armL=(-2.4, -0.5),
                    legR=(0.2, -0.3), legL=(-0.2, -0.3),
                    bob=-abs(math.sin((lt-3.9)*6.0))*30)
    draw_char(c, 158, gy, 455, t, pose)
    headline(c, [[("ولو", NAVY), ("رايح", NAVY), ("عمرة", RED)],
                 [("تأشيرتك", NAVY), ("سارية", YELLOW, "pill")]], 210, t, BOUNDS[4] + 0.12, size=98, line_gap=180)
    subline(c, "وتصريح نسك قبل ما تتحرك", 625, t, BOUNDS[4] + 2.2, size=56, col=GRAY, cx=560)
    return c

def scene6(img, t):
    lt = t - BOUNDS[5]
    c = background(img, BLUE, (540, 760), 520)
    confetti(c, t, BOUNDS[5])
    ground(c, 1460)
    # big logo right, pops in
    lk = pop(seg(lt, 0.35, 0.95))
    logo_w = int(470 * max(0.01, lk))
    if logo_w > 8:
        lg = LOGO.resize((int(logo_w * S), int(logo_w * S * LOGO.height / LOGO.width)), Image.LANCZOS)
        img.paste(lg, (int((735 - logo_w/2) * S), int((345 - logo_w/2) * S)), lg)
        c = C(img)
    check_badge(c, 955, 205, 70, seg(lt, 1.3, 2.0), col=BLUE)
    # hero character left
    gy = 1460; h = 640
    if lt < 0.8:
        u = ease_out(seg(lt, 0, 0.8))
        draw_char(c, lerp(-160, 315, u), gy, h, t, run_pose(t, expr="grin"))
    else:
        jump = abs(math.sin((lt - 0.8) * 4.6)) * 44 * math.exp(-max(0, lt - 4.5) * 0.35)
        wave = math.sin(t * 7) * 0.16
        pose = dict(expr="happy", face=0.55, scarf="up", scarf_dir=-1, lean=0.05,
                    armR=(2.35 + wave, -0.30), armL=(-0.95, -1.15),
                    legR=(0.30, -0.35), legL=(-0.30, -0.35), bob=-jump)
        draw_char(c, 315, gy, h, t, pose)
        for i in range(4):
            a = t * 2.4 + i * 1.57
            sx, sy = 580 + math.cos(a) * 62, 720 + math.sin(a) * 50
            c.line([(sx - 16, sy), (sx + 16, sy)], rgba(GOLD), 8)
            c.line([(sx, sy - 16), (sx, sy + 16)], rgba(GOLD), 8)
    # CTA: keyword حجز prominent
    headline(c, [[("اكتب", NAVY), ("حجز", YELLOW, "pill")],
                 [("في", NAVY), ("تعليق", RED)]], 700, t, BOUNDS[5] + 0.55, size=102, align_cx=735, line_gap=172)
    subline(c, "وبنرد عليك", 1078, t, BOUNDS[5] + 2.6, size=60, col=RED, cx=735)
    subline(c, "وكالة الوفاء للسفر والسياحة", 1168, t, BOUNDS[5] + 4.3, size=56, col=NAVY, cx=645)
    # phone pill (only number)
    pk = pop(seg(lt, 5.3, 5.85))
    if pk > 0.02:
        pw2, ph2 = 610 * pk, 140 * pk
        cxp, cyp = 610, 1335
        c.rrect([cxp - pw2/2, cyp - ph2/2, cxp + pw2/2, cyp + ph2/2], ph2/2, fill=rgba(RED))
        hx, hy = cxp + pw2/2 - 96 * pk, cyp
        c.circle(hx, hy, 43 * pk, fill=rgba(WHITE))
        c.text((hx, hy - 30 * pk), "☎", font("taj", max(12, int(66 * pk))), rgba(RED))
        c.text((cxp - 44 * pk, cyp - 53 * pk), "0550234928", font("cairo", max(12, int(85 * pk))), rgba(WHITE))
    return c

SCENE_FN = [scene1, scene2, scene3, scene4, scene5, scene6]

def render_frame(t):
    idx = 0
    for i in range(6):
        if BOUNDS[i] <= t < BOUNDS[i + 1]: idx = i
    if t >= DUR - 0.001: idx = 5
    img = Image.new("RGB", (int(W * S), int(H * S)), OFFWHITE)
    SCENE_FN[idx](img, t)
    # gentle camera zoom per scene
    lt = t - BOUNDS[idx]; span = BOUNDS[idx + 1] - BOUNDS[idx]
    zoom = 1.0 + 0.045 * ease_inout(seg(lt, 0, span))
    if idx == 2: zoom = 1.0 + 0.02 * ease_inout(seg(lt, 0, span))
    if zoom > 1.001:
        cw, ch = int(img.width / zoom), int(img.height / zoom)
        x0 = (img.width - cw) // 2; y0 = int((img.height - ch) * 0.42)
        img = img.crop((x0, y0, x0 + cw, y0 + ch)).resize((int(W * S), int(H * S)), Image.LANCZOS)
    # transition sweep: navy diagonal panel
    for tr in TRANSITIONS:
        if tr - 0.22 <= t < tr + 0.22:
            u = seg(t, tr - 0.22, tr + 0.22)
            c = C(img)
            sweep_x = lerp(-500, W + 500, ease_inout(u))
            c.poly([(sweep_x - 340, H), (sweep_x + 60, 0), (sweep_x + 420, 0), (sweep_x + 20, H)],
                   fill=rgba(NAVY))
            c.poly([(sweep_x + 20, H), (sweep_x + 420, 0), (sweep_x + 478, 0), (sweep_x + 78, H)],
                   fill=rgba(RED))
    # small transparent logo top-left (not finale, logo is hero there)
    if idx < 5:
        lw = 168
        lg = LOGO.resize((int(lw * S), int(lw * S * LOGO.height / LOGO.width)), Image.LANCZOS)
        img.paste(lg, (int(36 * S), int(30 * S)), lg)
    # progress bar
    c = C(img)
    c.rect([0, H - 14, W, H], fill=rgba(GRID, 200))
    c.rect([0, H - 14, W * t / DUR, H], fill=rgba(RED))
    return img.resize((W, H), Image.LANCZOS)

# ---------------------------------------------------------------- audio: original synth music + SFX
def synth_backing():
    sr = 44100; n = int(sr * DUR)
    t = np.arange(n) / sr
    music = np.zeros(n); sfx = np.zeros(n)
    rng = np.random.default_rng(7)
    noise = rng.standard_normal(n)

    def add(buf, start, sig):
        i0 = int(start * sr); i1 = min(n, i0 + len(sig))
        if i0 < n and i1 > i0: buf[i0:i1] += sig[:i1 - i0]

    def tone(freq, dur, kind="sine", attack=0.01, decay=None):
        tt = np.arange(int(dur * sr)) / sr
        if kind == "sine":
            y = np.sin(2 * np.pi * freq * tt)
        elif kind == "saw":   # harmonic stack, mellow
            y = sum(np.sin(2 * np.pi * freq * k * tt) / k for k in range(1, 7))
            y *= 0.55
        elif kind == "pluck":
            y = np.sin(2*np.pi*freq*tt) + 0.5*np.sin(4*np.pi*freq*tt) + 0.22*np.sin(6*np.pi*freq*tt)
        env = np.minimum(1, tt / attack)
        if decay: env *= np.exp(-tt / decay)
        else: env *= np.minimum(1, (dur - tt) / 0.12)
        return y * env

    # chord progression Dm - Bb - F - C, 2.4s each (100bpm bar), looping
    chords = [(146.83, [146.83, 174.61, 220.0]), (116.54, [116.54, 146.83, 174.61]),
              (87.31, [174.61, 220.0, 261.63]), (130.81, [130.81, 164.81, 196.0])]
    bar = 2.4; beat = 0.6
    nbars = int(DUR / bar) + 1
    for b in range(nbars):
        root, notes = chords[b % 4]; start = b * bar
        if start >= DUR: break
        # string pad
        for f in notes:
            for det in (0.998, 1.002):
                add(music, start, tone(f * det, bar + 0.25, "saw", attack=0.45) * 0.055)
        # bass pulse 8ths
        for e in range(8):
            add(music, start + e * beat / 2, tone(root / 2 if root > 100 else root, beat / 2, "pluck", decay=0.16) * 0.30)
        # drums: taiko-ish kick 1, 3, 3.5 ; clap 2,4 ; hats 8ths
        for bt, amp in ((0, 0.9), (2, 0.8), (2.5, 0.55), (3.5, 0.5)):
            tt = np.arange(int(0.34 * sr)) / sr
            kick = np.sin(2 * np.pi * (105 * np.exp(-tt * 9) + 42) * tt) * np.exp(-tt * 11)
            add(music, start + bt * beat, kick * amp)
        for bt in (1, 3):
            tt = np.arange(int(0.22 * sr)) / sr
            clap = np.diff(rng.standard_normal(len(tt) + 1)) * np.exp(-tt * 26)
            add(music, start + bt * beat, clap * 0.16)
        for e in range(8):
            tt = np.arange(int(0.05 * sr)) / sr
            hat = np.diff(rng.standard_normal(len(tt) + 1)) * np.exp(-tt * 90)
            add(music, start + e * beat / 2, hat * (0.05 if e % 2 else 0.032))
    # heroic motif (quiet, under voice), twice + finale
    motif = [(0.0, 293.66), (0.6, 349.23), (1.2, 440.0), (1.8, 587.33), (3.0, 523.25), (3.6, 440.0)]
    for base, amp in ((0.15, 0.10), (9.95, 0.085), (19.45, 0.13)):
        for off, f in motif:
            if base + off < DUR - 0.7:
                add(music, base + off, tone(f, 0.85, "pluck", decay=0.42) * amp)
    # brass stabs at scene starts
    for st in (0.02, 3.05, 6.80, 9.80, 14.30, 19.25):
        for f in (146.83, 220.0, 293.66):
            add(music, st, tone(f, 0.75, "saw", attack=0.015, decay=0.30) * 0.10)
    # riser into finale
    tt = np.arange(int(0.85 * sr)) / sr
    riser = np.sin(2 * np.pi * (220 + 660 * (tt / 0.85) ** 2) * tt) * (tt / 0.85) ** 2 * 0.12
    add(music, 18.40, riser)
    # final chord swell
    for f in (146.83, 174.61, 220.0, 293.66):
        add(music, 26.20, tone(f, 2.2, "saw", attack=0.3) * 0.075)

    # ---- SFX
    def hit(start, amp=0.85):
        tt = np.arange(int(0.7 * sr)) / sr
        y = np.sin(2 * np.pi * (130 * np.exp(-tt * 7) + 38) * tt) * np.exp(-tt * 8)
        y += np.diff(rng.standard_normal(len(tt) + 1)) * np.exp(-tt * 30) * 0.35
        add(sfx, start, y * amp)
    def whoosh(start, amp=0.30):
        tt = np.arange(int(0.5 * sr)) / sr
        nz = rng.standard_normal(len(tt))
        # crude band sweep: mix differentiated (bright) -> integrated (dark)
        bright = np.diff(np.concatenate([[0], nz]))
        dark = np.cumsum(nz); dark /= (np.abs(dark).max() + 1e-9)
        mix = bright * (tt / 0.5) + dark * 2.2 * (1 - tt / 0.5)
        env = np.sin(np.pi * tt / 0.5) ** 1.5
        add(sfx, start, mix * env * amp)
    def thud(start, amp=0.6):
        tt = np.arange(int(0.3 * sr)) / sr
        add(sfx, start, np.sin(2*np.pi*(95*np.exp(-tt*14)+45)*tt) * np.exp(-tt*16) * amp)
    def ding(start, amp=0.30):
        add(sfx, start, (tone(1567.98, 0.9, decay=0.30) + 0.6 * tone(2093.0, 0.9, decay=0.22)) * amp)
    def pop_s(start, amp=0.35):
        tt = np.arange(int(0.16 * sr)) / sr
        add(sfx, start, np.sin(2*np.pi*(420+900*tt)*tt) * np.exp(-tt*22) * amp)
    hit(0.02, 0.95)
    for tr in TRANSITIONS: whoosh(tr - 0.22, 0.26)
    pop_s(1.80, 0.34)                        # big 3
    ding(2.05, 0.20)
    pop_s(3.05 + 1.80, 0.30)                 # passport check
    pop_s(6.80 + 1.85, 0.30)                 # exit/re-entry check
    thud(9.80 + 1.02, 0.55)                  # suitcase lands on scale
    pop_s(9.80 + 2.60, 0.30)                 # weight check
    pop_s(14.30 + 1.20, 0.28)                # passport check (Umrah panel)
    pop_s(14.30 + 2.00, 0.28)                # visa check
    pop_s(14.30 + 3.20, 0.30)                # Nusuk check
    ding(14.30 + 4.00, 0.20)
    hit(19.27, 0.80); ding(19.25 + 1.45, 0.26)
    pop_s(19.25 + 5.45, 0.32)                # phone pill
    hit(26.20, 0.55)

    # duck music under voice, rise in finale; SFX stay present
    gain = np.full(n, 0.34)
    gain[:int(0.9*sr)] = np.linspace(0.75, 0.36, int(0.9*sr))       # strong start
    i0, i1 = int(19.25*sr), int(22.5*sr)
    gain[i0:i1] = np.linspace(0.34, 0.52, i1 - i0)
    gain[i1:] = 0.52
    gain[-int(1.2*sr):] *= np.linspace(1, 0.25, int(1.2*sr))        # fade out
    mix = music * gain + sfx * 0.85
    peak = np.abs(mix).max()
    if peak > 0.92: mix *= 0.92 / peak
    stereo = np.stack([mix, mix], axis=1)
    pcm = (np.clip(stereo, -1, 1) * 32767).astype(np.int16)
    import wave
    with wave.open(BACKING, "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes(pcm.tobytes())
    return BACKING

# ---------------------------------------------------------------- main
def contact_sheet():
    times = [2.35, 5.35, 8.55, 13.15, 18.15, 26.85]   # one frame per panel
    tw, th = 360, 640
    sheet = Image.new("RGB", (tw * 3 + 40, th * 2 + 30), (30, 30, 34))
    d = ImageDraw.Draw(sheet)
    for i, t in enumerate(times):
        fr = render_frame(t).resize((tw, th), Image.LANCZOS)
        x = 10 + (i % 3) * (tw + 10); y = 10 + (i // 3) * (th + 10)
        sheet.paste(fr, (x, y))
        d.rectangle([x, y, x + 92, y + 34], fill=(0, 0, 0))
        d.text((x + 8, y + 7), f"{t:.2f}s", fill=(255, 255, 120))
    sheet.save(SHEET)
    print(SHEET)

def render():
    synth_backing()
    cmd = ["ffmpeg", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}",
           "-r", str(FPS), "-i", "-", "-i", VOICE, "-i", BACKING,
           "-filter_complex",
           "[1:a]aresample=44100,volume=1.05[v];[2:a]volume=0.9[m];"
           "[v][m]amix=inputs=2:duration=longest:dropout_transition=0:normalize=0,"
           "loudnorm=I=-14:TP=-1.0:LRA=11[a]",
           "-map", "0:v", "-map", "[a]", "-t", str(DUR),
           "-c:v", "libx264", "-pix_fmt", "yuv420p", "-preset", "medium", "-crf", "20",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", OUT]
    p = subprocess.Popen(cmd, stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    total = int(FPS * DUR)
    for i in range(total):
        p.stdin.write(render_frame(i / FPS).tobytes())
        if i % 120 == 0: print(f"frame {i}/{total}", flush=True)
    p.stdin.close(); p.wait()
    print(OUT, p.returncode)

if __name__ == "__main__":
    if "--sheet" in sys.argv: contact_sheet()
    else: render()
