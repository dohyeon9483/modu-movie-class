"""영상의 한 장면 + 제목 → 쇼츠 · 릴스 표지(1080x1920)와 (선택) 가로 썸네일(1280x720). 글자 크기 · 대비 · 가림 영역을 재서 알려 준다.

    python cover.py pick   영상.mp4 --count 8 --out 후보.jpg                       # 1) 후보 장면 여러 개를 한 장에(시각 고르기)
    python cover.py make   영상.mp4 --time 3.2 --title "첫 줄|둘째 줄" --out cover.png     # 2) 표지 + 점검 그림
    python cover.py make   영상.mp4 --time 3.2 --title "첫 줄|둘째 줄" --out cover.png --thumb thumb.png   # 썸네일도
    python cover.py make   사진.png --title "…" --out cover.png                   # 그림 파일에서도

- 제목의 «|» 는 줄바꿈. 줄을 직접 나누는 것이 가장 읽기 좋다(안 나누면 폭에 맞춰 자동으로 나눈다).
- 결과: cover.png(올릴 그림) + cover_check.png(가림 영역 · 그리드에서 잘리는 칸 · 글자 상자를 겹친 점검 그림) + cover.json(잰 값).
- 기준값(글자 높이 · 대비)은 읽기 쉬움을 위한 출발점이다. 플랫폼이 정한 값이 아니다.
"""
import argparse
import io
import json
import re
import shutil
import subprocess
import sys
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFilter, ImageFont

# 윈도 콘솔(cp949)에서 -h · 한글 출력이 깨지지 않게
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
MIN_TEXT_H = 0.045      # 표지 높이 대비 글자 높이 하한(1920 이면 약 86px) — 작은 격자 칸에서도 읽히는 출발점
MIN_CONTRAST = 3.0      # WCAG 큰 글자 기준(AA). 테두리 · 그림자를 쓰면 실제로는 더 잘 읽힌다


def _safezones():
    """skills/_shared/safezones.py(가림 영역 공용 값)를 찾는다. 없으면 None."""
    for p in HERE.parents:
        if (p / "_shared" / "safezones.py").exists():
            sys.path.insert(0, str(p / "_shared"))
            import safezones
            return safezones
    return None


SZ = _safezones()


# ------------------------------------------------------------------ 그림 가져오기
def ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("ffmpeg 를 찾지 못했습니다. ffmpeg 를 설치하거나 `pip install imageio-ffmpeg` 를 하세요.")


IMG_EXT = {".png", ".jpg", ".jpeg", ".webp", ".bmp"}


def duration(src):
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", str(src)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    return int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0


def grab(src, t):
    src = Path(src)
    if src.suffix.lower() in IMG_EXT:
        return Image.open(io.BytesIO(src.read_bytes())).convert("RGB")
    r = subprocess.run([ffmpeg(), "-v", "error", "-ss", f"{t:.3f}", "-i", str(src), "-frames:v", "1", "-f", "image2pipe",
                        "-vcodec", "png", "-"], capture_output=True)
    if not r.stdout:
        sys.exit(f"{t}초 장면을 못 꺼냈습니다(영상 길이를 확인하세요).")
    return Image.open(io.BytesIO(r.stdout)).convert("RGB")


def fill(img, w, h, focus_x=0.5, focus_y=0.5):
    """비율을 지키며 w x h 를 꽉 채우게 키우고 넘치는 쪽을 자른다(focus = 남길 자리, 0~1)."""
    s = max(w / img.width, h / img.height)
    im = img.resize((max(w, round(img.width * s)), max(h, round(img.height * s))), Image.LANCZOS)
    x0 = round((im.width - w) * focus_x)
    y0 = round((im.height - h) * focus_y)
    return im.crop((x0, y0, x0 + w, y0 + h))


# ------------------------------------------------------------------ 글자
FONT_CANDIDATES = [
    "C:/Windows/Fonts/malgunbd.ttf", "C:/Windows/Fonts/malgun.ttf",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc", "/Library/Fonts/AppleGothic.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
]


@lru_cache(maxsize=4)
def font_bytes(path):
    for c in ([path] if path else FONT_CANDIDATES):
        if c and Path(c).exists():
            return Path(c).read_bytes()
    sys.exit("한글 글꼴을 못 찾았습니다. --font 로 글꼴 파일(.ttf · .otf) 경로를 주세요.")


@lru_cache(maxsize=32)
def font(path, size):
    return ImageFont.truetype(io.BytesIO(font_bytes(path)), int(size))


