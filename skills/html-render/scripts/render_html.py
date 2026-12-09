"""HTML 장면 → mp4. window.render(t) · READY · DURATION 약속을 지키는 장면을 프레임마다 찍어 붙인다.
**확정한 뒤에만** 원래 크기로 뽑는다. 확인용은 --scale 0.5 · --fps 15 · --from/--to 로 짧고 가볍게.

    python render_html.py projects/p/index.html --scale 0.5 --fps 15 --out projects/p/check.mp4   # 확인용(저화질)
    python render_html.py projects/p/index.html --from 6 --to 9 --scale 0.5                       # 고친 구간만
    python render_html.py projects/p/index.html --out exports/p.mp4                               # 확정 뒤 한 번
    python render_html.py 장면.html --size 1920x1080 --audio assets/bed.wav --out exports/장면.mp4
    python render_html.py ../screen-effects/gallery/index.html --query "only=count_up" --scale 0.5

- 소리: --audio 를 주면 그 파일을, 안 주면 장면에 window.AUDIO(장면 파일 기준 상대 경로)가 있으면 그것을 붙인다.
  영상이 소리보다 길면 소리 끝에서 조용해지고, 소리가 더 길면 영상 길이에서 자른다.
- 인코더: NVIDIA GPU 면 h264_nvenc, 맥이면 h264_videotoolbox, 없으면 CPU(libx264) — 자동으로 고른다(_shared/ff.py).
  강제로 바꾸려면 환경 변수 KIT_ENCODER=libx264.
- 장면이 다른 폴더의 파일(../../raw/ 같은)을 읽으면 --root 로 그 위 폴더를 준다(작업 폴더는 자동으로 찾는다).
- 장면 안에 <video> 가 있으면 프레임마다 영상을 그 자리로 옮기느라 느리다(크로미움 빌드에 따라 못 푸는 형식도 있다).
  말하는 영상 위에 자막 · 효과를 입히는 mp4 는 captions(burn_captions.py) · screen-effects(fx.py) · talk-cut(apply_cuts.py)
  처럼 영상 프레임을 직접 합성하는 도구가 빠르고 정확하다. 이 도구는 그래픽 장면(render(t) 로 그리는 것) 용이다.
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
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
from shoot import draw, open_page, serve  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="HTML 장면 → mp4")
    ap.add_argument("page"); ap.add_argument("--out", help="기본: 장면 폴더의 <이름>.mp4 (확인용이면 _check 가 붙음)")
    ap.add_argument("--size", default="1080x1920", help="화면 크기 (세로 1080x1920 · 가로 1920x1080)")
    ap.add_argument("--fps", type=int, default=30)
    ap.add_argument("--from", dest="t_from", type=float, default=0.0, help="이 초부터(고친 구간만 뽑을 때)")
    ap.add_argument("--to", dest="t_to", type=float, help="이 초까지. 없으면 window.DURATION")
    ap.add_argument("--dur", type=float, help="길이(초). 장면에 DURATION 이 없을 때")
    ap.add_argument("--audio", help="붙일 소리 파일(wav · m4a · mp3)")
    ap.add_argument("--no-audio", action="store_true", help="window.AUDIO 가 있어도 소리를 붙이지 않는다")
    ap.add_argument("--scale", type=float, default=1.0, help="0.5 면 절반 크기(확인용)")
    ap.add_argument("--query", default="", help="주소 뒤에 붙일 값(예: only=count_up)")
    ap.add_argument("--root", help="로컬 주소로 띄울 폴더")
    ap.add_argument("--gpu", action="store_true", help="three.js 같은 3D 장면을 GPU 로 그릴 때(Windows)")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    from playwright.sync_api import sync_playwright
    page = Path(a.page).resolve()
    if not page.exists():
        sys.exit(f"파일이 없습니다: {page}")
    W, H = map(int, a.size.lower().split("x"))
    check = a.scale != 1 or a.fps < 30 or a.t_from > 0 or a.t_to is not None
    out = Path(a.out) if a.out else page.with_name(page.stem + ("_check" if check else "") + ".mp4")
    out.parent.mkdir(parents=True, exist_ok=True)
    srv, url = serve(page, a.root)
    tmp = Path(tempfile.mkdtemp(prefix="render_html_"))
    t_start = time.time()
    try:
        with sync_playwright() as p:
            b, pg, logs = open_page(p, url, W, H, a.gpu, a.query)
            dur = a.dur or pg.evaluate("() => window.DURATION || 0")
            if not dur:
                sys.exit("길이를 모릅니다 — 장면에 window.DURATION 을 두거나 --dur 를 주세요.")
            t1 = min(a.t_to, dur) if a.t_to is not None else dur
            span = t1 - a.t_from
            if span <= 0:
                sys.exit(f"--from {a.t_from} 이 길이 {dur:.2f}초보다 뒤입니다.")
            audio = None
            if a.audio:
                audio = Path(a.audio)
            elif not a.no_audio:
                rel = pg.evaluate("() => window.AUDIO || ''")
                if rel:
                    audio = (page.parent / rel).resolve()
                    print(f"소리: 장면의 window.AUDIO → {audio}")
            if audio is not None and not audio.exists():
                sys.exit(f"소리 파일이 없습니다: {audio}")
            n = max(1, round(span * a.fps))
            print(f"{page.name}: {a.t_from:.2f}~{t1:.2f}초 · {n}프레임 · {a.fps}fps · 크기 ×{a.scale:g} · 인코더 {ff.encoder()}")
            for i in range(n):
                draw(pg, a.t_from + i / a.fps)
                pg.screenshot(path=str(tmp / f"{i:05d}.png"), clip={"x": 0, "y": 0, "width": W, "height": H})
                if i % (a.fps * 2) == 0:
                    el = time.time() - t_start
                    print(f"  {a.t_from + i / a.fps:5.1f}/{t1:.1f}초  ({el:.0f}s 경과)", flush=True)
            b.close()
        for l in logs:
            print("화면 오류:", l)
        cmd = [ff.ffmpeg(), "-y", "-v", "error", "-framerate", str(a.fps), "-i", str(tmp / "%05d.png")]
        if audio:
            cmd += ["-ss", f"{a.t_from:.3f}", "-i", str(audio), "-map", "0:v", "-map", "1:a",
                    "-af", f"apad,atrim=0:{span:.3f}", "-c:a", "aac", "-b:a", "192k"]
        vf = [f"scale={int(W * a.scale) // 2 * 2}:{int(H * a.scale) // 2 * 2}"] if a.scale != 1 else []
        cmd += (["-vf", ",".join(vf)] if vf else []) + [*ff.enc_args(), "-pix_fmt", "yuv420p", "-t", f"{span:.3f}",
                                                       "-movflags", "+faststart", str(out)]
        subprocess.run(cmd, check=True)
    finally:
        srv.shutdown(); shutil.rmtree(tmp, ignore_errors=True)
    print(f"완성: {out}  ({span:.2f}초 · {n}프레임 · 인코더 {ff.encoder()} · {time.time() - t_start:.0f}s"
          + (" · 확인용" if check else "") + (" · 소리 있음" if audio else " · 소리 없음") + ")")


if __name__ == "__main__":
    main()
