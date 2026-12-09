"""컷 목록대로 자르기 — 먼저 시안(HTML + 이어 붙인 소리), 확정한 뒤에 mp4 한 번.

    python apply_cuts.py projects/p/cut_list.json --html                    # 시안: projects/p/index.html + preview_audio.m4a + edl.json
    python apply_cuts.py projects/p/cut_list.json --html --vertical blur    # 세로 1080x1920 시안(위아래를 흐린 같은 화면으로)
    python apply_cuts.py projects/p/cut_list.json --html --vertical crop --cx 900   # 세로로 잘라 채우기(원본 x=900 이 가운데)
    python apply_cuts.py projects/p/cut_list.json --html --proxy            # 브라우저가 못 푸는 원본(.ogv 등)이면 시안용 mp4 복사본을 같이
    python apply_cuts.py projects/p/cut_list.json --mp4 exports/p.mp4 --vertical blur   # 확정 뒤에만: 실제로 잘라 붙인 mp4
    python apply_cuts.py projects/p/cut_list.json --edl                     # 남길 조각 목록(edl.json)과 길이만

- 판단 필요 줄이 남아 있으면 멈춘다. 일부러 정하지 않고 보려면 --undecided keep(남김으로) · cut(자름으로).
- 원본은 건드리지 않는다. 시안 · 소리 · edl.json 은 cut_list.json 이 있는 폴더(프로젝트 폴더)에 생긴다.
  이미 있는 index.html 은 index_v1.html, index_v2.html … 로 이름을 바꿔 남긴다.
- 이음매마다 소리를 0.02초씩 줄였다 키워(페이드) 딸깍 소리를 막는다.
- edl.json = {"src", "keep": [[원본 시작, 원본 끝], …], "dur"} — captions(자막 시각 옮기기) · stills-sheet(이음매 정지컷) · check_cuts.py 가 읽는다.
"""
import argparse
import json
import os
import shutil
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
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(SHARED)); sys.path.insert(0, str(HERE))
import ff  # noqa: E402
import cutlist  # noqa: E402

BROWSER_OK = {".mp4", ".webm", ".m4v", ".mov"}
FADE = .02


def audio_chain(keep):
    parts = []
    for i, (a, b) in enumerate(keep):
        d = b - a
        parts.append(f"[0:a]atrim={a:.3f}:{b:.3f},asetpts=PTS-STARTPTS,afade=t=in:d={FADE},afade=t=out:st={max(0, d - FADE):.3f}:d={FADE}[a{i}]")
    return parts


def vertical_chain(inp, mode, cx, out="vout"):
    if mode == "crop":
        x = f"'min(max(0,{cx}-ih*9/32),iw-ih*9/16)'" if cx is not None else "(iw-ih*9/16)/2"
        return [f"[{inp}]crop=ih*9/16:ih:{x}:0,scale=1080:1920,setsar=1[{out}]"]
    if mode == "blur":
        return [f"[{inp}]split[vb][vf]",
                "[vb]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=20:2,eq=brightness=-0.12[bg]",
                "[vf]scale=1080:-2[fg]", f"[bg][fg]overlay=(W-w)/2:(H-h)/2,setsar=1[{out}]"]
    return [f"[{inp}]null[{out}]"]


def backup(path):
    if not path.exists():
        return None
    i = 1
    while path.with_name(f"{path.stem}_v{i}{path.suffix}").exists():
        i += 1
    dst = path.with_name(f"{path.stem}_v{i}{path.suffix}")
    path.rename(dst)
    return dst


