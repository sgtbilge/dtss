#!/usr/bin/env python3
"""Generate retro CRT AppIcon PNGs for DTSSTerminal using pure Python stdlib."""

from __future__ import annotations

import json
import math
import struct
import zlib
from pathlib import Path

OUT_DIR = Path(__file__).resolve().parent / "Sources" / "Assets.xcassets"
ICONSET_DIR = OUT_DIR / "AppIcon.appiconset"

# 7x5 bitmap glyph masks for crisp CRT screen artwork: ">_"
GLYPHS = {
    ">": [
        "1000",
        "0100",
        "0010",
        "0100",
        "1000",
    ],
    "D": [
        "1110",
        "1001",
        "1001",
        "1001",
        "1110",
    ],
    "T": [
        "1111",
        "0110",
        "0110",
        "0110",
        "0110",
    ],
    "S": [
        "0111",
        "1000",
        "0110",
        "0001",
        "1110",
    ],
}


def encode_png_rgba(width: int, height: int, pixels: bytearray) -> bytes:
    """Encode RGBA byte buffer into a PNG file."""
    raw = bytearray()
    stride = width * 4
    for y in range(height):
        raw.append(0)  # Filter type 0 (None)
        raw.extend(pixels[y * stride:(y + 1) * stride])

    def chunk(tag: bytes, data: bytes) -> bytes:
        return (
            struct.pack(">I", len(data))
            + tag
            + data
            + struct.pack(">I", zlib.crc32(tag + data) & 0xFFFFFFFF)
        )

    ihdr = struct.pack(">IIBBBBB", width, height, 8, 6, 0, 0, 0)
    idat = zlib.compress(bytes(raw), level=6)
    return b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr) + chunk(b"IDAT", idat) + chunk(b"IEND", b"")


def rounded_box_sdf(px: float, py: float, bx: float, by: float, r: float) -> float:
    qx = abs(px) - (bx - r)
    qy = abs(py) - (by - r)
    return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0) - r


def clamp_u8(v: float) -> int:
    return max(0, min(255, int(round(v))))


def sample_glyph(nx: float, ny: float) -> float:
    """Sample glowing 'DTSS' + '>' prompt inside normalized CRT coordinates (-1..1)."""
    # Upper row: '>' and cursor block
    # Centered 'DTSS' across x in [-0.68, 0.68], y in [-0.30, 0.25]
    glow = 0.0

    # Draw subtle top prompt bar: ">_"
    if -0.68 <= nx <= -0.38 and -0.44 <= ny <= -0.18:
        gx = int((nx - (-0.68)) / 0.30 * 4.0)
        gy = int((ny - (-0.44)) / 0.26 * 5.0)
        if 0 <= gx < 4 and 0 <= gy < 5 and GLYPHS[">"][gy][gx] == "1":
            glow = 1.0
    if -0.30 <= nx <= -0.06 and -0.44 <= ny <= -0.18:
        glow = max(glow, 0.95)

    # Lower row: "DTSS"
    chars = ["D", "T", "S", "S"]
    start_x = -0.68
    char_w = 0.30
    gap = 0.06
    for idx, ch in enumerate(chars):
        x0 = start_x + idx * (char_w + gap)
        x1 = x0 + char_w
        if x0 <= nx <= x1 and 0.02 <= ny <= 0.42:
            gx = int((nx - x0) / char_w * 4.0)
            gy = int((ny - 0.02) / 0.40 * 5.0)
            if 0 <= gx < 4 and 0 <= gy < 5 and GLYPHS[ch][gy][gx] == "1":
                glow = 1.0
    return glow


