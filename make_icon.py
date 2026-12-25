"""Generate MWFmanager app icons (no third-party image libs).
- icon.ico : Windows
- icon.icns: macOS
- icon.png : Linux
"""

from __future__ import annotations

import math
import struct
import zlib
from pathlib import Path

BASE = 256


def clamp(v: float, lo: float, hi: float) -> float:
    return lo if v < lo else hi if v > hi else v


def lerp(a: float, b: float, t: float) -> float:
    return a + (b - a) * t


def mix(c1: tuple[int, int, int, int], c2: tuple[int, int, int, int], t: float) -> tuple[int, int, int, int]:
    t = clamp(t, 0.0, 1.0)
    return (
        int(lerp(c1[0], c2[0], t)),
        int(lerp(c1[1], c2[1], t)),
        int(lerp(c1[2], c2[2], t)),
        int(lerp(c1[3], c2[3], t)),
    )


def rounded_rect_sdf(x: float, y: float, cx: float, cy: float, w: float, h: float, r: float) -> float:
    # signed distance to rounded rectangle centered at cx,cy
    dx = abs(x - cx) - (w / 2 - r)
    dy = abs(y - cy) - (h / 2 - r)
    outside = math.hypot(max(dx, 0.0), max(dy, 0.0))
    inside = min(max(dx, dy), 0.0)
    return outside + inside - r


def put_pixel(buf: bytearray, size: int, x: int, y: int, color: tuple[int, int, int, int]) -> None:
    if x < 0 or y < 0 or x >= size or y >= size:
        return
    i = (y * size + x) * 4
    sr, sg, sb, sa = color
    if sa <= 0:
        return
    if sa >= 255:
        buf[i:i+4] = bytes((sr, sg, sb, 255))
        return
    # alpha blend over existing
    dr, dg, db, da = buf[i:i+4]
    sa_f = sa / 255.0
    da_f = da / 255.0
    out_a = sa_f + da_f * (1 - sa_f)
    if out_a <= 0:
        buf[i:i+4] = b"\x00\x00\x00\x00"
        return
    out_r = (sr * sa_f + dr * da_f * (1 - sa_f)) / out_a
    out_g = (sg * sa_f + dg * da_f * (1 - sa_f)) / out_a
    out_b = (sb * sa_f + db * da_f * (1 - sa_f)) / out_a
    buf[i:i+4] = bytes((int(out_r), int(out_g), int(out_b), int(out_a * 255)))


def fill_rounded_rect(buf: bytearray, size: int, cx: float, cy: float, w: float, h: float, r: float,
                      color_top: tuple[int, int, int, int], color_bottom: tuple[int, int, int, int],
                      border: tuple[int, int, int, int] | None = None, border_w: float = 0.0) -> None:
    x0 = max(0, int(cx - w / 2 - 2))
    x1 = min(size, int(cx + w / 2 + 3))
    y0 = max(0, int(cy - h / 2 - 2))
    y1 = min(size, int(cy + h / 2 + 3))
    for y in range(y0, y1):
        ty = (y - (cy - h / 2)) / max(h, 1)
        base = mix(color_top, color_bottom, ty)
        for x in range(x0, x1):
            d = rounded_rect_sdf(x + 0.5, y + 0.5, cx, cy, w, h, r)
            if d <= 0.8:
                alpha = 1.0 - clamp(d + 0.2, 0.0, 1.0)
                c = (base[0], base[1], base[2], int(base[3] * alpha))
                put_pixel(buf, size, x, y, c)
                if border and border_w > 0 and d > -border_w:
                    # border blend near edge
                    bt = clamp((d + border_w) / max(border_w, 1e-6), 0.0, 1.0)
                    bc = (border[0], border[1], border[2], int(border[3] * alpha * (0.35 + 0.65 * (1 - abs(bt - 0.5) * 2))))
                    put_pixel(buf, size, x, y, bc)


