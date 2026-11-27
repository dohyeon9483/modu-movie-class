"""가림 영역(앱 버튼 · 설명 글이 덮는 곳) — 정지컷에 겹쳐 보여 주고, 글자 상자가 걸리는지 잰다.

    from safezones import zones, overlay, hits
    zones(1080, 1920)                       # [(이름, x, y, w, h), ...]  기본값 common
    zones(1080, 1920, "reels")
    overlay(pil_image, "common")            # 반투명 빨강으로 가림 영역을 칠한 새 그림
    hits((x, y, w, h), 1080, 1920)          # 그 상자가 걸리는 가림 영역 이름 목록

    python safezones.py                     # 값 보기

값은 safezones.json 에 있다(세로 1080x1920 기준 px). 넉넉하게 잡은 대략값이라, 쓰는 날 플랫폼 공식 안내나
내 계정 미리보기로 확인하고 safezones.json 을 고쳐 쓴다. 가로 화면(폭 > 높이)에는 가림 영역을 두지 않는다.
이 파일은 공용 도구다 — captions · stills-sheet · qa-gate 가 같이 쓴다.
"""
import json
import sys
from pathlib import Path

_DATA = json.loads((Path(__file__).resolve().parent / "safezones.json").read_text(encoding="utf-8"))
PLATFORMS = [k for k in _DATA if not k.startswith("_")]


def zones(w, h, platform="common"):
    """화면 크기(w, h)에서 가림 영역 상자들. 가로 화면이면 빈 목록."""
    if w >= h:
        return []
    z = _DATA.get(platform) or _DATA["common"]
    sx, sy = w / 1080, h / 1920
    out = []
    if z.get("top"):
        out.append(("위(계정 · 검색)", 0, 0, w, round(z["top"] * sy)))
    if z.get("bottom"):
        b = round(z["bottom"] * sy)
        out.append(("아래(설명 글 · 버튼)", 0, h - b, w, b))
    r = z.get("right")
    if r and r.get("w"):
        rw = round(r["w"] * sx); y0 = round(r["y0"] * sy); y1 = round(r["y1"] * sy)
        out.append(("오른쪽(좋아요 · 댓글 버튼)", w - rw, y0, rw, y1 - y0))
    if z.get("left"):
        out.append(("왼쪽", 0, 0, round(z["left"] * sx), h))
    return out


def safe_box(w, h, platform="common"):
    """가림 영역을 피한 안쪽 사각형 (x0, y0, x1, y1) — 자막 · 제목을 둘 수 있는 곳."""
    if w >= h:
        return (0, 0, w, h)
    z = _DATA.get(platform) or _DATA["common"]
    sx, sy = w / 1080, h / 1920
    right = round((z.get("right") or {}).get("w", 0) * sx)
    return (round(z.get("left", 0) * sx), round(z.get("top", 0) * sy), w - right, h - round(z.get("bottom", 0) * sy))


def hits(box, w, h, platform="common"):
    """box = (x, y, w, h). 겹치는 가림 영역 이름 목록."""
    x, y, bw, bh = box
    out = []
    for name, zx, zy, zw, zh in zones(w, h, platform):
        if min(x + bw, zx + zw) - max(x, zx) > 1 and min(y + bh, zy + zh) - max(y, zy) > 1:
            out.append(name)
    return out


def overlay(img, platform="common", alpha=90):
    """PIL 그림 위에 가림 영역을 반투명 빨강으로 칠한 새 그림(RGB)."""
    from PIL import Image, ImageDraw
    base = img.convert("RGBA")
    lay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    d = ImageDraw.Draw(lay)
    for _, x, y, w, h in zones(base.width, base.height, platform):
        d.rectangle([x, y, x + w - 1, y + h - 1], fill=(255, 40, 40, alpha), outline=(255, 40, 40, 200), width=3)
    return Image.alpha_composite(base, lay).convert("RGB")


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    print(_DATA["_설명"], "\n")
    for p in PLATFORMS:
        print(f"[{p}] 안쪽 사각형 {safe_box(1080, 1920, p)}")
        for z in zones(1080, 1920, p):
            print("   ", z)
