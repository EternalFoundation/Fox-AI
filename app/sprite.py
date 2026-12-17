"""Animações da raposa, geradas pixel a pixel a partir de fox.png (25x26)."""
import math
import os
import random

from PyQt6.QtGui import QColor, QImage

W, H = 25, 26
PAD_X, PAD_TOP = 6, 10
CW, CH = W + 2 * PAD_X, H + PAD_TOP + 2

_src = QImage(os.path.join(os.path.dirname(os.path.abspath(__file__)), "fox.png"))
BASE = {}
for _y in range(H):
    for _x in range(W):
        _c = _src.pixelColor(_x, _y)
        if _c.alpha():
            BASE[_x, _y] = _c.rgb()


def rgb(h):
    return QColor(h).rgb()


INK = rgb("#0b0907")
WHITE = rgb("#ffffff")
ORANGE = BASE[9, 5]
MOUTH = rgb("#7c1f24")
TONGUE = rgb("#f07f93")
BLUE = rgb("#5aa9ff")
RED = rgb("#ff3b3b")
BLUSH = rgb("#f0506a")
DARK_ORANGE = BASE[4, 17]
PAW = rgb("#4a4a4a")

_TAIL_START = {11: 20, 12: 19, 13: 18, 14: 18, 15: 17, 16: 17, 17: 16,
               18: 16, 19: 16, 20: 16, 21: 16, 22: 16, 23: 16}


def is_tail(x, y):
    return y in _TAIL_START and x >= _TAIL_START[y]


def eyes(px, mode):
    if mode == "open":
        return
    for x0 in (5, 12):
        for y in (7, 8, 9):
            for x in range(x0, x0 + 3):
                px[x, y] = ORANGE
    for a in (6, 12):
        if mode == "closed":
            px[a, 9] = px[a + 1, 9] = INK
        elif mode == "happy":
            px[a, 8] = px[a + 1, 8] = INK
            px[a - (a == 6), 9] = INK
            px[a + 1 + (a == 12), 9] = INK
        elif mode == "wide":
            for y in (6, 7, 8, 9):
                px[a, y] = px[a + 1, y] = INK
            px[a, 7] = WHITE
        elif mode == "up":
            for y in (6, 7, 8):
                px[a, y] = px[a + 1, y] = INK
            px[a + 1, 6] = WHITE


def mouth(px, mode):
    if mode == "small":
        px[9, 12] = px[10, 12] = MOUTH
    elif mode == "mid":
        for x in (9, 10):
            px[x, 11] = MOUTH
            px[x, 12] = TONGUE
    elif mode == "big":
        for x in range(8, 12):
            px[x, 11] = MOUTH
        px[8, 12] = px[11, 12] = MOUTH
        px[9, 12] = px[10, 12] = TONGUE
        px[9, 13] = px[10, 13] = MOUTH


def angry_face(px, t):
    for y in range(5, 10):
        for x in list(range(4, 8)) + list(range(12, 16)):
            if (x, y) in px and not (y == 5 and x in (4, 15)):
                px[x, y] = ORANGE
    for i, (x, y) in enumerate(((4, 5), (5, 5), (6, 6), (7, 7))):
        px[x, y] = INK
        px[19 - x, y] = INK
    for a in (6, 12):
        px[a, 8] = px[a + 1, 8] = px[a, 9] = px[a + 1, 9] = INK
    px[5, 10] = px[14, 10] = BLUSH
    for x in range(7, 13):                    # boca gritando, com dentes
        px[x, 11] = INK
        px[x, 12] = WHITE if x in (8, 11) else MOUTH
    open_wide = int(t * 6) % 2
    for x in range(8, 12):
        px[x, 13] = TONGUE if open_wide else INK
    if open_wide:
        for x in range(8, 12):
            px[x, 14] = INK


