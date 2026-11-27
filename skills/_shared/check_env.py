"""설치 점검 — 영상 스킬들(talk-cut · captions · screen-effects · stills-sheet · html-render · sound-kit · qa-gate)에
필요한 것이 다 있는지 한눈에.

    python check_env.py            # 설치 점검
    python check_env.py --smoke    # + 시험 재료(sample_media)를 만들고 효과 갤러리 정지컷 한 장을 실제로 찍어 본다(30초 안팎)

빠진 것이 있으면 Claude 에게 «check_env.py 결과를 보고 빠진 것을 설치해 줘»라고 하면 된다.
"""
import importlib, platform, subprocess, sys, time
from pathlib import Path

try:
    sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent          # skills/_shared
SKILLS = HERE.parent
sys.path.insert(0, str(HERE))
ok_all = True


def row(ok, name, msg=""):
    global ok_all
    ok_all &= ok
    print(f"{'✅' if ok else '❌'} {name:<22} {msg}")


print(f"OS {platform.system()} {platform.release()} · Python {sys.version.split()[0]}\n")
row(sys.version_info >= (3, 10), "Python 3.10 이상", "" if sys.version_info >= (3, 10) else "→ python.org 에서 3.11~3.12 설치")

missing = []
for mod, pkg in [("av", "av"), ("cv2", "opencv-python-headless"), ("numpy", "numpy"), ("scipy", "scipy"), ("PIL", "Pillow"),
                 ("playwright", "playwright"), ("imageio_ffmpeg", "imageio-ffmpeg")]:
    try:
        importlib.import_module(mod)
    except Exception:
        missing.append(pkg)
row(not missing, "파이썬 패키지", f"→ 빠짐: {', '.join(missing)}  (python -m pip install {' '.join(missing)})" if missing else "")

try:
    import ff
    row(True, "ffmpeg", ff.ffmpeg())
    enc = ff.encoder()
    row(True, "영상 인코더", enc + ("  (GPU 인코더 없음 — CPU 로 돌아 렌더가 조금 느립니다)" if enc == "libx264" else "  (빠름)"))
except SystemExit as e:
    row(False, "ffmpeg", str(e))

if "playwright" not in missing:
    try:
        from playwright.sync_api import sync_playwright
        with sync_playwright() as p:
            b = p.chromium.launch(); pg = b.new_page()
            pg.set_content('<link rel="stylesheet" href="https://cdn.jsdelivr.net/gh/orioncactus/pretendard/dist/web/static/pretendard.css"><p style="font-family:Pretendard">가</p>')
            pg.wait_for_load_state("networkidle")
            fonts = pg.evaluate("()=>document.fonts.load('900 40px Pretendard','가').then(f=>f.length)")
            b.close()
        row(True, "크로미움(Playwright)")
        row(fonts > 0, "글꼴 내려받기(인터넷)", "" if fonts > 0 else "→ 인터넷 연결 확인. 글꼴 CDN 에 못 붙으면 글꼴이 바뀝니다")
    except Exception as e:
        row(False, "크로미움(Playwright)", "→ python -m playwright install chromium" + f"  ({type(e).__name__})")

try:
    importlib.import_module("faster_whisper"); row(True, "받아쓰기(talk-cut)", "faster-whisper 있음")
except Exception:
    print("➖ 받아쓰기(talk-cut)      없음 — 내 영상 받아쓰기가 필요하면 python -m pip install faster-whisper")

if "--smoke" in sys.argv and ok_all:
    t = time.time()
    r1 = subprocess.run([sys.executable, str(HERE / "make_sample.py")], capture_output=True, text=True, encoding="utf-8", errors="replace")
    gallery = SKILLS / "screen-effects" / "gallery" / "index.html"
    out = Path.cwd() / "out" / "설치시험_정지컷.png"
    if gallery.exists():
        r2 = subprocess.run([sys.executable, str(HERE / "shoot.py"), str(gallery), "1.5", "4.5", "7.0", "--cols", "3", "--out", str(out)],
                            capture_output=True, text=True, encoding="utf-8", errors="replace")
        good = r1.returncode == 0 and r2.returncode == 0 and out.exists()
        err = ((r1.stderr or r2.stderr or "").strip().splitlines() or ["?"])[-1][:120]
        row(good, "시험(재료 · 정지컷)", f"{time.time() - t:.0f}초 · {out}" if good else "→ 오류: " + err)
    else:
        row(r1.returncode == 0, "시험(재료)", "screen-effects 가 없어 정지컷 시험은 건너뜀")

print("\n" + ("모두 준비됐습니다." if ok_all else "❌ 항목을 고친 뒤 다시 실행하세요."))
