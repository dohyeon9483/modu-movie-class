"""내보내기 전 점검(mp4) — 길이 · 화면 크기 · 비율 · fps · 형식 · 소리(통합 크기 · 최고점 · 잘린 표본 · 튀는 곳) · 앞뒤 검은 화면,
그리고 가림 영역을 겹친 정지컷 시트까지 한 번에. 올리기 전 마지막 확인용이다(올리는 것은 사람이 한다).

    python qa_video.py exports/p.mp4                       # 기본: 세로 쇼츠 공통 기준(60초 · 9:16 · −14 LUFS)
    python qa_video.py exports/p.mp4 --platform reels      # 플랫폼 기준(qa-gate/scripts/platforms.json — 쓰는 날 공식 도움말로 확인)
    python qa_video.py exports/p.mp4 --sheet 8             # 고르게 8장 정지컷 + 가림 영역 → <영상 이름>_qa.png
    python qa_video.py exports/p.mp4 --target -16          # 목표 통합 크기 바꾸기

결과: 화면 출력 + <영상 폴더>/<영상 이름>_qa.md. ⚠ 가 하나라도 있으면 종료 코드 1.
소리는 숫자로만 확인한다 — 마지막에는 귀로 들어 본다. 글자 겹침 · 넘침은 HTML 시안 단계에서 qa_html.py 로 먼저 잡는다.
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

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

PLAT = json.loads((Path(__file__).resolve().parent / "platforms.json").read_text(encoding="utf-8"))


def probe(path):
    import av
    with av.open(str(path)) as c:
        v = c.streams.video[0] if c.streams.video else None
        a = c.streams.audio[0] if c.streams.audio else None
        info = {"dur": float(c.duration / 1e6) if c.duration else ff.duration(path), "size": Path(path).stat().st_size}
        if v:
            info.update(w=v.codec_context.width, h=v.codec_context.height, fps=float(v.average_rate or 0), vcodec=v.codec_context.name,
                        pix=str(v.codec_context.pix_fmt))
        if a:
            ch = getattr(a.codec_context, "channels", None) or a.codec_context.layout.nb_channels
            info.update(acodec=a.codec_context.name, sr=a.codec_context.sample_rate, ch=ch)
    return info


def frame(path, t, w=None):
    vf = ["-vf", f"scale={w}:-2"] if w else []
    raw = subprocess.run([ff.ffmpeg(), "-nostdin", "-v", "error", "-ss", f"{t:.3f}", "-i", str(path), "-frames:v", "1", *vf,
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
    if not raw:
        return None
    from PIL import Image
    import io
    return Image.open(io.BytesIO(raw)).convert("RGB")


def main():
    ap = argparse.ArgumentParser(description="내보내기 전 점검(mp4)")
    ap.add_argument("video"); ap.add_argument("--platform", default="common", choices=[k for k in PLAT if not k.startswith("_")])
    ap.add_argument("--target", type=float, help="목표 통합 크기 LUFS(기본: 플랫폼 값 −14)")
    ap.add_argument("--sheet", type=int, default=0, help="고르게 N장 정지컷(+가림 영역)")
    ap.add_argument("--out", help="보고서 md 경로")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    from loudcheck import loudnorm_stats, samples, blocks_db
    v = Path(a.video)
    if not v.exists():
        sys.exit(f"파일이 없습니다: {v}")
    P = PLAT[a.platform]; target = a.target if a.target is not None else P["target_lufs"]
    info = probe(v)
    ok, warn = [], []
    add = lambda good, msg: (ok if good else warn).append(msg)
    d = info["dur"]
    add(d <= P["max_sec"], f"길이 {d:.2f}초 (기준 {P['name']} {P['max_sec']}초 안 — 대략값, 공식 도움말 확인)")
    if "w" in info:
        W, H = info["w"], info["h"]
        add(abs(W / H - 9 / 16) < .01, f"화면 {W}x{H} · 비율 {W / H:.3f} (세로 9:16 = 0.5625)")
        add(W >= P["min_w"], f"폭 {W}px (기준 {P['min_w']}px 이상, 권장 1080)")
        add(24 <= info["fps"] <= 60, f"fps {info['fps']:.2f}")
        add(info["vcodec"] in ("h264", "hevc") and "420" in info["pix"], f"영상 형식 {info['vcodec']} · {info['pix']} (h264 · yuv420p 가 가장 무난)")
        for t, lab in ((0.05, "첫 화면"), (max(0, d - .1), "마지막 화면")):
            im = frame(v, t, 320)
            if im is not None:
                m = float(np.asarray(im).mean())
                add(m > 12, f"{lab} 밝기 {m:.0f} (검은 화면이면 표지 · 첫인상이 비어 보임)")
    else:
        warn.append("영상 트랙이 없음")
    if "acodec" in info:
        st = loudnorm_stats(v); y = samples(v)
        clip = int((np.abs(y) >= .999).sum())
        sec = blocks_db(y, 1.0)
        med = float(np.median([x for x in sec if x > -80] or [-80]))
        jumps = [i for i, x in enumerate(sec) if x > med + 9]
        add(abs(st["lufs"] - target) <= 1, f"통합 크기 {st['lufs']:.1f} LUFS (목표 {target:g} ±1)")
        add(st["tp"] <= -1, f"최고점 {st['tp']:.1f} dBTP (−1 이하)")
        add(clip == 0, f"잘린 표본 {clip}개 (0 이어야)")
        add(not jumps, "갑자기 큰 초: " + (", ".join(f"{i}s" for i in jumps[:8]) if jumps else "없음"))
        add(info["acodec"] in ("aac", "mp3", "opus"), f"소리 형식 {info['acodec']} · {info['sr']}Hz · {info['ch']}채널")
    else:
        warn.append("소리 트랙이 없음 — 일부러 무음이면 괜찮지만, 플랫폼 음악을 따로 얹을 때도 확인")
    sheet_path = None
    if a.sheet and "w" in info:
        from PIL import Image, ImageDraw
        n = a.sheet; ts = [d * (i + .5) / n for i in range(n)]
        ims = [(t, frame(v, t)) for t in ts]
        ims = [(t, safezones.overlay(im, a.platform)) for t, im in ims if im is not None]
        TW = 240 if info["h"] > info["w"] else 420; TH = TW * info["h"] // info["w"]; cols = min(8, len(ims)); rows = (len(ims) + cols - 1) // cols
        sh = Image.new("RGB", (cols * (TW + 6) + 6, rows * (TH + 28) + 6), (18, 18, 20)); dr = ImageDraw.Draw(sh)
        for i, (t, im) in enumerate(ims):
            X, Y = 6 + (i % cols) * (TW + 6), 6 + (i // cols) * (TH + 28)
            dr.text((X + 2, Y + 6), f"{t:.2f}s", fill=(220, 220, 220)); sh.paste(im.resize((TW, TH)), (X, Y + 24))
        sheet_path = v.with_name(v.stem + "_qa.png"); sh.save(sheet_path)
    L = [f"# 내보내기 전 점검 — {v.name}", "", f"- 기준: {P['name']} ({a.platform}) · 파일 {info['size'] / 1e6:.1f}MB", ""]
    L += [f"- ⚠ {m}" for m in warn] + [f"- ✓ {m}" for m in ok]
    if sheet_path:
        L += ["", f"정지컷(가림 영역 겹침): {sheet_path.name} — 글자 · 얼굴이 빨간 곳에 걸리는지 눈으로 본다"]
    L += ["", "소리는 숫자로만 확인했다 — 마지막에 귀로 한 번 듣는다. 기준값은 대략값이니 올리기 전에 플랫폼 공식 도움말로 확인한다."]
    out = Path(a.out) if a.out else v.with_name(v.stem + "_qa.md")
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L)); print(f"→ {out}")
    sys.exit(1 if warn else 0)


if __name__ == "__main__":
    main()
