"""Génère une slide de story 1080x1920 dans le style du SOP visuel d'Axi0m.

Style : texte blanc sur bandes noires (une bande par ligne), police serif élégante
(Playfair Display), un mot d'accent en jaune entre *astérisques*, plusieurs blocs
de texte placés à différents endroits, photo telle quelle (pas de filtre),
captures avec coins arrondis + ombre, flèche courbe optionnelle.
"""
import json
import sys
from PIL import Image, ImageDraw, ImageFilter, ImageFont

W, H = 1080, 1920
MARGIN = 72
SAFE_TOP = 260
SAFE_BOTTOM = 300
import os
FONT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fonts", "PlayfairDisplay[wght].ttf")
WHITE = (255, 255, 255)
ACCENT = (255, 212, 0)
RED = (230, 40, 40)
BAR = (0, 0, 0)
NEUTRAL_TOP, NEUTRAL_BOTTOM = (28, 28, 30), (10, 10, 11)


def font(size, weight=500):
    f = ImageFont.truetype(FONT, size)
    try:
        f.set_variation_by_axes([weight])
    except Exception:
        pass
    return f


def background(photo):
    if photo:
        im = Image.open(photo).convert("RGB")
        s = max(W / im.width, H / im.height)
        im = im.resize((round(im.width * s), round(im.height * s)), Image.LANCZOS)
        x, y = (im.width - W) // 2, (im.height - H) // 2
        return im.crop((x, y, x + W, y + H))
    im = Image.new("RGB", (W, H))
    d = ImageDraw.Draw(im)
    for yy in range(H):
        t = yy / H
        c = tuple(round(a + (b - a) * t) for a, b in zip(NEUTRAL_TOP, NEUTRAL_BOTTOM))
        d.line([(0, yy), (W, yy)], fill=c)
    return im


def parse(text):
    """'mot *jaune* _rouge_' -> [(mot, None), (jaune, 'y'), (rouge, 'r')]"""
    words, mode = [], None
    for raw in text.split(" "):
        w, cur = raw, mode
        for mark, m in (("*", "y"), ("_", "r")):
            if w.startswith(mark):
                cur = mode = m
                w = w[1:]
            if w.endswith(mark) and len(w) > 0 and mode == m:
                w = w[:-1]
                words.append((w, cur))
                mode = None
                break
        else:
            words.append((w, cur))
    return words


def wrap(words, f, max_w, draw):
    lines, cur = [], []
    for w in words:
        test = cur + [w]
        txt = " ".join(x for x, _ in test)
        if draw.textlength(txt, font=f) > max_w and cur:
            lines.append(cur)
            cur = [w]
        else:
            cur = test
    if cur:
        lines.append(cur)
    return lines


def underline(d, x0, x1, y):
    """Petit trait souligné, légèrement courbe, comme dessiné à la main."""
    pts = []
    for i in range(31):
        t = i / 30
        sag = 5 * 4 * t * (1 - t)          # creux léger au milieu
        tilt = -3 * t                      # remonte un peu à la fin
        pts.append((x0 - 4 + (x1 - x0 + 10) * t, y + sag + tilt))
    d.line(pts, fill=RED, width=4, joint="curve")


