#!/usr/bin/env python3
"""png2ico —— 把一张 PNG 图转成 Windows 多尺寸 .ico。

AI 生成的源图可能带白底、非正方形、尺寸很大。本脚本一次处理：
透明通道保护 → 正方形化（不拉扁）→ LANCZOS 缩放 → 打包多尺寸 → 回读校验。

用法：
    uv run --with pillow python tools/png2ico.py assets/fiorigo.png -o app.ico
    uv run --with pillow python tools/png2ico.py logo.png --bg "#FFFFFF"
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from PIL import Image

# Windows 建议应用图标至少含 16/24/32/48/256；给足 256 可保证系统只缩小、不放大
DEFAULT_SIZES: tuple[int, ...] = (16, 24, 32, 48, 64, 128, 256)
ICO_MAX_PX = 256


def hex_to_rgba(text: str) -> tuple[int, int, int, int]:
    """把 #RRGGBB / #RRGGBBAA 解析为 RGBA 元组。"""
    s = text.lstrip("#")
    if len(s) not in (6, 8):
        raise argparse.ArgumentTypeError(f"颜色需形如 #RRGGBB 或 #RRGGBBAA，收到：{text}")
    parts = [int(s[i : i + 2], 16) for i in range(0, len(s), 2)]
    r, g, b = parts[:3]
    return (r, g, b, parts[3] if len(parts) == 4 else 255)


def to_square(img: Image.Image, bg: tuple[int, int, int, int] | None) -> Image.Image:
    """非正方形图按比例缩放后居中放到正方形画布，避免被拉扁。"""
    w, h = img.size
    if w == h:
        return img
    side = max(w, h)
    canvas = Image.new("RGBA", (side, side), bg if bg is not None else (0, 0, 0, 0))
    canvas.alpha_composite(img, ((side - w) // 2, (side - h) // 2))
    return canvas


def build_ico(
    src: Path,
    dst: Path,
    sizes: tuple[int, ...],
    bg: tuple[int, int, int, int] | None,
) -> None:
    with Image.open(src) as raw:
        src_size = raw.size
        img = raw.convert("RGBA")  # 必须先转 RGBA，否则透明底会变黑底

    if max(src_size) < max(sizes):
        print(
            f"⚠️  源图只有 {src_size[0]}×{src_size[1]}，放到 {max(sizes)}px 会发虚，"
            f"建议用 ≥1024×1024 的源图",
            file=sys.stderr,
        )

    if bg is not None:  # 指定底色时先压平，避免半透明边缘发脏
        flat = Image.new("RGBA", img.size, bg)
        flat.alpha_composite(img)
        img = flat

    img = to_square(img, bg)
    img = img.resize((max(sizes), max(sizes)), Image.Resampling.LANCZOS)

    dst.parent.mkdir(parents=True, exist_ok=True)
    img.save(dst, format="ICO", sizes=[(s, s) for s in sizes])


def verify(dst: Path) -> list[int]:
    """回读 ico，确认每个尺寸真的打进去了。"""
    with Image.open(dst) as check:
        return sorted(size[0] for size in check.info.get("sizes", []))


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="PNG/JPG/WebP → Windows 多尺寸 .ico")
    p.add_argument("src", type=Path, help="源图（建议 ≥1024×1024 正方形）")
    p.add_argument("-o", "--out", type=Path, help="输出 .ico 路径（默认与源图同名）")
    p.add_argument(
        "-s",
        "--sizes",
        type=int,
        nargs="+",
        default=list(DEFAULT_SIZES),
        help=f"要打包的尺寸（默认 {' '.join(map(str, DEFAULT_SIZES))}，单边上限 256）",
    )
    p.add_argument(
        "--bg",
        type=hex_to_rgba,
        default=None,
        help="把透明区域压成指定底色，如 #FFFFFF；不填则保留透明",
    )
    args = p.parse_args(argv)

    if not args.src.is_file():
        print(f"❌ 找不到源图：{args.src}", file=sys.stderr)
        return 2

    sizes = tuple(sorted({s for s in args.sizes if s > 0}))
    if not sizes:
        print("❌ 至少要给一个尺寸", file=sys.stderr)
        return 2
    if max(sizes) > ICO_MAX_PX:
        print(f"❌ ICO 单边最大 {ICO_MAX_PX}px，收到 {max(sizes)}", file=sys.stderr)
        return 2

    dst = args.out or args.src.with_suffix(".ico")
    build_ico(args.src, dst, sizes, args.bg)
    actual = verify(dst)

    print(f"✅ {dst}  ({dst.stat().st_size / 1024:.1f} KB)")
    print(f"   已打包：{', '.join(f'{s}×{s}' for s in actual)}")
    if actual != list(sizes):
        print("⚠️  实际尺寸与请求不一致，请检查 Pillow 版本", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())