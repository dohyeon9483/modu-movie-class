"""정지컷 시트 — HTML 장면을 여러 시각에서 찍어 한 장에 모은다. 렌더(mp4) 전에 겹침 · 잘림 · 빈칸 · 글꼴 깨짐을 눈으로 본다.

    python shoot.py 장면.html                              # 0.5초마다(window.DURATION 까지) 찍기
    python shoot.py 장면.html 0.3 1.2 2.5 4.0              # 원하는 시각만
    python shoot.py 장면.html --every 0.3 --from 6 --to 9  # 전환 구간을 촘촘히
    python shoot.py 장면.html --size 1920x1080 --cols 4 --out out/시트.png
    python shoot.py ../screen-effects/gallery/index.html --query "only=kw_pop" --every 0.25   # 주소 뒤에 ?only=kw_pop

이 파일은 공용 도구다 — stills-sheet(정지컷 시트) · html-render(mp4) · qa-gate(배치 점검)가 함수(serve · open_page · draw)를 불러 쓴다.
사람이 쓸 때는 stills-sheet 의 stills.py 가 더 편하다(영상도 받고, 가림 영역도 겹쳐 준다).

HTML 장면이 지켜야 할 약속(screen-effects/gallery/index.html 이 견본):
  - window.render(t)  : t 초의 화면을 그린다. 같은 t 면 언제 불러도 같은 화면(앞 프레임에 기대지 않기).
  - window.READY      : 글꼴·그림 준비가 끝나면 true (없으면 글꼴 준비만 기다린다).
  - window.DURATION   : 길이(초). 시각을 주지 않으면 이 길이까지 --every 간격으로 찍는다.

로컬 주소(127.0.0.1)로 띄워서 연다(file:// 로 열면 옆 파일을 못 읽는 경우가 있어서). 띄우는 폴더:
  - 장면이 skills 폴더 안에 있으면 skills 폴더(그래서 ../../_shared/kit/ 를 읽을 수 있다)
  - 작업 폴더(raw · projects 가 있는 폴더, 예: shorts-studio/) 안이면 그 작업 폴더(그래서 ../../raw/ · ../../assets/ 를 읽을 수 있다)
  - 그 밖이면 장면 파일이 있는 폴더. 다르게 하려면 --root 폴더
인터넷은 글꼴 CDN 에만 쓴다.
"""
import argparse
import functools
import http.server
import io
import socketserver
import sys
import threading
from pathlib import Path
from urllib.parse import quote

# 윈도 콘솔(cp949)에서 -h · 한글 출력이 깨지지 않게
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


ROOT = Path(__file__).resolve().parent.parent      # skills 폴더


class _Quiet(http.server.SimpleHTTPRequestHandler):
    """조용한 로컬 서버 + 구간 요청(Range) 처리 — 시안 속 <video> 를 아무 시각으로 감아 찍을 수 있게."""
    def log_message(self, *a):
        pass

    def send_head(self):
        rng = self.headers.get("Range")
        path = self.translate_path(self.path)
        if not rng or not rng.startswith("bytes=") or not Path(path).is_file():
            return super().send_head()
        size = Path(path).stat().st_size
        a, _, b = rng[6:].split(",")[0].strip().partition("-")
        try:
            if a:
                start, end = int(a), (int(b) if b else size - 1)
            else:
                start, end = max(0, size - int(b)), size - 1
        except ValueError:
            return super().send_head()
        end = min(end, size - 1)
        if start > end or start >= size:
            self.send_response(416)
            self.send_header("Content-Range", f"bytes */{size}")
            self.end_headers()
            return None
        f = open(path, "rb")
        f.seek(start)
        self.send_response(206)
        self.send_header("Content-Type", self.guess_type(path))
        self.send_header("Content-Range", f"bytes {start}-{end}/{size}")
        self.send_header("Content-Length", str(end - start + 1))
        self.end_headers()
        return _Slice(f, end - start + 1)

    def end_headers(self):
        self.send_header("Accept-Ranges", "bytes")
        super().end_headers()


class _Slice:
    """파일의 한 구간만 읽히게 감싼 것(copyfile 이 read 를 부른다)."""
    def __init__(self, f, n):
        self.f, self.n = f, n

    def read(self, k=-1):
        if self.n <= 0:
            return b""
        k = self.n if k is None or k < 0 else min(k, self.n)
        d = self.f.read(k)
        self.n -= len(d)
        return d

    def close(self):
        self.f.close()


def work_root(page: Path):
    """장면을 띄울 폴더 — skills 폴더 · 작업 폴더(raw/projects 가 있는 곳) · 장면 폴더 순으로."""
    page = page.resolve()
    if ROOT in page.parents:
        return ROOT
    for p in page.parents:
        if (p / "projects").is_dir() and ((p / "raw").is_dir() or (p / "assets").is_dir()):
            return p
    return page.parent


