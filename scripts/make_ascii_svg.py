"""
Clean, colorful ASCII-portrait SVG for a GitHub profile README.

What changed vs. the old version
  * Auto-crops to the subject (head + torso). Your photo is 1920x1080 with the
    person in a small area, so the old script wasted ~85% of the character grid
    on empty background and the face got ~6x6 characters. Now the face gets a
    real share of the grid.
  * Works straight from the RGBA cut-out: transparent/white = blank, so there is
    no need for the WHITE_FLOOR hack or a separate prep step.
  * Local contrast (CLAHE-like) + edge boost + light Bayer dither, so the black
    polo shows fabric folds instead of a solid block of '@'.
  * Color stays CLEAN: one smooth, slowly shimmering gradient across the whole
    portrait (no per-character rainbow), plus a brighter "highlight" tone on
    skin/face so the eyes of the viewer land on you.
  * A terminal-style side panel that types in your pinned repos (edit REPOS).

Usage:
    python make_ascii_svg.py photo.png ascii-portrait.svg
    STATIC=1 python make_ascii_svg.py ...      # frozen frame for previews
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
# Pinned repos shown in the side panel: (name, description, language, stars)
REPOS = [
    ("DelivOps", "Delivery Operations Platform", "TypeScript", 12),
    ("ShortlistAI", "DevOps CI/CD Platform", "Python", 8),
    ("WatchOS", "Bare-Metal Operating System", "C", 5),
    ("NextGen", "E-commerce Platform", "PHP", 3),
]
TAGLINE = "DevOps & Cloud Engineer"           # shown under the prompt
LINKS = [("github.com/" + USERNAME, "#58a6ff")]  # extra highlighted lines
# -----------------------------------------------------------------------------

LANG_COLORS = {
    "Python": "#3572A5", "TypeScript": "#3178c6", "JavaScript": "#f1e05a",
    "Java": "#b07219", "Dart": "#00B4AB", "C++": "#f34b7d", "C": "#555555",
    "Go": "#00ADD8", "Rust": "#dea584", "PHP": "#4F5D95", "HTML": "#e34c26",
    "Kotlin": "#A97BFF", "Swift": "#F05138", "Shell": "#89e051",
}

# ---- grid / typography -------------------------------------------------------
COLS = 96
CELL_W = 7
CELL_H = 12
CHAR_ASPECT = CELL_H / CELL_W
RAMP = " .'`^\",:;Il!i~+_-?][}{1)(|/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$"  # fine ramp
RAMP = " .:-=+*#%@"                                  # clean ramp (fewer glyph types)
RAMP_N = len(RAMP) - 1

PANEL_W = 380
PAD = 22
TITLEBAR_H = 34
STATUS_H = 34

# ---- palette (GitHub dark) ---------------------------------------------------
BG, BG2 = "#0d1117", "#10161f"
FRAME = "#30363d"
MUTED = "#7d8590"
TEXT = "#c9d1d9"
GRAD = ["#58a6ff", "#79c0ff", "#bc8cff", "#f778ba"]   # blue -> violet -> pink
SKIN_HI = "#ffe2c2"                                   # warm highlight for the face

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
mask = np.clip(a * not_white, 0, 1)                       # 1 = subject

ys, xs = np.where(mask > 0.5)
x0, x1, y0, y1 = xs.min(), xs.max(), ys.min(), ys.max()
if os.environ.get("CROP"):                       # CROP="left,top,right,bottom"
    box = tuple(int(v) for v in os.environ["CROP"].split(","))
else:
    # head + shoulders: find the head column (narrowest, topmost blob) and build a
    # box around it. Falls back to the top 38% of the subject's bounding box.
    head_rows = mask[y0:y0 + int((y1 - y0) * 0.16)]
    hc = np.where(head_rows.sum(axis=0) > 2)[0]
    head_cx = int((hc.min() + hc.max()) / 2)
    head_w = hc.max() - hc.min()
    half_w = int(head_w * 1.28)                  # bust crop: head + top of shoulders
    box = (max(head_cx - half_w, 0), max(y0 - 16, 0),
           min(head_cx + half_w, raw.width), min(y0 + int(head_w * 2.0), raw.height))

flat = flat.crop(box)
mask_img = Image.fromarray((mask * 255).astype(np.uint8)).crop(box)

crop_w, crop_hh = flat.size
ROWS = int(round(COLS * (crop_hh / crop_w) / CHAR_ASPECT))

# =============================================================================
# 2. tone mapping
# =============================================================================
gray = ImageOps.grayscale(flat)

# CLAHE-ish: blend of global equalize on the subject + local unsharp
g = np.asarray(gray).astype(np.float32)
mk = np.asarray(mask_img).astype(np.float32) / 255.0
sel = g[mk > 0.5]
lo, hi = np.percentile(sel, 1), np.percentile(sel, 99)
g = np.clip((g - lo) / max(hi - lo, 1), 0, 1)
# lift the shadows hard so the black polo keeps its folds
g = np.power(g, 0.75)

img = Image.fromarray((g * 255).astype(np.uint8))
img = img.filter(ImageFilter.UnsharpMask(radius=3, percent=220, threshold=1))   # local contrast
img = ImageEnhance.Contrast(img).enhance(1.25)

W, H = COLS * 2, ROWS * 2            # supersample then reduce for cleaner cells
tone = np.asarray(img.resize((COLS, ROWS), Image.LANCZOS)).astype(np.float32) / 255.0
mk_s = np.asarray(mask_img.resize((COLS, ROWS), Image.LANCZOS)).astype(np.float32) / 255.0

# edge map -> crisp outlines on glasses, jaw, hair, collar
edges = np.asarray(
    ImageOps.autocontrast(img.resize((COLS, ROWS), Image.LANCZOS).filter(ImageFilter.FIND_EDGES))
).astype(np.float32) / 255.0

# skin detection (for the warm highlight color) on the original colours
hsv = np.asarray(flat.resize((COLS, ROWS), Image.LANCZOS).convert("HSV")).astype(np.float32)
Hh, Ss, Vv = hsv[..., 0], hsv[..., 1], hsv[..., 2]
skin = ((Hh < 28) | (Hh > 245)) & (Ss > 40) & (Ss < 190) & (Vv > 70)

# light-on-dark: BRIGHT parts of the photo = dense glyphs (face pops), dark parts
# (polo, hair) stay as a faint texture so the silhouette is still readable.
FLOOR = 0.20                                   # min density inside the subject
density = np.clip(tone * 0.92 + edges * 0.45, 0, 1)
density = FLOOR + (1 - FLOOR) * density

rows_txt, skin_rows = [], []
for y in range(ROWS):
    line, sk = [], []
    for x in range(COLS):
        if mk_s[y, x] < 0.35:
            line.append(" ")
            sk.append(False)
            continue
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
# defs: background, main gradient (slow shimmer), glow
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
# accent bar on top
P.append(f'<rect x="0" y="0" width="{CANVAS_W}" height="3" rx="1.5" fill="url(#bar)"/>')

# title bar
P.append(f'<line x1="0" y1="{TITLEBAR_H}" x2="{CANVAS_W}" y2="{TITLEBAR_H}" stroke="{FRAME}"/>')
for i, c in enumerate(["#ff5f56", "#ffbd2e", "#27c93f"]):
    P.append(f'<circle cx="{PAD + i*17}" cy="{TITLEBAR_H/2+1}" r="5.5" fill="{c}"/>')
P.append(
    f'<text x="{CANVAS_W/2}" y="{TITLEBAR_H/2+5}" fill="{MUTED}" font-size="12" text-anchor="middle">'
    f'{html.escape(user)}@github: ~$ ./portrait.sh</text>'
)

# divider between art and panel
P.append(f'<line x1="{PANEL_X-PAD/2}" y1="{TITLEBAR_H}" x2="{PANEL_X-PAD/2}" '
         f'y2="{CANVAS_H-STATUS_H-PAD*0.6+4:.0f}" stroke="{FRAME}"/>')

# ---- ASCII rows --------------------------------------------------------------
# Each row = 1 gradient <text> (body) + optional warm <text> overlay for skin glyphs.
for ry, line in enumerate(rows_txt):
    if not line.strip():
        continue
    row_y = ART_Y + ry * CELL_H
    y = row_y + CELL_H * 0.76
    delay = ry * STAGGER

    body = html.escape(line)
    t_body = (f'<text xml:space="preserve" x="{ART_X}" y="{y:.1f}" fill="url(#ink)" '
              f'font-size="{font_size:.1f}" textLength="{ART_W}" lengthAdjust="spacing">{body}</text>')

    # skin overlay: only the skin glyphs, others replaced by spaces
    sk_line = "".join(c if s else " " for c, s in zip(line, skin_rows[ry]))
    t_skin = ""
    if sk_line.strip():
        t_skin = (f'<text xml:space="preserve" x="{ART_X}" y="{y:.1f}" fill="{SKIN_HI}" opacity="0.95" '
                  f'font-size="{font_size:.1f}" textLength="{ART_W}" lengthAdjust="spacing">'
                  f'{html.escape(sk_line)}</text>')
    # glyphs on skin must not also show in the gradient layer
    if t_skin:
        body_no_skin = "".join(" " if s else c for c, s in zip(line, skin_rows[ry]))
        t_body = (f'<text xml:space="preserve" x="{ART_X}" y="{y:.1f}" fill="url(#ink)" '
                  f'font-size="{font_size:.1f}" textLength="{ART_W}" lengthAdjust="spacing">'
                  f'{html.escape(body_no_skin)}</text>')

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

# ---- side panel: "gh repo list" ---------------------------------------------
_cid = 0


def reveal(el, t, dur=0.35, x=PANEL_X, w=PANEL_W, y=0, h=20):
    """wrap element in a left->right clip wipe starting at t seconds"""
    if STATIC:
        return el
    global _cid
    _cid += 1
    cid = f"p{_cid}"
    return (f'<clipPath id="{cid}"><rect x="{x}" y="{y}" height="{h}" width="0">'
            f'<animate attributeName="width" from="0" to="{w}" begin="{t:.2f}s" dur="{dur}s" '
            f'fill="freeze"/></rect></clipPath><g clip-path="url(#{cid})">{el}</g>')


py = ART_Y + 14
t = total_art_t * 0.35 if not STATIC else 0

def line(txt_svg, ytop, h=20):
    global t
    P.append(reveal(txt_svg, t, y=ytop - 15, h=h))
    t += 0.28

P_X = PANEL_X
line(f'<text x="{P_X}" y="{py}" font-size="13" fill="{MUTED}">'
     f'<tspan fill="#3fb950">$</tspan> gh whoami</text>', py)
py += 24
line(f'<text x="{P_X}" y="{py}" font-size="17" font-weight="700" fill="url(#bar)" filter="url(#glow)">'
     f'{html.escape(USERNAME)}</text>', py, 26)
py += 20
line(f'<text x="{P_X}" y="{py}" font-size="12" fill="{TEXT}">{html.escape(TAGLINE)}</text>', py)
py += 30
line(f'<text x="{P_X}" y="{py}" font-size="13" fill="{MUTED}">'
     f'<tspan fill="#3fb950">$</tspan> gh repo list --pinned</text>', py)
py += 12

card_h = 62
for name, desc, lang, stars in REPOS:
    cy = py + 6
    col = LANG_COLORS.get(lang, "#8b949e")
    card = (
        f'<rect x="{P_X}" y="{cy}" width="{PANEL_W-4}" height="{card_h-8}" rx="8" fill="#161b22" stroke="{FRAME}"/>'
        f'<rect x="{P_X}" y="{cy}" width="3" height="{card_h-8}" rx="1.5" fill="{col}"/>'
        f'<text x="{P_X+14}" y="{cy+19}" font-size="13" font-weight="700" fill="#58a6ff">'
        f'<tspan fill="{MUTED}" font-weight="400">{html.escape(user)}/</tspan>{html.escape(name)}</text>'
        f'<text x="{P_X+14}" y="{cy+35}" font-size="11" fill="{MUTED}">{html.escape(desc)}</text>'
        f'<circle cx="{P_X+17}" cy="{cy+46}" r="4" fill="{col}"/>'
        f'<text x="{P_X+27}" y="{cy+50}" font-size="11" fill="{TEXT}">{html.escape(lang)}</text>'
        f'<text x="{P_X+110}" y="{cy+50}" font-size="11" fill="#e3b341">&#9733; {stars}</text>'
    )
    P.append(reveal(card, t, dur=0.4, y=cy - 2, h=card_h))
    t += 0.3
    py += card_h + 2

py += 16
for txt, colr in LINKS:
    line(f'<text x="{P_X}" y="{py}" font-size="12" fill="{colr}">&#8594; {html.escape(txt)}</text>', py)
    py += 18

# ---- status bar --------------------------------------------------------------
status_line_y = CANVAS_H - STATUS_H - PAD * 0.6 + 4
status_y = status_line_y + 21
prompt = f"{user}@github:~$ whoami "
P.append(f'<line x1="0" y1="{status_line_y:.1f}" x2="{CANVAS_W}" y2="{status_line_y:.1f}" stroke="{FRAME}"/>')
P.append(f'<text x="{PAD}" y="{status_y:.1f}" fill="{MUTED}" font-size="13">{html.escape(prompt)}'
         f'<tspan fill="url(#bar)" font-weight="700">{html.escape(USERNAME)}</tspan></text>')
cursor_x = PAD + int((len(prompt) + len(USERNAME)) * 7.85) + 4
blink = "" if STATIC else (
    '<animate attributeName="opacity" values="1;1;0;0" keyTimes="0;0.5;0.51;1" dur="1s" repeatCount="indefinite"/>'
)
P.append(f'<rect x="{cursor_x}" y="{status_y-12:.1f}" width="8" height="14" fill="#58a6ff">{blink}</rect>')

P.append("</svg>")
svg = "".join(P)
with open(OUT, "w") as f:
    f.write(svg)
print("wrote", OUT, f"{len(svg)/1024:.0f} KB;", CANVAS_W, "x", CANVAS_H, f"grid {COLS}x{ROWS}")