def wrap(title, f, max_w):
    if "|" in title or "\n" in title:
        return [s.strip() for s in re.split(r"[|\n]", title) if s.strip()]
    words, lines, cur = title.split(), [], ""
    for w in words:
        cand = (cur + " " + w).strip()
        if f.getlength(cand) <= max_w or not cur:
            cur = cand
        else:
            lines.append(cur); cur = w
    return lines + ([cur] if cur else [])


def luminance(rgb):
    a = np.asarray(rgb, np.float64) / 255
    a = np.where(a <= 0.03928, a / 12.92, ((a + 0.055) / 1.055) ** 2.4)
    return 0.2126 * a[..., 0] + 0.7152 * a[..., 1] + 0.0722 * a[..., 2]


def contrast(l1, l2):
    hi, lo = max(l1, l2), min(l1, l2)
    return (hi + 0.05) / (lo + 0.05)


def layout(canvas, title, a, k=1.0, box_w=None):
    """제목 줄과 위치. 크기는 --size(표지 1080 폭 기준 px) × k, 폭을 넘으면 줄인다."""
    W, H = canvas.size
    size = a.size * k
    max_w = (box_w or W) - 2 * a.margin * k
    while True:
        f = font(a.font, size)
        lines = wrap(title, f, max_w)
        widest = max(f.getlength(s) for s in lines)
        if widest <= max_w or size <= 24:
            break
        size *= 0.94
    asc, desc = f.getmetrics()
    lh = (asc + desc) * a.line_gap
    total = lh * len(lines)
    y = a.y * H - total / 2
    boxes = []
    for i, s in enumerate(lines):
        w = f.getlength(s)
        x = (W - w) / 2 if a.align == "center" else a.margin * k
        boxes.append((s, x, y + i * lh, w, asc + desc))
    return f, size, boxes


def draw_title(canvas, f, boxes, a, k=1.0, text=True):
    W, H = canvas.size
    col = ImageColor.getrgb(a.color)
    stroke = ImageColor.getrgb(a.stroke) if a.stroke != "none" else None
    sw = int(round(a.stroke_width * k)) if stroke else 0
    base = canvas.convert("RGBA")
    if a.shade > 0:                                       # 글자 뒤 어둡게(위아래로 번지는 띠)
        y0 = min(b[2] for b in boxes) - 40 * k
        y1 = max(b[2] + b[4] for b in boxes) + 40 * k
        mask = Image.new("L", (W, H), 0)
        ImageDraw.Draw(mask).rectangle([0, y0, W, y1], fill=int(255 * a.shade))
        mask = mask.filter(ImageFilter.GaussianBlur(60 * k))
        base = Image.composite(Image.new("RGBA", (W, H), (0, 0, 0, 255)), base, mask)
    if not text:                                          # 대비를 잴 바탕(어둡게 한 것까지)만
        return base.convert("RGB")
    lay = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    if a.shadow:
        sh = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sd = ImageDraw.Draw(sh)
        for s, x, y, w, h in boxes:
            sd.text((x + 6 * k, y + 8 * k), s, font=f, fill=(0, 0, 0, 160), stroke_width=sw, stroke_fill=(0, 0, 0, 160))
        lay = Image.alpha_composite(lay, sh.filter(ImageFilter.GaussianBlur(8 * k)))
        d = ImageDraw.Draw(lay)
    for s, x, y, w, h in boxes:
        d.text((x, y), s, font=f, fill=col, stroke_width=sw, stroke_fill=stroke)
    return Image.alpha_composite(base, lay).convert("RGB")