def raised_paws(out, t):
    """Levanta as próprias patinhas da frente: saem do peito e dobram para cima."""
    belly = BASE[9, 17]
    # onde estavam as patas apoiadas fica o peito
    for y in range(16, 24):
        for x in range(6, 14):
            if y <= 21:
                out[x, y] = ORANGE if x in (6, 13) else belly
            elif y == 22:
                out[x, y] = INK if 8 <= x <= 11 else ORANGE
    for side in (-1, 1):
        lift = int(round(0.9 * math.sin(t * 9 + (0 if side < 0 else math.pi))))
        rows = ((18, 5, 7), (17, 4, 6), (16, 3, 5), (15, 2, 4),
                (14, 2, 4), (13, 2, 4))
        fill = {}
        for y, x0, x1 in rows:
            yy = y + (lift if y <= 15 else 0)
            for x in range(x0, x1 + 1):
                if y >= 15:
                    c = DARK_ORANGE if x == x1 else ORANGE
                elif y == 13 and x == 3:
                    c = TONGUE              # almofadinha rosa
                else:
                    c = PAW
                fill[x if side < 0 else 19 - x, yy] = c
            if y == 15 and lift > 0:          # não deixa buraco no punho
                for x in range(x0, x1 + 1):
                    fill[x if side < 0 else 19 - x, 15] = ORANGE
        for (x, y) in fill:
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                q = (x + dx, y + dy)
                if q not in fill:
                    out[q] = INK
        out.update(fill)


def anger_mark(put, t):
    g = int(t * 4) % 2
    cx, cy = 19, -5
    for sx in (-1, 1):
        for sy in (-1, 1):
            for x, y in ((1, 1), (1, 2), (1, 3), (2, 1), (3, 1)):
                put(cx + sx * (x + g), cy + sy * (y + g), RED)


def frame(state, t, mouth_mode="none", blink=False, mascot="fox"):
    """Quadro (QImage CW x CH) do mascote escolhido, no estado e tempo dados."""
    if mascot == "kitsune":
        return kitsune_frame(state, t, mouth_mode, blink)
    return fox_frame(state, t, mouth_mode, blink)


def fox_frame(state, t, mouth_mode="none", blink=False, with_tail=True):
    """Devolve um QImage CW x CH com o quadro da animação no tempo t."""
    px = dict(BASE)
    wag, breath, hop, ear, shake = 0.0, 0, 0, 0, 0
    eye = "open"

    if state == "idle":
        wag = 2.3 * math.sin(t * 2.2)
        breath = 1 if math.sin(t * 2.0) < -0.35 else 0
        ear = 1 if (t % 5.3) < 0.16 or 0.32 < (t % 5.3) < 0.48 else 0
    elif state == "sleep":
        wag = 0.7 * math.sin(t * 0.8)
        breath = 1 if math.sin(t * 1.3) < 0 else 0
        eye = "closed"
    elif state == "drag":
        wag = 4.0 * math.sin(t * 13)
        shake = (0, 1, 0, -1)[int(t * 14) % 4]
        eye = "angry"
    elif state == "think":
        wag = 1.2 * math.sin(t * 3)
        eye = "up"
    elif state == "listen":
        wag = 1.8 * math.sin(t * 4)
        eye = "wide"
    elif state == "talk":
        wag = 3.0 * math.sin(t * 5.5)
        hop = int(round(1.5 * abs(math.sin(t * 5))))
        if (t % 2.6) > 2.0:
            eye = "happy"
    if blink and eye == "open":
        eye = "closed"

    if eye == "angry":
        angry_face(px, t)
    else:
        eyes(px, eye)
        mouth(px, mouth_mode)

    out = {}
    # cauda primeiro (atrás), girando em torno da base
    for (x, y), c in px.items():
        if is_tail(x, y) and with_tail:
            dy = int(round(wag * (x - 16) / 8))
            out[x, y - dy] = c
            if x == 16:
                out[x, y] = c
    for (x, y), c in px.items():
        if is_tail(x, y):
            continue
        ny = y
        if y < 14:
            ny += breath
        if state == "drag" and y >= 19:      # perninhas esperneando
            kick = int(t * 7) % 2
            d = 2 if (x < 10) == bool(kick) else 0
            ny += d
            if d and y == 19:
                out[x, 19] = c
                out[x, 20] = c
        if ear and y <= 2 and x > 12:
            ny += 1
        out[x, ny] = c

    if state == "drag":
        raised_paws(out, t)

    img = QImage(CW, CH, QImage.Format.Format_ARGB32)
    img.fill(0)

    def put(x, y, c):
        x += PAD_X + shake
        y += PAD_TOP - hop
        if 0 <= x < CW and 0 <= y < CH:
            img.setPixel(x, y, c)

    for (x, y), c in out.items():
        put(x, y, c)

    if state == "drag":
        anger_mark(put, t)
    elif state == "think":
        n = int(t * 3) % 4
        for i in range(n):
            s = 2
            for dx in range(s):
                for dy in range(s):
                    put(19 + i * 4 + dx, -3 - i * 2 + dy, BLUE)
    elif state == "listen":
        k = int(t * 4) % 3
        for i in range(k + 1):
            r = 3 + i * 2
            for a in range(-40, 41, 12):
                put(int(20 + r * math.cos(math.radians(a))),
                    int(2 + r * math.sin(math.radians(a))), BLUE)
    elif state == "sleep":
        ph = (t * 0.45) % 1
        for i, (bx, by) in enumerate(((19, 0), (23, -5))):
            oy = by - int(ph * 3)
            for x, y in ((0, 0), (1, 0), (2, 0), (3, 0), (2, 1), (1, 2),
                         (0, 3), (1, 3), (2, 3), (3, 3)):
                put(bx + x, oy + y, BLUE)
    return img


