"""
Clean, colorful ASCII-portrait SVG for a GitHub profile README.

Usage:
    python make_ascii_svg.py photo.png ascii-portrait.svg
    STATIC=1 python make_ascii_svg.py ...              # frozen frame for previews
    CROP="l,t,r,b" python make_ascii_svg.py ...        # override auto-crop
    GH_PROFILE_USER=YourName python make_ascii_svg.py ...
"""
from PIL import Image, ImageEnhance, ImageFilter, ImageOps
import numpy as np
import html
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "..", "source-photo.png")
OUT = sys.argv[2] if len(sys.argv) > 2 else os.path.join(HERE, "..", "ascii-portrait.svg")
USERNAME = os.environ.get("GH_PROFILE_USER", "AiyzoxX")
STATIC = bool(os.environ.get("STATIC"))

# ------------------------------------------------------------------ EDIT ME --
# Pinned repos: (name, description, language, stars, updated)
REPOS = [
    ("DelivOps",   "Delivery Operations Platform",  "TypeScript", 12, "2d"),
    ("ShortlistAI","DevOps CI/CD Platform",         "Python",      8, "5d"),
    ("WatchOS",    "Bare-Metal Operating System",   "C",           5, "1w"),
    ("NextGen",    "E-commerce Platform",           "PHP",         3, "3w"),
]
TAGLINE = "DevOps & Cloud Engineer"
LINKS = [("github.com/" + USERNAME, "#58a6ff")]
# -----------------------------------------------------------------------------

LANG_COLORS = {
    "Python": "#3572A5", "TypeScript": "#3178c6", "JavaScript": "#f1e05a",
    "Java": "#b07219", "Dart": "#00B4AB", "C++": "#f34b7d", "C": "#8b949e",
    "Go": "#00ADD8", "Rust": "#dea584", "PHP": "#4F5D95", "HTML": "#e34c26",
    "Kotlin": "#A97BFF", "Swift": "#F05138", "Shell": "#89e051",
}

# ---- grid / typography -------------------------------------------------------
COLS = 96
CELL_W = 7
CELL_H = 12
CHAR_ASPECT = CELL_H / CELL_W
RAMP = " .:-=+*#%@"                      # clean 8-step ramp (edit to taste)
RAMP_N = len(RAMP) - 1

PANEL_W = 420
PAD = 22
TITLEBAR_H = 34
STATUS_H = 34

# ---- palette (GitHub dark) ---------------------------------------------------
BG, BG2 = "#0d1117", "#10161f"
FRAME = "#30363d"
MUTED = "#7d8590"
TEXT = "#c9d1d9"
GRAD = ["#58a6ff", "#79c0ff", "#bc8cff", "#f778ba"]
SKIN_HI = "#ffe2c2"

# ---- timing ------------------------------------------------------------------
ROW_DUR = 0.07
STAGGER = 0.045

# =============================================================================
# 1. load, cut out, crop to subject
# =============================================================================
raw = Image.open(SRC).convert("RGBA")
white = Image.new("RGBA", raw.size, (255, 255, 255, 255))
flat = Image.alpha_composite(white, raw).convert("RGB")

a = np.asarray(raw.split()[3]).astype(np.float32) / 255.0
rgb = np.asarray(flat).astype(np.float32)
not_white = (rgb.min(axis=2) < 244).astype(np.float32)
mask = np.clip(a * not_white, 0, 1)

ys, xs = np.where(mask > 0.5)
x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
if os.environ.get("CROP"):
    box = tuple(int(v) for v in os.environ["CROP"].split(","))
else:
    head_rows = mask[y0:y0 + int((y1 - y0) * 0.16)]
    hc = np.where(head_rows.sum(axis=0) > 2)[0]
    head_cx = int((hc.min() + hc.max()) / 2)
    head_w = hc.max() - hc.min()
    half_w = int(head_w * 1.22)
    box = (max(head_cx - half_w, 0), max(y0 - 14, 0),
           min(head_cx + half_w, raw.width), min(y0 + int(head_w * 1.85), raw.height))

