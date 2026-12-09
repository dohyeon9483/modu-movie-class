"""배경음악을 코드로 만든다 — 받은 음원 없이, 저작권 걱정 없이. 장면 길이에 박자를 맞춘다.

    python music_synth.py --bpm 80 --bars 12 --out assets/bed.wav
    python music_synth.py --bpm 80 --bars 12 --plan "1:intro,2-6:build,7-8:drop,9:break,10-12:outro" --out assets/bed.m4a
    python music_synth.py --bpm 120 --bars 8 --major --key C --out assets/bright.wav

생각하는 법
- 장면 길이가 일정하면 **장면 하나 = 한 마디**가 되게 BPM 을 고른다. 3초 장면이면 80BPM(한 박 0.75초 × 4박 = 3초).
  BPM = 240 / 장면 초. 실행하면 박 · 마디 시각표를 출력하니, 화면의 큰 동작은 그 시각에 '도착'하게 맞춘다.
- 처음부터 끝까지 같은 패턴을 깔지 않는다. 구간(plan)마다 쌓기 · 터뜨리기 · 비우기를 둔다.
    intro  가벼운 음형 + 약한 킥            build  마디마다 악기가 하나씩 늘어난다
    drop   가장 꽉 찬 구간                   break  박자를 걷고 낮은 화음과 느린 음만(내용이 '멈춤'일 때)
    outro  화음이 풀리며 끝 음이 남는다(마지막 마디 끝에서 페이드)
- 음색: 마림바 같은 짧은 음 · 베이스 · 킥 · 하이햇 · 박수 · 깔리는 화음 · 울림. 전부 사인파와 잡음으로 합성.

출력: wav(48kHz 스테레오) 또는 확장자가 .m4a/.mp3 면 ffmpeg 로 변환. 크기는 대략 −22 LUFS — 말 있는 영상에 깔 때는
shorts.py 의 music(lufs −32) 나 ffmpeg loudnorm 으로 더 낮춘다. 크기 확인은 _shared/loudcheck.py.
"""
import argparse
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from scipy.signal import butter, fftconvolve, sosfilt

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
SR = 48000
NOTE = {"C": 0, "C#": 1, "Db": 1, "D": 2, "D#": 3, "Eb": 3, "E": 4, "F": 5, "F#": 6, "Gb": 6, "G": 7, "G#": 8, "Ab": 8, "A": 9, "A#": 10, "Bb": 10, "B": 11}


def parse_plan(plan, bars):
    """'1:intro,2-6:build' → 마디(0부터)마다 (구간 이름, 구간 안 순번, 구간 길이)."""
    out = [None] * bars
    if not plan:   # 기본: 앞 1마디 intro, 중간 쌓기, 끝에서 둘째 마디 drop, 마지막 outro
        plan = f"1:intro,2-{max(2, bars - 3)}:build,{max(3, bars - 2)}-{max(3, bars - 1)}:drop,{bars}:outro" if bars >= 5 else f"1-{bars}:build"
    for part in plan.split(","):
        rng, name = part.split(":")
        a, b = (rng.split("-") + [rng])[:2]
        a, b = int(a) - 1, int(b) - 1
        for i in range(a, min(b, bars - 1) + 1):
            out[i] = (name.strip(), i - a, b - a + 1)
    return [o or ("build", 0, 1) for o in out]


