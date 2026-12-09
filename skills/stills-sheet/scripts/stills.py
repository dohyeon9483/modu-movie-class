"""정지컷 시트 — HTML 시안(render(t))이나 mp4 의 여러 시각을 한 장에 모아, 렌더 전에 겹침 · 잘림 · 빈칸 · 글꼴 깨짐을 눈으로 본다.

    python stills.py projects/p/index.html                         # 0.5초마다(DURATION 까지)
    python stills.py projects/p/index.html 1.2 3.5 7               # 원하는 시각만(크게 보려면 --tw 540)
    python stills.py projects/p/index.html --every 0.3 --from 6 --to 9   # 한 구간을 촘촘히(전환 · 효과 등장)
    python stills.py exports/p.mp4 --every 2                       # 영상도 된다
    python stills.py exports/p.mp4 --scenes                        # 화면이 크게 바뀔 때마다 한 장(컷마다)
    python stills.py exports/p.mp4 --cuts projects/p/edl.json      # talk-cut 이 남긴 이음매마다 한 장(앞 · 뒤)
    python stills.py exports/p.mp4 --times projects/p/captions.json   # 자막이 바뀌는 순간마다(captions 의 표)
    python stills.py projects/p/index.html --guide                 # 쇼츠 · 릴스 가림 영역을 반투명 빨강으로 겹쳐서
    python stills.py projects/p/index.html --guide reels           # 플랫폼별 값(_shared/safezones.json)

결과: 기본은 그 파일 폴더의 sheets/<이름>_<날짜_시각>.png (덮어쓰지 않는다). raw/ 안의 원본이면 지금 폴더의 sheets/.
칸마다 왼쪽 위에 시각, --times 로 표를 주면 그 줄의 글(자막 · 이유)도 짧게 적는다.

HTML 장면의 약속: window.render(t) 순수 함수 · window.READY · window.DURATION (html-render 와 같다).
"""
import argparse
import io
import json
import subprocess
import sys
import time
from pathlib import Path

# 윈도 콘솔(cp949)에서 -h · 한글 출력이 깨지지 않게
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass



def _shared():
    """skills/_shared(공용 코드) 폴더 찾기 — 이 스킬 폴더와 같은 skills 폴더 안에 있어야 한다."""
    for p in Path(__file__).resolve().parents:
        if (p / "_shared" / "ff.py").exists():
            return p / "_shared"
    try:
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit("skills/_shared 폴더(공용 코드)를 찾지 못했습니다 — 이 스킬 폴더 옆(같은 skills 폴더 안)에 _shared 가 있어야 합니다.")


SHARED = _shared()
sys.path.insert(0, str(SHARED))
import ff  # noqa: E402
import safezones  # noqa: E402

VIDEO_EXT = {".mp4", ".mov", ".m4v", ".webm", ".mkv", ".avi", ".ogv"}
FONTS = ["C:/Windows/Fonts/malgunbd.ttf", "C:/Windows/Fonts/malgun.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc",
         "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc"]


def font(size):
    from PIL import ImageFont
    for f in FONTS:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    return ImageFont.load_default()


def load_times(path):
    """시각 목록 파일 → [(초, 글)]. 받는 것: [1.2, 3.4] · {"times": [...]} · captions.json({"captions": [{s, text}]})
    · 받아쓰기 · 컷 목록처럼 [{s|start, ...}] 인 표."""
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    if isinstance(d, dict):
        d = d.get("times") or d.get("captions") or d.get("rows") or d.get("cuts") or d.get("segments") or []
    out = []
    for x in d:
        if isinstance(x, (int, float)):
            out.append((float(x), ""))
        elif isinstance(x, dict):
            t = x.get("s", x.get("start", x.get("t", x.get("t0"))))
            if t is not None:
                out.append((float(t) + .05, str(x.get("text") or x.get("reason") or x.get("label") or "")[:18]))
    return out


def cut_times(edl_path, pad=.25):
    """talk-cut 의 edl.json → 이음매마다 앞(−pad) · 뒤(+pad) 두 장. 이음매에서 말 · 화면이 튀는지 본다."""
    d = json.loads(Path(edl_path).read_text(encoding="utf-8"))
    out, t = [], 0.0
    pieces = d["keep"]
    for i, (a, b) in enumerate(pieces):
        if i:
            out += [(max(0, t - pad), f"이음매{i} 앞"), (t + pad, f"이음매{i} 뒤")]
        t += b - a
    return out