def render_icon(size: int) -> bytes:
    pixels = bytearray(size * size * 4)
    for y in range(size):
        ny = (y + 0.5) / size * 2.0 - 1.0
        for x in range(size):
            nx = (x + 0.5) / size * 2.0 - 1.0
            d_outer = rounded_box_sdf(nx, ny, 0.92, 0.92, 0.24)
            if d_outer > 0.03:
                alpha = 0.0
                r = g = b = 0.0
            else:
                alpha = 255.0 if d_outer < -0.01 else clamp_u8(255.0 * (0.03 - d_outer) / 0.04)
                # Putty/charcoal vintage CRT bezel
                bezel_grad = 1.0 - 0.22 * (nx * 0.4 + ny * 0.6)
                r = 58.0 * bezel_grad
                g = 61.0 * bezel_grad
                b = 54.0 * bezel_grad

                # Inner CRT recess & curved glass
                d_bevel = rounded_box_sdf(nx, ny + 0.02, 0.76, 0.66, 0.14)
                if d_bevel < 0.04:
                    r *= 0.42
                    g *= 0.44
                    b *= 0.40

                d_glass = rounded_box_sdf(nx, ny + 0.02, 0.70, 0.60, 0.12)
                if d_glass < 0.0:
                    gx = nx / 0.70
                    gy = (ny + 0.02) / 0.60
                    # Curvature distortion
                    r2 = gx * gx + gy * gy
                    ux = gx * (1.0 + 0.10 * r2)
                    uy = gy * (1.0 + 0.10 * r2)

                    # Base P31 dark phosphor glass + vignette
                    vig = max(0.25, 1.0 - 0.42 * r2)
                    r, g, b = 4.0 * vig, 22.0 * vig, 11.0 * vig

                    # Glyph + slight bloom halo
                    fg = sample_glyph(ux, uy)
                    halo = 0.0
                    for ox, oy in ((-0.04, 0), (0.04, 0), (0, -0.04), (0, 0.04)):
                        halo += sample_glyph(ux + ox, uy + oy) * 0.18
                    intensity = min(1.3, fg + halo)

                    # Scanlines
                    scan = 0.84 + 0.16 * math.sin((y / max(1, size)) * 110.0 * math.pi)
                    intensity *= scan

                    r += 38.0 * intensity
                    g += 245.0 * intensity
                    b += 105.0 * intensity

                    # Upper-left CRT glass sheen
                    sheen = max(0.0, 1.0 - math.hypot(gx + 0.45, gy + 0.45) * 1.15)
                    r += 24.0 * sheen * sheen
                    g += 34.0 * sheen * sheen
                    b += 28.0 * sheen * sheen

                # Power LED in lower-right bezel corner
                led_d = math.hypot(nx - 0.58, ny - 0.78)
                if led_d < 0.055:
                    led_g = max(0.0, 1.0 - led_d / 0.055)
                    r += 255.0 * led_g
                    g += 70.0 * led_g
                    b += 45.0 * led_g

            idx = (y * size + x) * 4
            pixels[idx] = clamp_u8(r)
            pixels[idx + 1] = clamp_u8(g)
            pixels[idx + 2] = clamp_u8(b)
            pixels[idx + 3] = clamp_u8(alpha)

    return encode_png_rgba(size, size, pixels)


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    ICONSET_DIR.mkdir(parents=True, exist_ok=True)

    (OUT_DIR / "Contents.json").write_text(
        json.dumps({"info": {"author": "xcode", "version": 1}}, indent=2) + "\n",
        encoding="utf-8",
    )

    specs = [
        (16, "16x16", "1x", "icon_16x16.png"),
        (32, "16x16", "2x", "icon_16x16@2x.png"),
        (32, "32x32", "1x", "icon_32x32.png"),
        (64, "32x32", "2x", "icon_32x32@2x.png"),
        (128, "128x128", "1x", "icon_128x128.png"),
        (256, "128x128", "2x", "icon_128x128@2x.png"),
        (256, "256x256", "1x", "icon_256x256.png"),
        (512, "256x256", "2x", "icon_256x256@2x.png"),
        (512, "512x512", "1x", "icon_512x512.png"),
        (1024, "512x512", "2x", "icon_512x512@2x.png"),
    ]

    cache: dict[int, bytes] = {}
    images = []
    for px, size_str, scale, fname in specs:
        if px not in cache:
            cache[px] = render_icon(px)
        (ICONSET_DIR / fname).write_bytes(cache[px])
        images.append({
            "filename": fname,
            "idiom": "mac",
            "scale": scale,
            "size": size_str,
        })

    (ICONSET_DIR / "Contents.json").write_text(
        json.dumps({"images": images, "info": {"author": "xcode", "version": 1}}, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"Generated {len(specs)} icon files in {ICONSET_DIR}")


if __name__ == "__main__":
    main()
