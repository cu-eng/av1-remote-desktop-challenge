"""Creates synthetic 1080p60 desktop clips (lossless). Usage: make_clips.py <public|hidden> <seed>"""
import subprocess, sys
from concurrent.futures import ProcessPoolExecutor
import numpy as np
from PIL import Image, ImageDraw, ImageFont
W, H, N = 1920, 1080, 240
MONO, SANS = "/System/Library/Fonts/Menlo.ttc", "/System/Library/Fonts/HelveticaNeue.ttc"
WORDS = "return value index buffer frame window result update config stream packet client server render layout cursor event handle state cache token parse write read open close async await error user report total month price order invoice budget meeting project delivery customer answer question important weather travel kitchen garden music light river mountain".split()

def photo(r, w, h):
    a = np.zeros((h, w, 3), np.float32)
    for o in range(2, 9):
        n = 2 ** o
        g = Image.fromarray((r.random((max(2, n * h // w + 1), n, 3)) * 255).astype(np.uint8)).resize((w, h), Image.BICUBIC)
        a += (np.asarray(g, np.float32) - 128) / 1.7 ** (o - 2)
    return np.clip(a * .8 + r.integers(80, 170, 3), 0, 255).astype(np.uint8)

def text_page(r, w, h, bg, colors, size, font, code):
    im = Image.new("RGB", (w, h), bg); d = ImageDraw.Draw(im); f = ImageFont.truetype(font, size); y = 8; ind = 0
    while y < h - size:
        if r.random() < .12: y += int(size * 1.5); continue
        x = 20
        if code: ind = int(np.clip(ind + r.integers(-1, 2), 0, 6)); d.text((x, y), str(y // size), fill=(120, 120, 120), font=f); x = 90 + ind * size * 2
        for _ in range(r.integers(2, 9) if code else 40):
            t = WORDS[r.integers(len(WORDS))] + (["(", ") ", " = ", ".", ", ", "; "][r.integers(6)] if code else " ")
            tw = d.textlength(t, font=f)
            if x + tw > w - 20: break
            d.text((x, y), t, fill=tuple(int(v) for v in colors[r.integers(len(colors))]), font=f); x += tw
        y += int(size * 1.5)
    return np.asarray(im).copy()

def window(content, title, bar):
    h, w, _ = content.shape
    a = np.empty((h + 32, w, 3), np.uint8); a[:32] = bar; a[32:] = content; im = Image.fromarray(a); d = ImageDraw.Draw(im)
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]): d.ellipse((12 + i * 20, 10, 24 + i * 20, 22), fill=c)
    d.text((w // 2 - 60, 8), title, fill=(130, 130, 130), font=ImageFont.truetype(SANS, 14)); d.rectangle((0, 0, w - 1, h + 31), outline=(120, 120, 120))
    return np.asarray(im)

def put(f, a, x, y):
    x, y = int(x), int(y); x0, y0, x1, y1 = max(x, 0), max(y, 0), min(x + a.shape[1], W), min(y + a.shape[0], H)
    if x1 > x0 and y1 > y0: f[y0:y1, x0:x1] = a[y0 - y:y1 - y, x0 - x:x1 - x]

def palette(r, dark):
    base = r.integers(150, 256, (5, 3)) if dark else r.integers(0, 110, (5, 3))
    return tuple(int(v) for v in (r.integers(18, 48, 3) if dark else r.integers(243, 256, 3))), base

def scene_code(r):
    bg, col = palette(r, True); s = int(r.integers(15, 20)); page = text_page(r, W - 260, 5200, bg, col, s, MONO, True)
    side = text_page(r, 260, H, tuple(min(255, v + 10) for v in bg), [(170, 170, 170)], 14, SANS, False)
    font = ImageFont.truetype(MONO, s); v = r.integers(3, 14); line = "".join(WORDS[i] + " " for i in r.integers(0, len(WORDS), 14)); y0 = int(r.integers(200, 800)) ; pos = 0
    for t in range(N):
        if 80 <= t < 150: pos += v                      # smooth scroll
        if t in (165, 180, 195): pos += H - 100          # page jumps
        f = np.empty((H, W, 3), np.uint8); f[:, :260] = side; f[:, 260:] = page[pos:pos + H]
        im = Image.fromarray(f); d = ImageDraw.Draw(im); k = min(t, 80) // 3 + max(0, t - 200) // 3
        d.rectangle((340, y0, W, y0 + int(s * 1.4)), fill=tuple(min(255, c + 14) for c in bg)); d.text((350, y0 + 2), line[:k], fill=(230, 230, 230), font=font)
        if t // 30 % 2 == 0: x = 350 + d.textlength(line[:k], font=font); d.rectangle((x, y0, x + 2, y0 + s + 4), fill=(255, 255, 255))
        yield np.asarray(im)

def scene_office(r):
    desk = photo(r, W, H); bg, col = palette(r, False); doc = window(text_page(r, 1200, 860, bg, col[:2], 17, SANS, False), "Report", (225, 225, 228))
    sheet = np.full((560, 900, 3), 255, np.uint8); sheet[::28] = 205; sheet[:, ::100] = 205; im = Image.fromarray(sheet); d = ImageDraw.Draw(im); f = ImageFont.truetype(SANS, 14)
    for y in range(6, 550, 28):
        for x in range(8, 890, 100): d.text((x, y), f"{r.random() * 9999:.2f}", fill=(30, 30, 30), font=f)
    tab = window(np.asarray(im), "Budget", (225, 225, 228)); menu = text_page(r, 260, 330, (250, 250, 250), [(20, 20, 20)], 16, SANS, False)
    x, y = float(r.integers(200, 900)), float(r.integers(80, 400)); vx, vy = r.uniform(4, 13) * r.choice([-1, 1]), r.uniform(-5, 5)
    for t in range(N):
        if 40 <= t < 140:
            x += vx; y += vy
            if not 0 < x < W - 900: vx = -vx
            if not 30 < y < H - 600: vy = -vy
        g = desk.copy(); put(g, doc, 90, 70); put(g, tab, x, y)
        if 160 <= t < 195: put(g, menu, 300, 110)
        if t >= 215: put(g, doc, 90, 70)                 # window switch
        yield g

def scene_web(r):
    bg, col = palette(r, bool(r.integers(2))); page = text_page(r, W, 6400, bg, col[:3], int(r.integers(16, 22)), SANS, False)
    for y in range(150, 6000, 620): w = int(r.integers(500, 900)); x = int(r.integers(60, W - w - 60)); page[y:y + 380, x:x + w] = photo(r, w, 380)
    pos = 0.; v = 0.; kicks = set(int(k) for k in r.integers(20, 215, 7))
    for t in range(N):
        if t in kicks: v += r.uniform(25, 60)            # wheel/trackpad scroll with inertia
        pos = min(pos + v, 6400 - H); v *= .93
        yield page[int(pos):int(pos) + H]

def scene_video(r):
    bg, col = palette(r, bool(r.integers(2))); base = text_page(r, W, H, bg, col[:3], 17, SANS, False); big = photo(r, 2200, 1400); fg = photo(r, 300, 300)
    vw, vh = 1120, 630; x, y = int(r.integers(20, W - vw - 20)), int(r.integers(20, H - vh - 20)); a, b = r.uniform(.01, .03, 2)
    yy, xx = np.mgrid[:300, :300]; mask = ((xx - 150) ** 2 + (yy - 150) ** 2 < 145 ** 2)[..., None]
    for t in range(N):
        cx, cy = int(500 + 450 * np.sin(a * t)), int(350 + 330 * np.sin(b * t + 1)); v = big[cy:cy + vh, cx:cx + vw].astype(np.int16)
        if t >= 130: v = 255 - v[:, ::-1]                # cut inside the video
        px, py = int(400 + 380 * np.sin(.05 * t)), int(160 + 150 * np.cos(.07 * t)); v[py:py + 300, px:px + 300] = np.where(mask, fg, v[py:py + 300, px:px + 300])
        v = v + np.rint(r.normal(0, 2.5, (vh, vw, 1))).astype(np.int16)
        f = base.copy(); f[y:y + vh, x:x + vw] = np.clip(v, 0, 255); yield f

SCENES = dict(code=scene_code, office=scene_office, web=scene_web, video=scene_video)
def make(a):
    name, folder, seed = a; r = np.random.default_rng([seed, list(SCENES).index(name)])
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", "60", "-i", "-", "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-pix_fmt", "yuv420p", "-c:v", "libx264", "-qp", "0", "-preset", "ultrafast", "-threads", "2", f"clips/{folder}/{name}.mkv"], stdin=subprocess.PIPE)
    n = 0
    for f in SCENES[name](r): p.stdin.write(np.ascontiguousarray(f).tobytes()); n += 1
    p.stdin.close(); assert p.wait() == 0 and n == N; return f"{folder}/{name}: {n} frames"
if __name__ == "__main__":
    with ProcessPoolExecutor(4) as ex:
        for x in ex.map(make, [(s, sys.argv[1], int(sys.argv[2])) for s in SCENES]): print(x, flush=True)