def main():
    ap = argparse.ArgumentParser(description="컷 목록대로 자르기(시안 → 확정 뒤 mp4)")
    ap.add_argument("cut_list")
    ap.add_argument("--html", action="store_true", help="시안(index.html + 이어 붙인 소리)")
    ap.add_argument("--mp4", help="확정 뒤에만: 이 경로로 잘라 붙인 mp4")
    ap.add_argument("--edl", action="store_true", help="edl.json 과 길이만")
    ap.add_argument("--vertical", choices=["none", "crop", "blur"], default="none", help="세로 1080x1920 으로(crop: 잘라 채우기 · blur: 흐린 배경)")
    ap.add_argument("--cx", type=float, help="crop 일 때 원본에서 화면 가운데로 올 가로 좌표(px)")
    ap.add_argument("--undecided", choices=["keep", "cut"], help="판단 필요 줄을 남김/자름으로 보고 진행")
    ap.add_argument("--proxy", action="store_true", help="시안용 mp4 복사본(720p)을 프로젝트 폴더에 만든다(원본 형식을 브라우저가 못 풀 때)")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    cl = Path(a.cut_list); d = cutlist.load(cl); proj = cl.parent
    src = Path(d["src"])
    if not src.exists():
        sys.exit(f"원본이 없습니다: {src}")
    try:
        keep = cutlist.keep_ranges(d, a.undecided)
    except ValueError as e:
        sys.exit(f"멈춤: {e}\n  → python cutlist.py set {cl} <번호> 자름|남김   (또는 --undecided keep 으로 미리 보기만)")
    dur = cutlist.total(keep)
    edl = {"src": str(src.resolve()), "keep": keep, "dur": round(dur, 3), "cut_list": str(cl.resolve())}
    (proj / "edl.json").write_text(json.dumps(edl, ensure_ascii=False, indent=1), encoding="utf-8")
    lo, hi = d["range"]
    print(f"조각 {len(keep)}개 · 이음매 {max(0, len(keep) - 1)}곳 · 길이 {dur:.2f}초 (쓸 구간 {hi - lo:.1f}초에서 {hi - lo - dur:.1f}초 줄임) → {proj / 'edl.json'}")
    if not (a.html or a.mp4):
        return
    t0 = time.time()
    if a.html:
        aud = proj / "preview_audio.m4a"
        fl = ";".join(audio_chain(keep)) + ";" + "".join(f"[a{i}]" for i in range(len(keep))) + f"concat=n={len(keep)}:v=0:a=1[a]"
        subprocess.run([ff.ffmpeg(), "-v", "error", "-y", "-i", str(src), "-filter_complex", fl, "-map", "[a]",
                        "-c:a", "aac", "-b:a", "160k", str(aud)], check=True)
        play = src
        if a.proxy or src.suffix.lower() not in BROWSER_OK:
            play = proj / "source_proxy.mp4"
            if not play.exists():
                print(f"시안용 복사본을 만듭니다(원본 {src.suffix}) → {play.name}")
                subprocess.run([ff.ffmpeg(), "-v", "error", "-y", "-i", str(src), "-vf", "scale=-2:720", *ff.enc_args(),
                                "-pix_fmt", "yuv420p", "-an", "-movflags", "+faststart", str(play)], check=True)
        W, H = (1080, 1920) if a.vertical != "none" else (1920, 1080)
        tpl = (HERE.parent / "templates" / "cut_preview.html").read_text(encoding="utf-8")
        rel = Path(os.path.relpath(play.resolve(), proj.resolve())).as_posix()
        html = (tpl.replace("__SRC__", rel).replace("__EDL__", json.dumps(keep)).replace("__MODE__", a.vertical)
                .replace("__CX__", "null" if a.cx is None else str(a.cx)).replace("__W__", str(W)).replace("__H__", str(H))
                .replace("__AUDIO__", aud.name).replace("__INFO__", "none"))
        page = proj / "index.html"
        old = backup(page)
        page.write_text(html, encoding="utf-8")
        print(f"시안: {page}" + (f"  (앞 판은 {old.name} 로 남김)" if old else "") + f" · 소리 {aud.name} · {time.time() - t0:.0f}초")
        if ".." in rel.split("/"):
            print("  편집실(studio)은 작업 폴더를 통째로 띄워야 원본을 읽을 수 있습니다(raw/ 가 같은 작업 폴더 안에 있는지 확인).")
    if a.mp4:
        out = Path(a.mp4); out.parent.mkdir(parents=True, exist_ok=True)
        if out.exists():
            old = backup(out); print(f"앞 판은 {old.name} 로 남김")
        parts = [f"[0:v]trim={x:.3f}:{y:.3f},setpts=PTS-STARTPTS[v{i}]" for i, (x, y) in enumerate(keep)] + audio_chain(keep)
        cat = "".join(f"[v{i}][a{i}]" for i in range(len(keep))) + f"concat=n={len(keep)}:v=1:a=1[vc][a]"
        fl = ";".join(parts + [cat] + vertical_chain("vc", a.vertical, a.cx))
        print(f"mp4 로 자르는 중 … (인코더 {ff.encoder()})")
        subprocess.run([ff.ffmpeg(), "-v", "error", "-y", "-i", str(src), "-filter_complex", fl, "-map", "[vout]", "-map", "[a]",
                        *ff.enc_args(), "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-ar", "48000", "-ac", "2", "-movflags", "+faststart", str(out)], check=True)
        got = ff.duration(out)
        n_cut = max(0, len(keep) - 1) + (keep[0][0] > lo + .05) + (keep[-1][1] < hi - .05)
        print(f"완성: {out}  ({got:.2f}초 · 표 {dur:.2f}초 · 자른 곳 {n_cut}군데 · {time.time() - t0:.0f}초 걸림)")
        print("다음: 다시 받아써서 잘린 말 확인 → transcribe.py <mp4> --out <프로젝트>/check · check_cuts.py")


if __name__ == "__main__":
    main()
