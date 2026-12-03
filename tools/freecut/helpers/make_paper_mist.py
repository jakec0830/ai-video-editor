#!/usr/bin/env python3
"""
make_paper_mist.py — 產生「紙霧轉場」(transitions.py 的 mist 配方)用的那張紙。

一張 1080 x 2600 的直式長條 PNG:中間是水彩紙(米色 + 纖維 + 顆粒),
上下兩邊是不規則的波浪邊,邊外還有一圈半透明的「霧」。
mist 配方把它從畫面底下往上推過去:先蓋住舊畫面,換畫面,再往上離開露出新畫面。

做法改寫自 Lemo-Opuscar 的 watercolor 風格(MIT 授權,版權聲明見檔尾):
  - 紙的質感 = styles/watercolor/demo/paper.py(改成直式、可以設尺寸)
  - 波浪邊   = styles/watercolor/demo/main.js 的 drawMist(兩層:前面一層 55% 透明、後面一層實的)

用法(只有要重做這張圖才需要跑;成品已經在 素材庫/預設包/轉場素材/紙霧-1.png):
    python3 make_paper_mist.py [輸出.png]
需要 numpy + Pillow。
"""
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

W, H = 1080, 2600          # 長條要比畫面(1920)高,正中間那一刻才能整個蓋滿
LEAD_EDGE, MAIN_EDGE = 90, 200   # 霧邊 / 實邊 中心線離長條上下緣的距離(px)
AMP = 75                   # 波浪上下幅度(px),對應 drawMist 的 (vnoise-0.5)*160
LEAD_ALPHA = 0.55          # 前面那層霧的透明度(drawMist 原值)
PAPER = np.array([241, 233, 218], np.float32)   # #f1e9da,watercolor 的紙色
rng = np.random.default_rng(3)


def smooth_noise(scale, w=W, h=H):
    gh, gw = h // scale + 2, w // scale + 2
    n = rng.standard_normal((gh, gw)).astype(np.float32)
    im = Image.fromarray(((n - n.min()) / (n.max() - n.min()) * 255).astype(np.uint8)).resize(
        (w + 2 * scale, h + 2 * scale), Image.BICUBIC)
    return np.asarray(im, np.float32)[scale:scale + h, scale:scale + w] / 255 - 0.5


def paper_texture():
    """paper.py 的做法:大中小三層雜訊讓紙色有起伏 + 2600 條纖維 + 顆粒。"""
    m = smooth_noise(240) * 0.9 + smooth_noise(90) * 0.5 + smooth_noise(25) * 0.25
    img = PAPER[None, None, :] * (1 + m[..., None] * 0.035)
    fib = Image.new("L", (W, H), 0)
    d = ImageDraw.Draw(fib)
    for _ in range(int(2600 * (W * H) / (1920 * 1080))):
        x, y = rng.uniform(0, W), rng.uniform(0, H)
        a, L = rng.uniform(0, np.pi), rng.uniform(8, 40)
        pts = [(x, y)]
        for _k in range(4):
            a += rng.normal(0, .35); x += np.cos(a) * L / 4; y += np.sin(a) * L / 4; pts.append((x, y))
        d.line(pts, fill=int(rng.uniform(40, 140)), width=1)
    fib = np.asarray(fib.filter(ImageFilter.GaussianBlur(.6)), np.float32) / 255
    sign = np.where(smooth_noise(6) > 0, 1, -1)
    img = img * (1 - fib[..., None] * 0.035 * sign[..., None])
    img += rng.normal(0, 1.6, (H, W, 1))
    return img


# drawMist 的 vnoise:hash + smoothstep 內插,一維
def _hash(n):
    n = np.sin(n * 127.1 + 311.7) * 43758.5453
    return n - np.floor(n)


def vnoise(x):
    i = np.floor(x); f = x - i; u = f * f * (3 - 2 * f)
    return _hash(i) + (_hash(i + 1) - _hash(i)) * u


def edge(center, lift, flip):
    """一條波浪邊的 y 座標(每個 x 一個)。lift 換一組雜訊(drawMist 兩層用不同 lift)。"""
    x = np.arange(W, dtype=np.float64)
    wave = (vnoise(x * .006 + lift + (37 if flip else 0)) - .5) * 2 * AMP + np.sin(x * .01 + lift) * 10
    return center + wave


def band_alpha(top_center, lift):
    """上下各一條波浪邊,中間 = 1。"""
    yy = np.arange(H, dtype=np.float64)[:, None]
    top = edge(top_center, lift, False)[None, :]
    bot = (H - edge(top_center, lift + 5, True))[None, :]
    a = ((yy >= top) & (yy <= bot)).astype(np.float32)
    return np.asarray(Image.fromarray((a * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(1.2)), np.float32) / 255


def main(out):
    tex = paper_texture()
    lead = band_alpha(LEAD_EDGE, 120.0) * LEAD_ALPHA
    main_a = band_alpha(MAIN_EDGE, 0.0)
    alpha = main_a + lead * (1 - main_a)
    # 水彩乾掉時邊緣顏料會積一點(很淡),讓紙邊在亮背景上也看得出來
    rim = np.clip(main_a - np.asarray(Image.fromarray((main_a * 255).astype(np.uint8)).filter(
        ImageFilter.MinFilter(9)), np.float32) / 255, 0, 1)
    rim = np.asarray(Image.fromarray((rim * 255).astype(np.uint8)).filter(ImageFilter.GaussianBlur(3)), np.float32) / 255
    rgb = tex * (1 - rim[..., None] * 0.07)
    rgba = np.dstack([np.clip(rgb, 0, 255), np.clip(alpha * 255, 0, 255)]).astype(np.uint8)
    Image.fromarray(rgba, "RGBA").save(out, optimize=True)
    print(f"寫好 {out}  {W}x{H}")


if __name__ == "__main__":
    kit = Path(__file__).resolve().parents[3]
    main(sys.argv[1] if len(sys.argv) > 1 else str(kit / "素材庫/預設包/轉場素材/紙霧-1.png"))

# ---------------------------------------------------------------------------
# 改寫來源的授權(MIT):
# Lemo-Opuscar
# Copyright (c) 2026 SecondFirst Pty Ltd, trading as LemoLab
# https://github.com/lemomo-ai/lemo-opuscar
#
# Permission is hereby granted, free of charge, to any person obtaining a copy of this software and
# associated documentation files (the "Software"), to deal in the Software without restriction, including
# without limitation the rights to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
# copies of the Software, and to permit persons to whom the Software is furnished to do so, subject to the
# following conditions:
#
# The above copyright notice and this permission notice shall be included in all copies or substantial
# portions of the Software.
#
# THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR IMPLIED, INCLUDING BUT NOT
# LIMITED TO THE WARRANTIES OF MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO
# EVENT SHALL THE AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY, WHETHER
# IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM, OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE
# USE OR OTHER DEALINGS IN THE SOFTWARE.