def grab_video(video, times, width):
    from PIL import Image
    ims = []
    for t in times:
        png = subprocess.run([ff.ffmpeg(), "-nostdin", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                              "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
        if not png:
            print(f"  {t:.2f}초: 프레임을 못 뽑음(영상 끝보다 뒤?)")
            continue
        ims.append((t, Image.open(io.BytesIO(png)).convert("RGB")))
    return ims


def grab_html(page, times_fn, size, query, root, gpu=False):
    from PIL import Image
    from playwright.sync_api import sync_playwright
    from shoot import draw, open_page, serve
    W, H = map(int, size.lower().split("x"))
    srv, url = serve(page, root)
    ims = []
    try:
        with sync_playwright() as p:
            b, pg, logs = open_page(p, url, W, H, gpu, query)
            dur = pg.evaluate("() => window.DURATION || 0")
            for t, lab in times_fn(dur):
                draw(pg, t)
                ims.append((t, Image.open(io.BytesIO(pg.screenshot(clip={"x": 0, "y": 0, "width": W, "height": H}))).convert("RGB"), lab))
            b.close()
        for l in logs:
            print("화면 오류:", l)
    finally:
        srv.shutdown()
    return ims


def main():
    ap = argparse.ArgumentParser(description="정지컷 시트(HTML · 영상)")
    ap.add_argument("src", help="HTML 장면 또는 영상 파일")
    ap.add_argument("times", nargs="*", type=float, help="찍을 시각(초)")
    ap.add_argument("--every", type=float, help="간격(초). 시각을 안 주면 0.5")
    ap.add_argument("--from", dest="t_from", type=float, default=0.0)
    ap.add_argument("--to", dest="t_to", type=float)
    ap.add_argument("--scenes", action="store_true", help="(영상) 화면이 크게 바뀌는 시점마다 한 장")
    ap.add_argument("--cuts", help="(영상) talk-cut 의 edl.json — 이음매마다 앞뒤 두 장")
    ap.add_argument("--times", dest="times_file", help="시각 목록 json(captions.json · [초, …] 등)")
    ap.add_argument("--guide", nargs="?", const="common", help="가림 영역을 겹쳐 그림(common · youtube · reels · tiktok)")
    ap.add_argument("--cols", type=int, help="한 줄에 몇 칸(기본: 세로 6 · 가로 4)")
    ap.add_argument("--tw", type=int, help="칸 하나의 폭 px(기본: 세로 270 · 가로 480)")
    ap.add_argument("--size", default="1080x1920", help="(HTML) 화면 크기")
    ap.add_argument("--query", default="", help="(HTML) 주소 뒤에 붙일 값")
    ap.add_argument("--root", help="(HTML) 로컬 주소로 띄울 폴더")
    ap.add_argument("--gpu", action="store_true", help="(HTML) three.js 같은 3D 장면을 GPU 로 그릴 때")
    ap.add_argument("--out", help="저장할 png 파일, 또는 폴더(폴더면 안에 <이름>_<날짜_시각>.png)")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    from PIL import Image, ImageDraw
    src = Path(a.src).resolve()
    if not src.exists():
        sys.exit(f"파일이 없습니다: {src}")
    is_video = src.suffix.lower() in VIDEO_EXT

    def planned(dur):
        if a.times:
            return [(t, "") for t in a.times]
        if a.times_file:
            return load_times(a.times_file)
        if a.cuts:
            return cut_times(a.cuts)
        if a.scenes:
            from scenes import cuts
            sc = cuts(src)
            print(f"화면이 바뀐 시점 {len(sc)}곳: {sc}")
            return [(0.2, "처음")] + [(t + .2, "바뀜") for t in sc]
        step = a.every or .5
        end = a.t_to if a.t_to is not None else (dur or 5)
        n = int((end - a.t_from) / step + 1e-6) + 1
        return [(round(a.t_from + i * step, 3), "") for i in range(n) if a.t_from + i * step < end or i == 0]

    if is_video:
        dur = ff.duration(src)
        plan = [(t, lab) for t, lab in planned(dur) if t < dur - .02]
        got = grab_video(src, [t for t, _ in plan], 0)
        labs = dict(plan)
        shots = [(t, im, labs.get(t, "")) for t, im in got]
    else:
        if a.scenes or a.cuts:
            sys.exit("--scenes · --cuts 는 영상 파일에만 씁니다. HTML 은 --every · --from · --to 나 시각 목록으로.")
        shots = grab_html(src, planned, a.size, a.query, a.root, a.gpu)
    if not shots:
        sys.exit("찍은 정지컷이 없습니다 — 시각을 확인하세요.")

    W, H = shots[0][1].size
    vertical = H > W
    cols = min(a.cols or (6 if vertical else 4), len(shots))
    TW = a.tw or (270 if vertical else 480); TH = TW * H // W
    rows = (len(shots) + cols - 1) // cols
    head = 34
    sheet = Image.new("RGB", (cols * (TW + 8) + 8, rows * (TH + head + 8) + 8), (18, 18, 20))
    d = ImageDraw.Draw(sheet); f = font(18)
    for i, (t, im, lab) in enumerate(shots):
        if a.guide:
            im = safezones.overlay(im, a.guide)
        X, Y = 8 + (i % cols) * (TW + 8), 8 + (i // cols) * (TH + head + 8)
        d.text((X + 2, Y + 6), f"{t:.2f}s" + (f"  {lab}" if lab else ""), fill=(225, 225, 225), font=f)
        sheet.paste(im.resize((TW, TH), Image.LANCZOS), (X, Y + head))
    stamp = f"{src.stem}_{time.strftime('%Y%m%d_%H%M%S')}.png"
    if a.out:
        out = Path(a.out)
        if out.is_dir() or not out.suffix or a.out.endswith(("/", "\\")):
            out = out / stamp
    else:
        base = Path.cwd() if "raw" in [p.name for p in src.parents] else src.parent
        out = base / "sheets" / f"{src.stem}_{time.strftime('%Y%m%d_%H%M%S')}.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(f"정지컷 {len(shots)}장 → {out}" + (f"  (가림 영역 {a.guide} 겹침)" if a.guide else ""))
    print("시각: " + ", ".join(f"{t:.2f}" for t, _, _ in shots))


if __name__ == "__main__":
    main()