def measure(plain, f, size, boxes, a, label, platform=None):
    """잰 값: 글자 높이 비율 · 글자 뒤 바탕과의 대비 · 가림 영역 · 그리드에서 잘림."""
    W, H = plain.size
    arr = np.asarray(plain)
    col_l = float(luminance(ImageColor.getrgb(a.color)))
    worst, rows = 99.0, []
    for s, x, y, w, h in boxes:
        x0, y0, x1, y1 = [int(round(v)) for v in (max(0, x), max(0, y), min(W, x + w), min(H, y + h))]
        bg = luminance(arr[y0:y1, x0:x1].reshape(-1, 3)) if x1 > x0 and y1 > y0 else np.array([0.0])
        # 바탕에서 글자색과 가장 가까운 쪽 10% 를 기준으로(가장 안 읽히는 곳)
        near = np.percentile(bg, 90) if col_l > 0.5 else np.percentile(bg, 10)
        c = contrast(col_l, float(near))
        worst = min(worst, c)
        rows.append({"line": s, "box": [round(x), round(y), round(w), round(h)], "contrast_worst": round(c, 2)})
    text_h = f.getbbox("가")[3] - f.getbbox("가")[1]
    res = {"what": label, "size": [W, H], "font_px": round(size), "glyph_h_px": int(text_h),
           "glyph_h_ratio": round(text_h / H, 3), "lines": rows, "contrast_worst": round(worst, 2), "warnings": []}
    if W < H and text_h / H < MIN_TEXT_H:
        res["warnings"].append(f"글자 높이가 표지 높이의 {text_h / H * 100:.1f}% — 작은 격자 칸에서 안 읽힐 수 있다(출발점 {MIN_TEXT_H * 100:.1f}% 이상)")
    if W > H and text_h / H < 0.09:
        res["warnings"].append(f"썸네일 글자 높이가 {text_h / H * 100:.1f}% — 작은 화면 목록에서 안 읽힐 수 있다(출발점 9% 이상)")
    if a.stroke != "none" and a.stroke_width > 0:
        res["contrast_text_vs_stroke"] = round(contrast(col_l, float(luminance(ImageColor.getrgb(a.stroke)))), 2)
    if worst < MIN_CONTRAST:
        if res.get("contrast_text_vs_stroke", 0) >= 4.5:
            res["warnings"].append(f"글자와 바탕 대비가 {worst:.1f}:1 인 곳이 있다 — 테두리(대비 {res['contrast_text_vs_stroke']}:1)가 받치고 있지만, "
                                   "점검 그림을 작게 줄여 보고 읽히는지 확인하자")
        else:
            res["warnings"].append(f"글자와 바탕 대비가 {worst:.1f}:1 인 곳이 있다(출발점 {MIN_CONTRAST}:1). --shade 0.5 · --stroke 로 받치거나 장면 · 위치를 바꾸자")
    if SZ and W < H:
        hit = sorted({z for s, x, y, w, h in boxes for z in SZ.hits((x, y, w, h), W, H, platform or "common")})
        res["safezone_hits"] = hit
        if hit:
            res["warnings"].append("가림 영역에 걸림: " + ", ".join(hit))
    if a.grid and W < H:
        gw, gh = (float(v) for v in a.grid.split(":"))
        cw, ch = W, W * gh / gw
        gy0 = (H - ch) / 2
        out = [s for s, x, y, w, h in boxes if y < gy0 or y + h > gy0 + ch]
        res["grid_crop"] = {"ratio": a.grid, "box": [0, round(gy0), round(cw), round(ch)], "lines_cut": out}
        if out:
            res["warnings"].append(f"프로필 격자({a.grid})로 가운데만 보이면 잘리는 줄: {', '.join(out)}")
    if W > H:   # 가로 썸네일: 오른쪽 아래 재생 시간 표시 자리(대략값)
        tx0, ty0 = W * 0.82, H * 0.84
        if any(x + w > tx0 and y + h > ty0 for s, x, y, w, h in boxes):
            res["warnings"].append("오른쪽 아래(재생 시간 표시가 덮는 자리, 대략값)에 글자가 걸림")
    return res


def check_image(img, boxes, res, platform):
    im = SZ.overlay(img, platform or "common") if (SZ and img.width < img.height) else img.copy()
    d = ImageDraw.Draw(im)
    for s, x, y, w, h in boxes:
        d.rectangle([x, y, x + w, y + h], outline=(40, 230, 90), width=4)
    g = res.get("grid_crop")
    if g:
        x, y, w, h = g["box"]
        d.rectangle([x + 2, y, x + w - 3, y + h], outline=(255, 210, 0), width=5)
    if img.width > img.height:
        d.rectangle([img.width * 0.82, img.height * 0.84, img.width - 2, img.height - 2], outline=(255, 40, 40), width=4)
    return im