def draw_line(buf: bytearray, size: int, x0: float, y0: float, x1: float, y1: float, thickness: float, color: tuple[int, int, int, int]) -> None:
    # simple distance-to-segment rasterization
    minx = int(min(x0, x1) - thickness - 2)
    maxx = int(max(x0, x1) + thickness + 3)
    miny = int(min(y0, y1) - thickness - 2)
    maxy = int(max(y0, y1) + thickness + 3)
    vx, vy = x1 - x0, y1 - y0
    seg2 = vx * vx + vy * vy or 1.0
    for y in range(max(0, miny), min(size, maxy)):
        for x in range(max(0, minx), min(size, maxx)):
            px, py = x + 0.5, y + 0.5
            t = clamp(((px - x0) * vx + (py - y0) * vy) / seg2, 0.0, 1.0)
            cx = x0 + vx * t
            cy = y0 + vy * t
            d = math.hypot(px - cx, py - cy)
            if d <= thickness + 0.8:
                a = 1.0 - clamp((d - thickness + 0.8) / 1.6, 0.0, 1.0)
                put_pixel(buf, size, x, y, (color[0], color[1], color[2], int(color[3] * a)))


def draw_text_M(buf: bytearray, size: int, cx: float, cy: float, w: float, h: float, thickness: float, color: tuple[int, int, int, int]) -> None:
    # draw stylized M using lines
    x0 = cx - w / 2
    x1 = cx + w / 2
    y0 = cy - h / 2
    y1 = cy + h / 2
    midx = cx
    midy = cy + h * 0.05
    draw_line(buf, size, x0, y1, x0, y0, thickness, color)
    draw_line(buf, size, x0, y0, midx, midy, thickness, color)
    draw_line(buf, size, midx, midy, x1, y0, thickness, color)
    draw_line(buf, size, x1, y0, x1, y1, thickness, color)


def make_icon(size: int) -> bytes:
    s = size
    scale = s / BASE
    buf = bytearray(s * s * 4)

    # background rounded square
    pad = 14 * scale
    cx = cy = s / 2
    w = h = s - pad * 2
    r = 46 * scale
    # shadow
    fill_rounded_rect(buf, s, cx, cy + 4 * scale, w, h, r,
                      (0, 0, 0, 55), (0, 0, 0, 55))
    # main bg
    fill_rounded_rect(buf, s, cx, cy, w, h, r,
                      (30, 58, 110, 255), (17, 28, 56, 255),
                      border=(130, 180, 255, 120), border_w=2.2 * scale)

    # subtle inner glow
    fill_rounded_rect(buf, s, cx, cy - 18 * scale, w - 18 * scale, h - 48 * scale, 34 * scale,
                      (90, 150, 255, 28), (90, 150, 255, 0))

    # three stacked "weight files" cards
    card_w = 150 * scale
    card_h = 34 * scale
    card_r = 8 * scale
    base_y = 78 * scale
    gap = 28 * scale
    left = cx
    colors = [
        ((86, 196, 255, 235), (44, 130, 220, 235)),
        ((120, 230, 170, 235), (52, 168, 120, 235)),
        ((255, 196, 110, 235), (225, 130, 60, 235)),
    ]
    for i in range(3):
        yy = base_y + i * gap
        xx = left + (i - 1) * 5 * scale
        fill_rounded_rect(buf, s, xx, yy, card_w, card_h, card_r, colors[i][0], colors[i][1], border=(255,255,255,90), border_w=1.2*scale)
        # small "lines" on card
        line_y = yy - 4 * scale
        for j in range(2):
            ly = line_y + j * 8 * scale
            x0 = xx - card_w/2 + 14 * scale
            x1 = xx + card_w/2 - 14 * scale - (10*scale if j==1 else 0)
            draw_line(buf, s, x0, ly, x1, ly, 1.6 * scale, (255, 255, 255, 110))

    # big M
    draw_text_M(buf, s, cx - 34 * scale, 168 * scale, 70 * scale, 66 * scale, 7.0 * scale, (240, 247, 255, 245))
    # W (as inverted M / two Vs) to suggest MWF
    # draw W by lines
    wx = cx + 42 * scale
    wy = 168 * scale
    ww = 62 * scale
    wh = 66 * scale
    x0 = wx - ww/2; x1 = wx + ww/2; y0 = wy - wh/2; y1 = wy + wh/2; mid = wx
    col = (190, 225, 255, 235)
    t = 5.8 * scale
    draw_line(buf, s, x0, y0, x0 + ww*0.25, y1, t, col)
    draw_line(buf, s, x0 + ww*0.25, y1, mid, y0 + wh*0.35, t, col)
    draw_line(buf, s, mid, y0 + wh*0.35, x1 - ww*0.25, y1, t, col)
    draw_line(buf, s, x1 - ww*0.25, y1, x1, y0, t, col)

    # small "F" accent dot/mark
    fill_rounded_rect(buf, s, cx + 78 * scale, 146 * scale, 10*scale, 10*scale, 3*scale, (255,214,120,255), (255,170,70,255))

    # bottom label bar hint (no text, just nodes)
    # draw 3 connector dots to imply management/network
    for i, dx in enumerate([-44, 0, 44]):
        px = cx + dx * scale
        py = 214 * scale
        fill_rounded_rect(buf, s, px, py, 10*scale, 10*scale, 5*scale, (180,220,255,230), (120,170,255,230))
        if i > 0:
            prev = cx + [-44,0,44][i-1] * scale
            draw_line(buf, s, prev + 6*scale, py, px - 6*scale, py, 1.8*scale, (150,200,255,140))

    return _encode_png(buf, s, s)