flat = flat.crop(box)
mask_img = Image.fromarray((mask * 255).astype(np.uint8)).crop(box)

crop_w, crop_hh = flat.size
ROWS = int(round(COLS * (crop_hh / crop_w) / CHAR_ASPECT))

# =============================================================================
# 2. tone mapping
# =============================================================================
gray = ImageOps.grayscale(flat)

g = np.asarray(gray).astype(np.float32)
mk = np.asarray(mask_img).astype(np.float32) / 255.0
sel = g[mk > 0.5]
lo, hi = np.percentile(sel, 1), np.percentile(sel, 99)
g = np.clip((g - lo) / max(hi - lo, 1), 0, 1)
g = np.power(g, 0.78)                                   # lift shadows (polo folds)

img = Image.fromarray((g * 255).astype(np.uint8))
img = img.filter(ImageFilter.MedianFilter(size=3))      # denoise speckle
img = img.filter(ImageFilter.UnsharpMask(radius=3, percent=200, threshold=1))
img = ImageEnhance.Contrast(img).enhance(1.2)

# sample at grid resolution
small = img.resize((COLS, ROWS), Image.LANCZOS)
tone = np.asarray(small).astype(np.float32) / 255.0
mk_s = np.asarray(mask_img.resize((COLS, ROWS), Image.LANCZOS)).astype(np.float32) / 255.0

# edge map -> crisp outlines (glasses, jaw, hair, collar)
edges = np.asarray(
    ImageOps.autocontrast(small.filter(ImageFilter.FIND_EDGES))
).astype(np.float32) / 255.0

# skin detection
hsv = np.asarray(flat.resize((COLS, ROWS), Image.LANCZOS).convert("HSV")).astype(np.float32)
Hh, Ss, Vv = hsv[..., 0], hsv[..., 1], hsv[..., 2]
skin = ((Hh < 28) | (Hh > 245)) & (Ss > 40) & (Ss < 190) & (Vv > 70)

# face focus: locate face box from skin mask, boost local contrast inside
if skin.any():
    sy, sx = np.where(skin)
    fy0, fy1 = sy.min(), sy.max()
    fx0, fx1 = sx.min(), sx.max()
    face = np.zeros_like(tone)
    face[fy0:fy1+1, fx0:fx1+1] = 1.0
    face = np.asarray(Image.fromarray((face*255).astype(np.uint8))
                      .filter(ImageFilter.GaussianBlur(2))).astype(np.float32)/255.0
else:
    face = np.zeros_like(tone)

# vertical vignette: dim lower body (polo) so face is brightest
vy = np.linspace(0, 1, ROWS)[:, None]
vignette = 1.0 - 0.35 * vy
tone = tone * vignette
# boost face
tone = tone + face * (tone - 0.5) * 0.35
tone = np.clip(tone, 0, 1)

FLOOR = 0.22
density = np.clip(tone * 0.92 + edges * 0.50 + face * 0.10, 0, 1)
density = FLOOR + (1 - FLOOR) * density

rows_txt, skin_rows = [], []
for y in range(ROWS):
    line, sk = [], []
    for x in range(COLS):
        if mk_s[y, x] < 0.35:
            line.append(" "); sk.append(False); continue
        idx = int(density[y, x] * RAMP_N + 0.5)
        idx = max(1, min(RAMP_N, idx))
        line.append(RAMP[idx])
        sk.append(bool(skin[y, x]))
    rows_txt.append("".join(line))
    skin_rows.append(sk)

# =============================================================================
# 3. layout
# =============================================================================
ART_W, ART_H = COLS * CELL_W, ROWS * CELL_H
ART_X = PAD
ART_Y = TITLEBAR_H + PAD * 0.6
PANEL_X = ART_X + ART_W + PAD
CANVAS_W = PANEL_X + PANEL_W + PAD
CANVAS_H = int(ART_Y + ART_H + STATUS_H + PAD * 0.6)
user = USERNAME.lower()
font_size = CELL_H * 0.9
total_art_t = ROWS * STAGGER + ROW_DUR