def serve(page: Path, root=None):
    page = page.resolve()
    base = Path(root).resolve() if root else work_root(page)
    if base not in page.parents:
        sys.exit(f"장면 파일이 --root 폴더 안에 있어야 합니다: {page}")
    handler = functools.partial(_Quiet, directory=str(base))
    srv = socketserver.ThreadingTCPServer(("127.0.0.1", 0), handler)
    srv.daemon_threads = True
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    rel = page.relative_to(base).as_posix()
    return srv, f"http://127.0.0.1:{srv.server_address[1]}/{quote(rel)}"


def open_page(p, url, w, h, gpu=False, query=""):
    args = ["--use-gl=angle", "--use-angle=d3d11", "--enable-gpu", "--ignore-gpu-blocklist"] if gpu else []
    b = p.chromium.launch(args=args)
    pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
    logs = []
    pg.on("console", lambda m: logs.append(m.text) if m.type == "error" else None)
    pg.on("pageerror", lambda e: logs.append(str(e)))
    pg.goto(url + (("?" + query) if query else ""), wait_until="networkidle")
    has_ready = pg.evaluate("() => 'READY' in window")
    if has_ready:
        pg.wait_for_function("window.READY === true", timeout=60000)
    pg.evaluate("() => document.fonts.ready")
    if not pg.evaluate("() => typeof window.render === 'function'"):
        b.close()
        sys.exit("이 HTML 에는 window.render(t) 가 없습니다 — 맨 위 설명의 '약속'을 확인하세요.")
    return b, pg, logs


def draw(pg, t):
    pg.evaluate("""async t => { await window.render(t);
        await Promise.all([...document.images].map(im => im.decode().catch(() => {})));
        await document.fonts.ready; }""", t)
    pg.wait_for_timeout(30)


def main():
    ap = argparse.ArgumentParser(description="정지컷 시트")
    ap.add_argument("page"); ap.add_argument("times", nargs="*", type=float)
    ap.add_argument("--size", default="1080x1920", help="화면 크기 (세로 쇼츠 1080x1920, 가로 1920x1080)")
    ap.add_argument("--every", type=float, default=.5); ap.add_argument("--from", dest="t_from", type=float, default=0)
    ap.add_argument("--to", dest="t_to", type=float)
    ap.add_argument("--cols", type=int, default=8); ap.add_argument("--tw", type=int, default=240, help="칸 하나의 폭(px)")
    ap.add_argument("--out", help="기본: out/<장면 이름>_정지컷.png")
    ap.add_argument("--query", default="", help="주소 뒤에 붙일 값 (예: only=kw_pop)")
    ap.add_argument("--gpu", action="store_true", help="three.js 같은 3D 장면을 GPU 로 그릴 때(Windows)")
    ap.add_argument("--root", help="로컬 주소로 띄울 폴더(장면이 그 밖의 파일을 ../ 로 읽을 때)")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    from PIL import Image, ImageDraw
    from playwright.sync_api import sync_playwright
    page = Path(a.page)
    if not page.exists():
        sys.exit(f"파일이 없습니다: {page}")
    W, H = map(int, a.size.lower().split("x"))
    srv, url = serve(page, a.root)
    shots = []
    with sync_playwright() as p:
        b, pg, logs = open_page(p, url, W, H, a.gpu, a.query)
        times = a.times
        if not times:
            dur = a.t_to or pg.evaluate("() => window.DURATION || 0") or 5
            n = int((dur - a.t_from) / a.every + 1e-6) + 1
            times = [round(a.t_from + i * a.every, 3) for i in range(n)]
        for t in times:
            draw(pg, t)
            shots.append((t, Image.open(io.BytesIO(pg.screenshot(clip={"x": 0, "y": 0, "width": W, "height": H})))))
        b.close()
    srv.shutdown()
    for l in logs:
        print("화면 오류:", l)
    cols = min(a.cols, len(shots)); TW = a.tw; TH = TW * H // W
    rows = (len(shots) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * (TW + 6) + 6, rows * (TH + 30) + 6), (18, 18, 20))
    d = ImageDraw.Draw(sheet)
    for i, (t, im) in enumerate(shots):
        X, Y = 6 + (i % cols) * (TW + 6), 6 + (i // cols) * (TH + 30)
        d.text((X + 2, Y + 6), f"{t:.2f}s", fill=(210, 210, 210))
        sheet.paste(im.convert("RGB").resize((TW, TH), Image.LANCZOS), (X, Y + 24))
    out = Path(a.out) if a.out else Path.cwd() / "out" / f"{page.stem}{'_' + a.query.split('=')[-1] if a.query else ''}_정지컷.png"
    out.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out)
    print(f"정지컷 {len(shots)}장 → {out}")


if __name__ == "__main__":
    main()