# ------------------------------------------------------------------ 명령
def cmd_pick(a):
    dur = duration(a.src)
    times = [dur * (i + 0.5) / a.count for i in range(a.count)] if not a.times else a.times
    tiles = []
    for t in times:
        im = grab(a.src, t)
        im.thumbnail((360, 640))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 96, 22], fill=(0, 0, 0)); d.text((6, 5), f"{t:6.2f}s", fill=(255, 255, 255))
        tiles.append(im)
    tw, th = max(t.width for t in tiles), max(t.height for t in tiles)
    cols = min(4, len(tiles)); rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (tw + 8) + 8, rows * (th + 8) + 8), (24, 24, 24))
    for i, t in enumerate(tiles):
        sheet.paste(t, (8 + (i % cols) * (tw + 8), 8 + (i // cols) * (th + 8)))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(a.out, quality=90)
    print(f"후보 {len(tiles)}장 → {a.out}  — 표정 · 동작이 분명하고, 제목 넣을 빈 자리가 있는 장면을 고르세요.")


def cmd_make(a):
    frame = grab(a.src, a.time)
    report = {"source": Path(a.src).name, "time": a.time, "title": a.title, "outputs": []}
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    jobs = [("표지", out, (1080, 1920), a.focus_x, a.focus_y, 1.0)]
    if a.thumb:
        jobs.append(("썸네일", Path(a.thumb), (1280, 720), a.focus_x, a.thumb_focus_y, a.thumb_scale))
    for label, path, (w, h), fx, fy, k in jobs:
        plain = fill(frame, w, h, fx, fy)
        f, size, boxes = layout(plain, a.title, a, k)
        img = draw_title(plain, f, boxes, a, k)
        res = measure(draw_title(plain, f, boxes, a, k, text=False), f, size, boxes, a, label, a.platform)
        img.save(path)
        chk = check_image(img, boxes, res, a.platform)
        chk_path = path.with_name(path.stem + "_check.png")
        chk.save(chk_path)
        res.update({"file": path.name, "check_file": chk_path.name})
        report["outputs"].append(res)
        print(f"{label} {w}x{h} → {path}")
        print(f"  글자 {res['font_px']}px(글자 높이 {res['glyph_h_ratio'] * 100:.1f}%) · 가장 낮은 대비 {res['contrast_worst']}:1"
              + (f" · 가림 영역 {', '.join(res.get('safezone_hits', [])) or '안 걸림'}" if SZ and w < h else ""))
        for wmsg in res["warnings"]:
            print("  ⚠", wmsg)
        print(f"  점검 그림: {chk_path}  (빨강 = 가림 영역, 초록 = 글자 상자, 노랑 = 격자에서 보이는 칸)")
    if not SZ:
        print("· 가림 영역 값(skills/_shared/safezones.json)을 못 찾아 가림 영역은 재지 않았다.")
    path_json = out.with_suffix(".json")
    path_json.write_text(json.dumps(report, ensure_ascii=False, indent=1), encoding="utf-8")
    print("잰 값:", path_json)


def main():
    ap = argparse.ArgumentParser(description="표지 · 썸네일")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("pick"); p.add_argument("src"); p.add_argument("--count", type=int, default=8)
    p.add_argument("--times", type=float, nargs="*"); p.add_argument("--out", default="cover_candidates.jpg")
    p = sub.add_parser("make"); p.add_argument("src"); p.add_argument("--time", type=float, default=0.0)
    p.add_argument("--title", required=True, help="제목. «|» 로 줄을 나눈다")
    p.add_argument("--out", default="cover.png"); p.add_argument("--thumb", help="가로 썸네일(1280x720) 파일")
    p.add_argument("--font"); p.add_argument("--size", type=float, default=140, help="글자 크기(표지 1080 폭 기준 px)")
    p.add_argument("--y", type=float, default=0.32, help="제목 가운데 높이(0=위, 1=아래)")
    p.add_argument("--align", choices=["center", "left"], default="center"); p.add_argument("--margin", type=float, default=90)
    p.add_argument("--line-gap", type=float, default=1.08)
    p.add_argument("--color", default="#FFFFFF"); p.add_argument("--stroke", default="#000000", help="테두리 색. none = 없음")
    p.add_argument("--stroke-width", type=float, default=10); p.add_argument("--shadow", action="store_true")
    p.add_argument("--shade", type=float, default=0.0, help="글자 뒤를 어둡게(0~1)")
    p.add_argument("--focus-x", type=float, default=0.5, help="자를 때 남길 가로 자리(0=왼쪽, 1=오른쪽)")
    p.add_argument("--focus-y", type=float, default=0.5); p.add_argument("--thumb-focus-y", type=float, default=0.4)
    p.add_argument("--thumb-scale", type=float, default=0.9, help="썸네일 글자 크기 배율(표지 대비)")
    p.add_argument("--platform", default="common", help="가림 영역 값: common · youtube · reels · tiktok")
    p.add_argument("--grid", default="3:4", help="프로필 격자에서 보이는 비율(가운데). 빈칸이면 안 잼. [확인 필요: 플랫폼별]")
    a = ap.parse_args()
    if a.cmd == "make" and a.grid == "":
        a.grid = None
    {"pick": cmd_pick, "make": cmd_make}[a.cmd](a)


if __name__ == "__main__":
    main()