P = []
P.append(
    f'<svg xmlns="http://www.w3.org/2000/svg" width="{CANVAS_W}" height="{CANVAS_H}" '
    f'viewBox="0 0 {CANVAS_W} {CANVAS_H}" font-family="ui-monospace, SFMono-Regular, '
    f'Menlo, Consolas, \'Liberation Mono\', monospace">'
)
shimmer = "" if STATIC else (
    '<animateTransform attributeName="gradientTransform" type="translate" '
    f'values="0 0; {ART_W*0.35:.0f} {ART_H*0.15:.0f}; 0 0" dur="9s" repeatCount="indefinite"/>'
)
stops = "".join(
    f'<stop offset="{i/(len(GRAD)-1):.2f}" stop-color="{c}"/>' for i, c in enumerate(GRAD)
)
P.append(
    "<defs>"
    f'<linearGradient id="bg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="{BG2}"/>'
    f'<stop offset="1" stop-color="{BG}"/></linearGradient>'
    f'<linearGradient id="ink" gradientUnits="userSpaceOnUse" spreadMethod="reflect" '
    f'x1="{ART_X}" y1="{ART_Y}" x2="{ART_X+ART_W}" y2="{ART_Y+ART_H}">{stops}{shimmer}</linearGradient>'
    f'<linearGradient id="bar" x1="0" y1="0" x2="1" y2="0">{stops}</linearGradient>'
    '<filter id="glow" x="-5%" y="-5%" width="110%" height="110%">'
    '<feGaussianBlur stdDeviation="1.6" result="b"/>'
    '<feMerge><feMergeNode in="b"/><feMergeNode in="SourceGraphic"/></feMerge></filter>'
    "</defs>"
)
P.append(f'<rect width="{CANVAS_W}" height="{CANVAS_H}" rx="12" fill="url(#bg)"/>')
P.append(f'<rect x="0.5" y="0.5" width="{CANVAS_W-1}" height="{CANVAS_H-1}" rx="12" fill="none" stroke="{FRAME}"/>')
P.append(f'<rect x="0" y="0" width="{CANVAS_W}" height="3" rx="1.5" fill="url(#bar)"/>')

P.append(f'<line x1="0" y1="{TITLEBAR_H}" x2="{CANVAS_W}" y2="{TITLEBAR_H}" stroke="{FRAME}"/>')
for i, c in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
    P.append(f'<circle cx="{PAD + i*17}" cy="{TITLEBAR_H/2+1}" r="5.5" fill="{c}"/>')
P.append(
    f'<text x="{CANVAS_W/2}" y="{TITLEBAR_H/2+5}" fill="{MUTED}" font-size="12" text-anchor="middle">'
    f'{html.escape(user)}@github: ~$ ./portrait.sh</text>'
)

P.append(f'<line x1="{PANEL_X-PAD/2}" y1="{TITLEBAR_H}" x2="{PANEL_X-PAD/2}" '
         f'y2="{CANVAS_H-STATUS_H-PAD*0.6+4:.0f}" stroke="{FRAME}"/>')