def _encode_png(rgba: bytes | bytearray, width: int, height: int) -> bytes:
    raw = bytearray()
    row_bytes = width * 4
    for y in range(height):
        raw.append(0)
        start = y * row_bytes
        raw.extend(rgba[start:start+row_bytes])
    def chunk(tag: bytes, data: bytes) -> bytes:
        return struct.pack(">I", len(data)) + tag + data + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", zlib.compress(bytes(raw), 9)) + chunk(b"IEND", b"")


def _ico_bytes(images: list[tuple[int, bytes]]) -> bytes:
    # images: (size, png_bytes)
    header = struct.pack("<HHH", 0, 1, len(images))
    entries = bytearray()
    offset = 6 + 16 * len(images)
    blobs = bytearray()
    for size, png in images:
        w = size if size < 256 else 0
        h = size if size < 256 else 0
        entries.extend(struct.pack("<BBBBHHII", w, h, 0, 0, 1, 32, len(png), offset))
        blobs.extend(png)
        offset += len(png)
    return header + bytes(entries) + bytes(blobs)


def _icns_bytes() -> bytes:
    entries: list[tuple[bytes, int]] = [
        (b"icp4", 16), (b"icp5", 32), (b"icp6", 64), (b"ic07", 128),
        (b"ic08", 256), (b"ic09", 512), (b"ic10", 1024), (b"ic11", 32), (b"ic12", 64), (b"ic13", 256), (b"ic14", 512),
    ]
    body = bytearray()
    cache: dict[int, bytes] = {}
    for tag, size in entries:
        if size not in cache:
            cache[size] = make_icon(size)
        png = cache[size]
        body.extend(tag)
        body.extend(struct.pack(">I", len(png) + 8))
        body.extend(png)
    return b"icns" + struct.pack(">I", len(body) + 8) + bytes(body)


def main() -> None:
    here = Path(__file__).resolve().parent
    (here / "icon.png").write_bytes(make_icon(512))
    (here / "icon.ico").write_bytes(_ico_bytes([(256, make_icon(256)), (128, make_icon(128)), (64, make_icon(64)), (48, make_icon(48)), (32, make_icon(32)), (16, make_icon(16))]))
    (here / "icon.icns").write_bytes(_icns_bytes())
    print("icons written")


if __name__ == "__main__":
    main()
