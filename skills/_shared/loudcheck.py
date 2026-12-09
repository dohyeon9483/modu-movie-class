"""소리 수치 점검 — 귀로 듣기 전에 숫자로 먼저 본다.

    python loudcheck.py exports/쇼츠.mp4                    # 전체 크기 · 최고점 · 잘림 · 초별 크기
    python loudcheck.py exports/쇼츠.mp4 --target -14       # 목표(쇼츠·릴스 −14 LUFS 안팎)와 비교
    python loudcheck.py 전.mp4 후.mp4                        # 두 파일 비교(효과음 섞기 전후 차이 등)
    python loudcheck.py exports/쇼츠.mp4 --beats 0.75       # 박 격자(0.75초)마다 크기 — 큰 소리가 박 위에 있는지

이 파일은 공용 도구다 — sound-kit(소리 점검) · qa-gate(내보내기 전 점검)가 같이 쓴다.

보는 것
- 통합 크기(LUFS): 쇼츠·릴스는 −14 안팎, 강의·롱폼은 −16 안팎이 흔한 기준. ±1 안이면 괜찮다.
- 최고점(True Peak, dBTP): −1 보다 크면 플랫폼에서 찌그러질 수 있다.
- 잘린 샘플: 0 이어야 한다(|값| ≥ 0.999).
- 초별 크기(dB): 갑자기 튀는 초(효과음이 너무 큼), 너무 조용한 초(말이 묻힘)를 찾는다.
- 효과음 섞기 전후 통합 크기 차이가 0.1 LUFS 를 넘으면 효과음이 크다는 신호.
"""
import argparse
import json
import re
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


sys.path.insert(0, str(Path(__file__).resolve().parent))
import ff  # noqa: E402

SR = 48000


def loudnorm_stats(path):
    r = subprocess.run([ff.ffmpeg(), "-hide_banner", "-nostats", "-i", str(path), "-vn",
                        "-af", "loudnorm=I=-16:TP=-1.5:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"\{[^{}]*input_i[^{}]*\}", r.stderr, re.S)
    if not m:
        raise RuntimeError(f"소리를 재지 못했습니다(소리 트랙이 없나요?): {path}\n" + r.stderr[-400:])
    d = json.loads(m.group(0))
    return {"lufs": float(d["input_i"]), "tp": float(d["input_tp"]), "lra": float(d["input_lra"])}


def samples(path):
    raw = subprocess.run([ff.ffmpeg(), "-v", "error", "-i", str(path), "-vn", "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2)


def blocks_db(y, step):
    n = int(SR * step)
    out = []
    for i in range(0, len(y), n):
        b = y[i:i + n]
        rms = np.sqrt((b.astype(np.float64) ** 2).mean()) if len(b) else 0
        out.append(20 * np.log10(rms + 1e-9))
    return out


def report(path, target=None, step=1.0):
    st = loudnorm_stats(path); y = samples(path)
    clip = int((np.abs(y) >= .999).sum()); dur = len(y) / SR
    sec = blocks_db(y, step)
    print(f"\n■ {path}  ({dur:.1f}초)")
    line = f"  통합 크기 {st['lufs']:.1f} LUFS · 최고점 {st['tp']:.1f} dBTP · 크기 폭(LRA) {st['lra']:.1f} · 잘린 샘플 {clip}"
    print(line)
    warn = []
    if target is not None and abs(st["lufs"] - target) > 1:
        warn.append(f"목표 {target} LUFS 와 {st['lufs'] - target:+.1f} 차이 — sound-kit 의 loudnorm.py 로 맞추세요")
    if st["tp"] > -1:
        warn.append("최고점이 −1 dBTP 보다 큼 — 찌그러질 수 있음")
    if clip:
        warn.append(f"잘린 샘플 {clip}개 — 소리를 줄이세요")
    med = float(np.median([v for v in sec if v > -80] or [-80]))
    jumps = [(i * step, v) for i, v in enumerate(sec) if v > med + 9]
    quiet = [(i * step, v) for i, v in enumerate(sec) if -80 < v < med - 18]
    if jumps:
        warn.append("갑자기 큰 구간: " + ", ".join(f"{t:.2f}s({v:.0f}dB)" for t, v in jumps[:8]))
    if quiet:
        warn.append("유난히 조용한 구간: " + ", ".join(f"{t:.2f}s({v:.0f}dB)" for t, v in quiet[:8]))
    label = "초별" if step == 1.0 else f"{step:g}초마다"
    print(f"  {label} dB: " + " ".join(f"{v:.0f}" for v in sec))
    for w in warn:
        print("  ⚠ " + w)
    if not warn:
        print("  ✓ 눈에 띄는 문제 없음 (그래도 귀로 한 번 들어 보세요)")
    return dict(st, clip=clip, dur=dur, warn=warn)


def main():
    ap = argparse.ArgumentParser(description="소리 수치 점검")
    ap.add_argument("files", nargs="+")
    ap.add_argument("--target", type=float, help="목표 LUFS (쇼츠 −14, 롱폼 −16)")
    ap.add_argument("--beats", type=float, help="이 간격(초)으로 크기를 잰다 — 박 길이를 넣으면 박마다")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    res = [report(f, a.target, a.beats or 1.0) for f in a.files]
    if len(res) == 2:
        d = res[1]["lufs"] - res[0]["lufs"]
        print(f"\n두 파일 통합 크기 차이: {d:+.2f} LUFS" + ("  ⚠ 0.1 넘음 — 효과음·음악이 큰 편" if abs(d) > .1 else "  ✓ 0.1 안"))


if __name__ == "__main__":
    main()