# ---- ASCII rows --------------------------------------------------------------
for ry, line in enumerate(rows_txt):
    if not line.strip():
        continue
    row_y = ART_Y + ry * CELL_H
    y = row_y + CELL_H * 0.76
    delay = ry * STAGGER

    body_no_skin = "".join(" " if s else c for c, s in zip(line, skin_rows[ry]))
    t_body = (f'<text xml:space="preserve" x="{ART_X}" y="{y:.1f}" fill="url(#ink)" '
              f'font-size="{font_size:.1f}" textLength="{ART_W}" lengthAdjust="spacing">'
              f'{html.escape(body_no_skin)}</text>')
    sk_line = "".join(c if s else " " for c, s in zip(line, skin_rows[ry]))
    t_skin = ""
    if sk_line.strip():
        t_skin = (f'<text xml:space="preserve" x="{ART_X}" y="{y:.1f}" fill="{SKIN_HI}" opacity="0.95" '
                  f'font-size="{font_size:.1f}" textLength="{ART_W}" lengthAdjust="spacing">'
                  f'{html.escape(sk_line)}</text>')
    content = t_body + t_skin
    if STATIC:
        P.append(content)
        continue
    P.append(
        f'<clipPath id="r{ry}"><rect x="{ART_X}" y="{row_y:.1f}" height="{CELL_H}" width="0">'
        f'<animate attributeName="width" from="0" to="{ART_W}" begin="{delay:.3f}s" '
        f'dur="{ROW_DUR:.2f}s" fill="freeze"/></rect></clipPath>'
    )
    P.append(f'<g clip-path="url(#r{ry})">{content}</g>')
    P.append(
        f'<rect y="{row_y+1:.1f}" width="{CELL_W}" height="{CELL_H-2}" fill="#58a6ff" opacity="0">'
        f'<animate attributeName="x" from="{ART_X}" to="{ART_X+ART_W}" begin="{delay:.3f}s" '
        f'dur="{ROW_DUR:.2f}s" fill="freeze"/>'
        f'<set attributeName="opacity" to="0.9" begin="{delay:.3f}s"/>'
        f'<set attributeName="opacity" to="0" begin="{delay+ROW_DUR:.3f}s"/></rect>'
    )

# ---- side panel: real terminal output ----------------------------------------
_cid = 0


def reveal(el, t0, dur=0.3, x=PANEL_X, w=PANEL_W, y=0, h=22):
    if STATIC:
        return el
    global _cid
    _cid += 1
    cid = f"p{_cid}"
    return (f'<clipPath id="{cid}"><rect x="{x}" y="{y}" height="{h}" width="0">'
            f'<animate attributeName="width" from="0" to="{w}" begin="{t0:.2f}s" dur="{dur}s" '
            f'fill="freeze"/></rect></clipPath><g clip-path="url(#{cid})">{el}</g>')


PY0 = ART_Y + 16
py = PY0
t = 0.35 if STATIC else total_art_t * 0.30
FONT = 13
LH = 19


def add_line(svg_el, dur=0.28, h=22):
    global py, t
    ytop = py - FONT
    P.append(reveal(svg_el, t, dur=dur, y=ytop, h=h))
    t += 0.16
    py += LH


def prompt_cmd(cmd):
    return (f'<text x="{PANEL_X}" y="{py}" font-size="{FONT}" fill="{TEXT}" xml:space="preserve">'
            f'<tspan fill="#3fb950">$</tspan> {html.escape(cmd)}</text>')


# 1) gh whoami
add_line(prompt_cmd("gh whoami"))
py += 6
add_line(
    f'<text x="{PANEL_X}" y="{py}" font-size="17" font-weight="700" fill="url(#bar)" '
    f'filter="url(#glow)">{html.escape(USERNAME)}</text>', h=26
)
add_line(f'<text x="{PANEL_X}" y="{py}" font-size="12" fill="{TEXT}">{html.escape(TAGLINE)}</text>')
py += 8

# 2) gh repo list --pinned  (real tabular output)
add_line(prompt_cmd("gh repo list --pinned"))

# column x-offsets inside panel (monospace grid)
C_NAME = PANEL_X
C_LANG = PANEL_X + 158
C_STAR = PANEL_X + 262
C_UPD  = PANEL_X + 322
sep_w  = C_UPD + 30 - PANEL_X