# ---------------------------------------------------------------- kitsune
_K_MAP = {}


def _kitsune_color(c):
    if c not in _K_MAP:
        q = QColor(c)
        h, sat, v = q.hsvHue(), q.hsvSaturation(), q.value()
        out = c
        if 18 <= h <= 52 and sat > 150 and v > 150:      # laranjas -> pelagem branca
            out = rgb("#fbf8ff") if q.green() >= 140 else rgb("#cfc3e6")
        elif sat < 30 and 55 <= v <= 115:                # meias cinza -> carmim
            out = rgb("#c8324f")
        _K_MAP[c] = out
    return _K_MAP[c]


def kitsune_frame(state, t, mouth_mode, blink):
    img = fox_frame(state, t, mouth_mode, blink, with_tail=False)
    for y in range(CH):
        for x in range(CW):
            if img.pixelColor(x, y).alpha():
                img.setPixel(x, y, _kitsune_color(img.pixel(x, y)))

    shake = (0, 1, 0, -1)[int(t * 14) % 4] if state == "drag" else 0
    hop = int(round(1.5 * abs(math.sin(t * 5)))) if state == "talk" else 0
    ox, oy = PAD_X + shake, PAD_TOP - hop
    breath = 1 if state == "idle" and math.sin(t * 2.0) < -0.35 else 0
    if state == "sleep":
        breath = 1 if math.sin(t * 1.3) < 0 else 0
    # marca de chama na testa
    red, gold = rgb("#d7263d"), rgb("#ffb52e")
    for x, y, c in ((9, 3, red), (10, 3, red), (8, 4, red), (9, 4, gold),
                    (10, 4, gold), (11, 4, red), (9, 5, red), (10, 5, red)):
        if 0 <= y + oy + breath < CH:
            img.setPixel(x + ox, y + oy + breath, c)

    speed, amp = {"sleep": (0.8, 0.035), "talk": (4.5, 0.11), "drag": (11, 0.15),
                  "listen": (3.5, 0.09), "think": (2.5, 0.08)}.get(state, (1.9, 0.07))
    tails = []
    for i in (4, 3, 5, 2, 6, 1, 7, 0, 8):          # de trás para a frente
        base_a = math.radians(-108 + i * 27)
        sway = amp * math.sin(t * speed + i * 0.9)
        length = 14.5 + 9 * max(0, math.cos(base_a))
        fill = {}
        for k in range(40):
            u = k / 39
            a = base_a + sway * (0.3 + 1.4 * u)
            cx = 9.5 + math.sin(a) * length * u
            cy = 17 - math.cos(a) * length * u
            r = 0.7 + 1.75 * math.sin(math.pi * min(1, u * 0.93 + 0.07)) ** 0.8
            col = red if u > 0.74 else rgb("#d9cdee") if i % 2 else rgb("#fbf8ff")
            for yy in range(int(cy - r), int(cy + r) + 2):
                for xx in range(int(cx - r), int(cx + r) + 2):
                    if (xx - cx) ** 2 + (yy - cy) ** 2 <= r * r:
                        fill[xx, yy] = col
        tails.append(fill)

    def free(x, y):
        return 0 <= x < CW and 0 <= y < CH and not img.pixelColor(x, y).alpha()

    paint = {}
    for fill in tails:
        for (x, y), c in fill.items():
            paint[x + ox, y + oy] = c
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                if (x + dx, y + dy) not in fill:
                    paint[x + dx + ox, y + dy + oy] = rgb("#4a1830")
    empty = [q for q in paint if free(*q)]
    for x, y in empty:
        img.setPixel(x, y, paint[x, y])
    return img