def make(bpm, bars, plan, key="D", major=False, seed=3):
    BEAT = 60 / bpm; BAR = BEAT * 4; dur = BAR * bars
    n = int(SR * (dur + 1.5)); dry = np.zeros(n); wet = np.zeros(n); g = np.random.default_rng(seed)
    hz = lambda m: 440 * 2 ** ((m - 69) / 12)
    hp = lambda x, f: sosfilt(butter(2, f, "highpass", fs=SR, output="sos"), x)
    lpf = lambda x, f: sosfilt(butter(2, f, "lowpass", fs=SR, output="sos"), x)

    def add(buf, t, y):
        i = int(t * SR)
        if 0 <= i < n:
            m = min(len(y), n - i); buf[i:i + m] += y[:m]

    def pluck(t, m, v=1, d=.5):                          # 마림바 같은 짧은 음
        x = np.arange(int(SR * d)) / SR; f = hz(m)
        y = (np.sin(2 * np.pi * f * x) * np.exp(-x * 9) + .35 * np.sin(4 * np.pi * f * x) * np.exp(-x * 16)
             + .12 * np.sin(8 * np.pi * f * x) * np.exp(-x * 30)) * np.minimum(1, x / .003) * .16 * v
        add(dry, t, y); add(wet, t, y * .6)

    def bass(t, m, v=1, d=.5):
        x = np.arange(int(SR * d)) / SR; f = hz(m)
        add(dry, t, (np.sin(2 * np.pi * f * x) + .4 * np.sin(4 * np.pi * f * x) + .15 * np.sin(6 * np.pi * f * x))
            * np.minimum(1, x / .006) * np.exp(-x * 5) * np.minimum(1, (d - x) / .03) * .3 * v)

    def kick(t, v=1):
        x = np.arange(int(SR * .32)) / SR; fr = 46 + 90 * np.exp(-x * 30)
        add(dry, t, np.sin(2 * np.pi * np.cumsum(fr) / SR) * np.exp(-x * 11) * .55 * v)

    def hat(t, v=1, d=.04):
        x = np.arange(int(SR * d)) / SR; add(dry, t, hp(g.standard_normal(len(x)), 7000) * np.exp(-x * (3 / d)) * .05 * v)

    def snap(t, v=1):                                    # 2 · 4박의 가벼운 박수
        x = np.arange(int(SR * .14)) / SR
        y = sosfilt(butter(2, [1200, 3200], "bandpass", fs=SR, output="sos"), g.standard_normal(len(x))) * np.exp(-x * 26) * .22 * v
        add(dry, t, y); add(wet, t, y * .5)

    def pad(t, ms, d, v=1, a=.6, r=.8):                  # 길게 깔리는 화음
        x = np.arange(int(SR * d)) / SR; y = np.zeros(len(x))
        for m in ms:
            for det in (-.06, .06):
                f = hz(m + det); y += np.sin(2 * np.pi * f * x) + .3 * np.sin(4 * np.pi * f * x) + .12 * np.sin(6 * np.pi * f * x)
        y *= np.minimum(1, x / a) * np.minimum(1, np.maximum(0, d - x) / r) * .022 * v
        add(dry, t, y * .6); add(wet, t, y)

    # 화음 진행: 단조 i–VI–III–VII (예: Dm–B♭–F–C), 장조 I–V–vi–IV (예: C–G–Am–F)
    k = NOTE[key] + 60
    if major:
        CH = [[k, k + 4, k + 7], [k + 7 - 12, k + 11 - 12, k + 14 - 12], [k + 9 - 12, k, k + 4], [k + 5 - 12, k + 9 - 12, k]]
        ROOT_ = [k - 24, k - 17, k - 15, k - 19]
    else:
        CH = [[k, k + 3, k + 7], [k - 4, k, k + 3], [k - 2, k + 3, k + 7], [k - 2, k + 2, k + 5]]
        ROOT_ = [k - 24, k - 28, k - 21, k - 26]
    PAT = [0, 1, 2, 1, 0, 2, 1, 2]

    def ost(b, v=1, hi=False, upto=8):                   # 8분음표 반복 음형
        ch = CH[b % 4]
        for j in range(upto):
            t = b * BAR + j * BEAT / 2; pluck(t, ch[PAT[j]] + 12, v * (1 if j % 2 == 0 else .7))
            if hi and j % 2 == 0:
                pluck(t, ch[PAT[(j + 3) % 8]] + 24, v * .45, .35)

    sections = parse_plan(plan, bars)
    for b, (name, idx, length) in enumerate(sections):
        t0 = b * BAR; ch = CH[b % 4]; rt = ROOT_[b % 4]
        if name == "intro":
            ost(b, .85, upto=8); bass(t0, rt, .8); bass(t0 + 2 * BEAT, rt, .8, .4)
            for q in (0, 2):
                kick(t0 + q * BEAT, .6)
        elif name == "build":
            lvl = min(4, idx * 4 // max(1, length - 1)) if length > 1 else 2
            ost(b, .9 + .05 * lvl, hi=lvl >= 3)
            for q in range(4):
                tq = t0 + q * BEAT
                if q % 2 == 0 or lvl >= 2:
                    bass(tq, rt + (12 if (q == 3 and lvl >= 2) else 0), 1, .5)
                if lvl >= 1 and q % 2 == 0:
                    kick(tq, .8)
                if lvl >= 2 and q % 2 == 1:
                    snap(tq, .7)
                if lvl >= 1:
                    hat(tq + BEAT / 2, .9)
                if lvl >= 2:
                    hat(tq + BEAT / 4, .5); hat(tq + BEAT * 3 / 4, .5)
            if lvl >= 4:
                pad(t0, [c - 12 for c in ch] + [ch[0]], BAR + .2, 1, .5, .4)
        elif name == "drop":
            ost(b, 1.05, hi=True); pad(t0, [c - 12 for c in ch] + ch, BAR + .2, 1.2, .4, .4)
            for q in range(4):
                tq = t0 + q * BEAT; kick(tq, .85); bass(tq, rt, 1, .34); bass(tq + BEAT / 2, rt + 12, .7, .3)
                if q % 2:
                    snap(tq, .9)
                for h in range(4):
                    hat(tq + h * BEAT / 4, .9 if h == 2 else .5)
        elif name == "break":
            kick(t0, 1.0); pad(t0, [rt + 12, rt + 19, rt + 24, ch[1] - 12], BAR + .3, 1.4, .3, .5); bass(t0, rt, 1.1, BAR * .45)
            for j, m in enumerate(sorted(ch, reverse=True) + [ch[0] - 12]):
                pluck(t0 + j * BEAT, m + 12, .85, .9)
        elif name == "outro":
            last = idx == length - 1
            pad(t0, [c - 12 for c in ch] + ch + [ch[0] + 12], BAR + (1.2 if last else .3), 1.5, .5, 1.2 if last else .5)
            for j in range(4):
                pluck(t0 + j * BEAT / 2 + (BEAT * 2 if j >= 2 else 0), ch[j % 3] + 12 + (12 if j == 3 else 0), .8, .8)
            bass(t0, rt, .9, BAR * .8)
            if not last:
                kick(t0, .6)
    # 울림
    ir = g.standard_normal(int(SR * 1.8)) * np.exp(-np.arange(int(SR * 1.8)) / SR * 4.2); ir = lpf(ir, 5000)
    rev = fftconvolve(wet, ir)[:n]; rev *= .5 * np.abs(wet).max() / (np.abs(rev).max() + 1e-9)
    y = dry + rev * .55
    tt = np.arange(n) / SR
    y *= np.clip((dur + 1.0 - tt) / 1.0, 0, 1)                      # 끝 1초 페이드
    y = y[:int(SR * (dur + .8))]
    y *= .075 / (np.sqrt((y ** 2).mean()) + 1e-9)                   # 대략 −22 LUFS
    y = np.clip(y, -.98, .98)
    return np.stack([y, y], 1), BEAT, BAR, sections


def main():
    ap = argparse.ArgumentParser(description="배경음악 합성")
    ap.add_argument("--bpm", type=float, default=80)
    ap.add_argument("--bars", type=int, default=12, help="마디 수(길이 = 마디 × 4박)")
    ap.add_argument("--plan", default="", help='구간 계획 "1:intro,2-6:build,7-8:drop,9:break,10-12:outro"')
    ap.add_argument("--key", default="D", help="으뜸음 (C D E F G A B, # · b 가능)")
    ap.add_argument("--major", action="store_true", help="장조(밝게). 기본은 단조")
    ap.add_argument("--seed", type=int, default=3)
    ap.add_argument("--out", default="out/bed.wav")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    y, BEAT, BAR, sec = make(a.bpm, a.bars, a.plan, a.key, a.major, a.seed)
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    wav = out if out.suffix.lower() == ".wav" else out.with_suffix(".tmp.wav")
    with wave.open(str(wav), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((y * 32767).astype("<i2").tobytes())
    if wav != out:
        import ff
        subprocess.run([ff.ffmpeg(), "-v", "error", "-y", "-i", str(wav), "-b:a", "192k", str(out)], check=True); wav.unlink()
    print(f"{out}  ·  {a.bpm:g}BPM · 한 박 {BEAT:.3f}초 · 한 마디 {BAR:.3f}초 · {a.bars}마디 = {BAR * a.bars:.2f}초")
    print("마디 시작 시각(큰 동작이 '도착'할 자리):")
    for b, (name, idx, length) in enumerate(sec):
        print(f"  {b + 1:2d}마디 {b * BAR:6.2f}s  {name}")


if __name__ == "__main__":
    main()