def draw_block(im, block):
    d = ImageDraw.Draw(im)
    size = block.get("size", 42)
    f = font(size)
    max_w = block.get("width", 820)
    pad_x, pad_y, gap = 22, 16, 8
    line_h = size + 2 * pad_y
    words = parse(block["text"])
    lines = wrap(words, f, max_w, d)
    # Lignes équilibrées : réduit la largeur tant que le nombre de lignes ne change pas
    # (évite un mot seul sur la dernière ligne).
    n, lo, hi = len(lines), 200, max_w
    while hi - lo > 8:
        mid = (lo + hi) // 2
        if len(wrap(words, f, mid, d)) == n:
            hi = mid
        else:
            lo = mid
    lines = wrap(words, f, hi, d)
    total_h = len(lines) * line_h + (len(lines) - 1) * gap
    anchor = block.get("anchor", "top-left")
    y = block.get("y")
    if y is None:
        y = {"top": 260, "middle": (H - total_h) // 2, "bottom": H - 360 - total_h}[anchor.split("-")[0]]
    # Zone sûre d'Instagram : rien dans les 260 px du haut (nom du profil) ni les 300 px du bas (barre de réponse).
    y = max(SAFE_TOP, min(y, H - SAFE_BOTTOM - total_h))
    boxes = []
    for line in lines:
        txt = " ".join(w for w, _ in line)
        lw = d.textlength(txt, font=f)
        bw = lw + 2 * pad_x
        x = MARGIN if anchor.endswith("left") else W - MARGIN - bw
        d.rectangle([x, y, x + bw, y + line_h], fill=BAR)
        cx = x + pad_x
        acc_start = acc_end = None
        for i, (w, acc) in enumerate(line):
            piece = w + (" " if i < len(line) - 1 else "")
            d.text((cx, y + pad_y - size * 0.08), piece, font=f, fill={"y": ACCENT, "r": RED}.get(acc, WHITE))
            if acc == "y":
                acc_start = cx if acc_start is None else acc_start
                acc_end = cx + d.textlength(w, font=f)
            cx += d.textlength(piece, font=f)
        if acc_start is not None and block.get("underline", False):
            underline(d, acc_start, acc_end, y + line_h - 7)
        boxes.append((x, y, x + bw, y + line_h))
        y += line_h + gap
    return boxes


def paste_capture(im, path, box):
    x, y, w = box["x"], box["y"], box["width"]
    cap = Image.open(path).convert("RGB")
    h = round(cap.height * w / cap.width)
    cap = cap.resize((w, h), Image.LANCZOS)
    r = 28
    mask = Image.new("L", (w, h), 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, w, h], r, fill=255)
    shadow = Image.new("L", (w + 80, h + 80), 0)
    ImageDraw.Draw(shadow).rounded_rectangle([40, 50, w + 40, h + 50], r, fill=140)
    shadow = shadow.filter(ImageFilter.GaussianBlur(18))
    im.paste((0, 0, 0), (x - 40, y - 40), shadow)
    im.paste(cap, (x, y), mask)
    return (x, y, x + w, y + h)


def arrow(im, start, end, swing=220):
    """Flèche fine en grande courbe (part du texte, va vers la capture), style dessiné à la main."""
    d = ImageDraw.Draw(im)
    (x0, y0), (x1, y1) = start, end
    c1 = (x0 + swing, y0)
    c2 = (x1 + swing * 0.9, y1 - swing)
    pts = []
    for i in range(61):
        t = i / 60
        u = 1 - t
        pts.append((u**3 * x0 + 3 * u * u * t * c1[0] + 3 * u * t * t * c2[0] + t**3 * x1,
                    u**3 * y0 + 3 * u * u * t * c1[1] + 3 * u * t * t * c2[1] + t**3 * y1))
    d.line(pts, fill=WHITE, width=6, joint="curve")
    import math
    ang = math.atan2(y1 - pts[-4][1], x1 - pts[-4][0])
    for da in (2.6, -2.6):
        d.line([(x1, y1), (x1 + 34 * math.cos(ang + da), y1 + 34 * math.sin(ang + da))], fill=WHITE, width=6)


def render(spec, out):
    im = background(spec.get("photo"))
    for cap in spec.get("captures", []):
        paste_capture(im, cap["path"], cap)
    blocks = [draw_block(im, b) for b in spec.get("blocks", [])]
    for a in spec.get("arrows", []):
        # Départ : bout droit de la dernière ligne du bloc indiqué. Arrivée : haut de la capture.
        bx = blocks[a["from_block"]][-1]
        start = (bx[2] + 14, (bx[1] + bx[3]) / 2)
        cap = spec["captures"][a.get("to_capture", 0)]
        end = (cap["x"] + cap["width"] * 0.62, cap["y"] - 18)
        arrow(im, start, end, a.get("swing", 220))
    im.save(out, "JPEG", quality=92)


if __name__ == "__main__":
    spec = json.load(open(sys.argv[1]))
    render(spec, sys.argv[2])