add_line(
    f'<text x="{PANEL_X}" y="{py}" font-size="12" fill="{MUTED}" xml:space="preserve">'
    f'<tspan x="{C_NAME}">NAME</tspan>'
    f'<tspan x="{C_LANG}">LANG</tspan>'
    f'<tspan x="{C_STAR}">STARS</tspan>'
    f'<tspan x="{C_UPD}">UPDATED</tspan></text>', h=20
)
add_line(
    f'<text x="{PANEL_X}" y="{py}" font-size="12" fill="{FRAME}" xml:space="preserve">'
    f'{"─"*int(sep_w/7.2)}</text>', h=20
)

for name, desc, lang, stars, upd in REPOS:
    col = LANG_COLORS.get(lang, "#8b949e")
    row = (
        f'<text x="{PANEL_X}" y="{py}" font-size="12" fill="{TEXT}" xml:space="preserve">'
        f'<tspan x="{C_NAME}" fill="#58a6ff">{html.escape(user)}/{html.escape(name)}</tspan>'
        f'<tspan x="{C_LANG}" fill="{TEXT}"><tspan fill="{col}">●</tspan> {html.escape(lang)}</tspan>'
        f'<tspan x="{C_STAR}" fill="#e3b341">★ {stars}</tspan>'
        f'<tspan x="{C_UPD}" fill="{MUTED}">{html.escape(upd)}</tspan></text>'
    )
    add_line(row)
    # dim description line indented
    add_line(
        f'<text x="{PANEL_X+14}" y="{py}" font-size="11" fill="{MUTED}" xml:space="preserve">'
        f'└─ {html.escape(desc)}</text>', h=18
    )
py += 8

# 3) ls ~/projects
add_line(prompt_cmd("ls ~/projects"))
add_line(
    f'<text x="{PANEL_X}" y="{py}" font-size="12" fill="{TEXT}" xml:space="preserve">'
    f'{"  ".join(html.escape(r[0]) for r in REPOS)}</text>', h=20
)
py += 8

# 4) cat README.md
add_line(prompt_cmd("cat README.md"))
for txt, colr in LINKS:
    add_line(
        f'<text x="{PANEL_X}" y="{py}" font-size="12" fill="{MUTED}" xml:space="preserve">'
        f'→ <tspan fill="{colr}">{html.escape(txt)}</tspan></text>', h=20
    )

# 5) final prompt + blinking cursor
P.append(f'<text x="{PANEL_X}" y="{py}" font-size="{FONT}" fill="{TEXT}" xml:space="preserve">'
         f'<tspan fill="#3fb950">$</tspan> </text>')
blink = "" if STATIC else (
    '<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.51;1" '
    'dur="1s" repeatCount="indefinite"/>'
)
cursor_x = PANEL_X + 14
P.append(f'<rect x="{cursor_x}" y="{py-11}" width="8" height="14" fill="#58a6ff">{blink}</rect>')

# ---- status bar --------------------------------------------------------------
status_line_y = CANVAS_H - STATUS_H - PAD * 0.6 + 4
status_y = status_line_y + 21
prompt = f"{user}@github:~$ whoami "
P.append(f'<line x1="0" y1="{status_line_y:.1f}" x2="{CANVAS_W}" y2="{status_line_y:.1f}" stroke="{FRAME}"/>')
P.append(f'<text x="{PAD}" y="{status_y:.1f}" fill="{MUTED}" font-size="13">{html.escape(prompt)}'
         f'<tspan fill="url(#bar)" font-weight="700">{html.escape(USERNAME)}</tspan></text>')
cursor_x = PAD + int((len(prompt) + len(USERNAME)) * 7.85) + 4
P.append(f'<rect x="{cursor_x}" y="{status_y-12:.1f}" width="8" height="14" fill="#58a6ff">{blink}</rect>')

P.append("</svg>")
svg = "".join(P)
with open(OUT, "w") as f:
    f.write(svg)
print("wrote", OUT, f"{len(svg)/1024:.0f} KB;", CANVAS_W, "x", CANVAS_H, f"grid {COLS}x{ROWS}")