"""곡의 박 길이(BPM) · 첫 박 · 큰 변화(드롭) 시각을 재서 beats.json 으로 저장한다. numpy 만 쓴다.

    python beat_sync.py analyze 곡.mp3 --out beats.json            # 재기
    python beat_sync.py analyze 곡.mp3 --out beats.json --click 확인용.wav   # 곡 + 박마다 '틱' (귀로 확인)
    python beat_sync.py grid --bpm 120 --dur 15 --out beats.json   # 음악 없는 영상용 가상 박 격자
    python beat_sync.py arrive beats.json --beat 8 --move 0.4      # 8번째 박에 '도착'하려면 언제 움직이기 시작?
    python beat_sync.py selftest                                   # 코드로 만든 클릭 트랙(알려진 BPM)으로 정확도 시험

재는 방법(표준 방식)
  1. 소리를 짧은 조각(약 5ms 간격)으로 나눠 주파수별 세기를 구하고, 세기가 갑자기 커지는 정도(온셋 세기)를 낸다.
     저음(30~150Hz) · 중음(150~2000Hz) · 고음(2000Hz~) · 전체 네 대역을 따로 낸다.
  2. 온셋 세기의 자기상관(몇 초 뒤에 같은 모양이 반복되나)으로 박 길이 후보를 고른다(70~180 BPM, 배수 · 절반도 따져 봄).
  3. 후보 근처에서 박 길이를 아주 잘게 바꿔 가며 «그 간격의 격자 위에 온셋이 얼마나 모이나»(콤 필터 · 배음 4개)를 재서
     0.0001초 단위로 박 길이와 첫 박 위치(위상)를 정한다.
  4. 대역마다 따로 잰 값이 서로 맞는지 본다. 저음만 박 사이(엇박)에 몰린 곡이 있어서, 대역끼리 위상이 반 박 어긋나면 알린다.
  5. 박마다 세기를 모아 «앞 네 박보다 뒤 네 박이 확 커지는 곳»을 드롭, 확 작아지는 곳을 브레이크로 적는다(박 위로 맞춤).

한계: 빠르기가 일정한 곡(대부분의 전자 · 대중음악)을 가정한다. 사람이 연주해 빨라졌다 느려지는 곡은 'drift' 경고가 뜨고,
그때는 구간마다 따로 재야 한다. 결과는 반드시 --click 으로 들어 보고 확인한다(수치만으로 «맞다»고 단정하지 않는다).
"""
import argparse
import json
import math
import shutil
import subprocess
import sys
import tempfile
import wave
from pathlib import Path

import numpy as np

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

SR = 22050          # 분석용 표본 빈도(곡을 이 빈도로 바꿔 읽는다)
N_FFT = 1024        # 조각 하나의 길이(약 46ms)
HOP = 110           # 조각 사이 간격(약 5ms) — 첫 박 위치를 잘게 재려고 촘촘히
BANDS = {"low": (30, 150), "mid": (150, 2000), "high": (2000, 10000)}
LAG_FIX = N_FFT / SR        # 온셋 세기는 소리가 조각 창에 막 들어올 때 커진다 → 조각 길이만큼 늦춰 본다(selftest 로 맞춘 값)


# ------------------------------------------------------------------ 소리 읽기
def find_ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        return None


def load_audio(path, sr=SR):
    """아무 형식(mp3 · m4a · wav · mp4 의 소리)이나 모노 float32 로. ffmpeg 가 없으면 wav 만 읽는다."""
    path = Path(path)
    if not path.exists():
        sys.exit(f"파일이 없습니다: {path}")
    ff = find_ffmpeg()
    if ff:
        r = subprocess.run([ff, "-v", "error", "-i", str(path), "-vn", "-ac", "1", "-ar", str(sr), "-f", "f32le", "-"],
                           capture_output=True)
        if r.returncode != 0:
            sys.exit("소리를 읽지 못했습니다: " + r.stderr.decode("utf-8", "replace")[-300:])
        return np.frombuffer(r.stdout, np.float32).copy()
    if path.suffix.lower() != ".wav":
        sys.exit("ffmpeg 가 없어 wav 만 읽을 수 있습니다. ffmpeg 를 설치하거나 `pip install imageio-ffmpeg` 하세요.")
    return read_wav(path, sr)


def read_wav(path, sr):
    with wave.open(str(path), "rb") as w:
        ch, sw, fr, n = w.getnchannels(), w.getsampwidth(), w.getframerate(), w.getnframes()
        raw = w.readframes(n)
    if sw != 2:
        sys.exit("16비트 wav 만 읽을 수 있습니다(ffmpeg 를 설치하면 다 됩니다).")
    y = np.frombuffer(raw, np.int16).astype(np.float32).reshape(-1, ch).mean(1) / 32768
    if fr != sr:  # 단순 선형 보간으로 표본 빈도 맞추기
        t = np.arange(int(len(y) * sr / fr)) / sr
        y = np.interp(t, np.arange(len(y)) / fr, y).astype(np.float32)
    return y


def write_wav(path, y, sr):
    y = np.clip(y, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((y * 32767).astype(np.int16).tobytes())


# ------------------------------------------------------------------ 1) 온셋 세기
def spectrogram(y):
    n = 1 + max(0, (len(y) - N_FFT) // HOP)
    win = np.hanning(N_FFT).astype(np.float32)
    freqs = np.fft.rfftfreq(N_FFT, 1 / SR)
    out = np.empty((n, len(freqs)), np.float32)
    for a in range(0, n, 4096):                      # 메모리를 아끼려고 나눠서
        b = min(n, a + 4096)
        idx = (np.arange(a, b) * HOP)[:, None] + np.arange(N_FFT)[None, :]
        out[a:b] = np.abs(np.fft.rfft(y[idx] * win, axis=1))
    return out, freqs


def onset_envelopes(S, freqs):
    logS = np.log1p(1000 * S)
    flux = np.maximum(0, np.diff(logS, axis=0, prepend=logS[:1]))
    env, energy = {}, {}
    for name, (lo, hi) in BANDS.items():
        m = (freqs >= lo) & (freqs < hi)
        env[name] = flux[:, m].sum(1)
        energy[name] = (S[:, m] ** 2).sum(1)
    energy["full"] = (S ** 2).sum(1)
    for k, e in env.items():                         # 천천히 변하는 바닥을 빼고(0.5초 이동 평균) 0 아래는 자른다
        w = int(0.5 * SR / HOP) | 1
        base = np.convolve(e, np.ones(w) / w, mode="same")
        e = np.maximum(0, e - base)
        env[k] = e / (np.percentile(e, 99.5) + 1e-9)
    # 전체 = 세 대역을 같은 무게로 더한 것(주파수 칸 수가 많은 고음이 전체를 휘두르지 않게)
    full = env["low"] + env["mid"] + env["high"]
    env["full"] = full / (full.max() + 1e-9)
    return env, energy


# ------------------------------------------------------------------ 2) 박 길이 후보(자기상관)
def tempo_candidates(e, min_bpm, max_bpm, top=4):
    fps = SR / HOP
    n = len(e)
    f = np.fft.rfft(e - e.mean(), 2 * n)
    ac = np.fft.irfft(f * np.conj(f))[:n]
    ac /= ac[0] + 1e-9
    lags = np.arange(n)
    with np.errstate(divide="ignore"):
        bpm = 60 * fps / lags
    lo, hi = int(60 * fps / max_bpm), int(60 * fps / min_bpm) + 1
    score = np.zeros(n)
    for L in range(max(lo, 1), min(hi, n // 4)):      # 콤: 한 박 · 두 박 · 세 박 · 네 박 뒤가 함께 높은 간격
        score[L] = sum(ac[k * L] / k ** 0.5 for k in range(1, 5) if k * L < n)
    # 사람이 «박»으로 느끼는 빠르기(120 근처)에 약한 가중치 — 절반 · 두 배 혼동을 줄인다
    prior = np.exp(-0.5 * (np.log2(np.where(lags > 0, bpm, 1) / 120) / 1.0) ** 2)
    weighted = score * prior
    order = np.argsort(weighted)[::-1]
    picks = []
    for L in order:
        if weighted[L] <= 0:
            break
        if all(abs(L - p) > 2 for p in picks):
            picks.append(int(L))
        if len(picks) >= top:
            break
    return [(60 * fps / L, float(weighted[L])) for L in picks]


# ------------------------------------------------------------------ 3) 박 길이 · 위상 잘게(콤 필터)
def comb_score(e, periods, harmonics=4):
    """주어진 박 길이들 각각에 대해, 온셋이 그 격자에 얼마나 모이는지. 위상(첫 박)도 함께 돌려준다."""
    t = np.arange(len(e)) * HOP / SR + LAG_FIX * 0  # 시각 보정은 위상에서만 한다
    w = e.astype(np.float64)
    total = np.zeros(len(periods))
    z1 = np.zeros(len(periods), complex)
    for a in range(0, len(periods), 64):
        P = np.asarray(periods[a:a + 64])[:, None]
        for h in range(1, harmonics + 1):
            z = (w[None, :] * np.exp(-2j * np.pi * h * t[None, :] / P)).sum(1)
            total[a:a + 64] += np.abs(z) / h
            if h == 1:
                z1[a:a + 64] = z
    return total / (w.sum() + 1e-9), z1


def refine(e, bpm0):
    P0 = 60 / bpm0
    for span, steps in ((0.03, 241), (0.002, 201), (0.0002, 101)):
        Ps = np.linspace(P0 * (1 - span), P0 * (1 + span), steps)
        sc, z1 = comb_score(e, Ps)
        k = int(np.argmax(sc))
        if 0 < k < len(Ps) - 1:                      # 꼭짓점을 포물선으로 다듬기
            a, b, c = sc[k - 1], sc[k], sc[k + 1]
            d = 0.5 * (a - c) / (a - 2 * b + c + 1e-12)
            P0 = Ps[k] + d * (Ps[1] - Ps[0])
        else:
            P0 = Ps[k]
    sc, z1 = comb_score(e, [P0])
    phase = (-np.angle(z1[0]) / (2 * np.pi)) % 1 * P0 + LAG_FIX
    return P0, phase % P0, float(sc[0])


def phase_of(e, P):
    _, z1 = comb_score(e, [P], harmonics=1)
    return ((-np.angle(z1[0]) / (2 * np.pi)) % 1 * P + LAG_FIX) % P, float(np.abs(z1[0]) / (e.sum() + 1e-9))


def circ_diff(a, b, P):
    """위상 차이(초)를 −P/2 ~ +P/2 로."""
    return (a - b + P / 2) % P - P / 2


# ------------------------------------------------------------------ 5) 드롭 · 브레이크
def find_changes(energy, beats, P, n_frames):
    fps = SR / HOP
    half = N_FFT / 2 / SR                             # 조각의 가운데 시각으로 본다
    lo_db = 10 * np.log10(energy["low"] + 1e-12)
    full_db = 10 * np.log10(energy["full"] + 1e-12)
    per = []
    for b in beats:                                  # 박 하나 동안의 크기(dB 평균 — 북 한 번에 휘둘리지 않게)
        i0, i1 = int((b - half) * fps), int((b + P - half) * fps)
        i0, i1 = max(0, i0), min(max(i1, i0 + 1), n_frames)
        per.append([lo_db[i0:i1].mean(), full_db[i0:i1].mean()] if i1 > i0 else [-120, -120])
    db = np.array(per)
    quiet = db[:, 1].max() - 40                       # 이보다 작으면 «소리 없음»
    out = []
    W = 4
    for k in range(W, len(beats) - W):
        before, after = db[k - W:k].mean(0), db[k:k + W].mean(0)
        if before[1] < quiet:                         # 무음 뒤 시작은 드롭이 아니다
            continue
        jump = after - before                        # [저음, 전체] dB 변화
        out.append((k, float(jump[0]), float(jump[1])))
    drops, breaks = [], []
    for k, jl, jf in out:
        s = 0.6 * jl + 0.4 * jf
        if s > 6:
            drops.append((k, s, jl, jf))
        elif s < -6:
            breaks.append((k, s, jl, jf))

    def pick(lst, sign):
        lst = sorted(lst, key=lambda x: -sign * x[1])
        chosen = []
        for item in lst:
            if all(abs(item[0] - c[0]) >= 8 for c in chosen):
                chosen.append(item)
        return sorted(chosen)[:12]

    fmt = lambda lst, kind: [{"time": round(float(beats[k]), 4), "beat": int(k), "kind": kind, "strength_db": round(s, 1),
                              "low_db": round(jl, 1), "full_db": round(jf, 1)} for k, s, jl, jf in lst]
    return fmt(pick(drops, 1), "drop"), fmt(pick(breaks, -1), "break")


# ------------------------------------------------------------------ 전체
def analyze(y, min_bpm=70, max_bpm=180, beats_per_bar=4):
    dur = len(y) / SR
    if dur < 6:
        sys.exit("곡이 너무 짧습니다(6초 이상 필요).")
    S, freqs = spectrogram(y)
    env, energy = onset_envelopes(S, freqs)
    cands = tempo_candidates(env["full"], min_bpm, max_bpm)
    if not cands:
        sys.exit("박을 찾지 못했습니다(소리가 거의 없거나 박이 없는 곡).")
    # 후보마다 잘게 재 보고 콤 점수가 가장 높은 것 — 단, 절반/두 배 관계면 자기상관 순위를 존중
    refined = []
    for bpm, w in cands:
        P, ph, sc = refine(env["full"], bpm)
        refined.append({"bpm": 60 / P, "P": P, "phase": ph, "comb": sc, "ac": w})
    best = refined[0]
    P, phase = best["P"], best["phase"]

    # 4) 대역별 교차 확인
    bands = {}
    for name in ("low", "mid", "high", "full"):
        e = env[name]
        if e.sum() < 1e-6:
            bands[name] = None
            continue
        c = tempo_candidates(e, min_bpm, max_bpm, top=1)
        bp = c[0][0] if c else None
        ph, strength = phase_of(e, P)
        bands[name] = {"bpm_alone": round(bp, 2) if bp else None, "phase_at_main_bpm": round(ph, 4),
                       "phase_gap_sec": round(float(circ_diff(ph, phase, P)), 4), "lock": round(strength, 3)}
    agree = 0
    for name in ("low", "mid", "high"):
        b = bands.get(name)
        if not b or not b["bpm_alone"]:
            continue
        r = b["bpm_alone"] / best["bpm"]
        if any(abs(r - m) < 0.01 * m for m in (0.5, 1, 2, 2 / 3, 1.5)):
            agree += 1
    # 위상(첫 박 자리): 대역마다 잰 위상을 후보로 놓고, 다른 대역이 가장 많이 동의하는 후보를 고른다.
    #   북 · 박수(킥 · 스네어)는 여러 대역에 함께 나타나지만 엇박 베이스는 저음에만, 엇박 하이햇은 고음에만 나타나서
    #   대역 하나만 보면 반 박 틀리기 쉽다. 중음(스네어 · 박수)에 조금 더 무게를 준다.
    weights = {"low": 1.0, "mid": 1.3, "high": 0.8}
    live = {n: bands[n] for n in weights if bands.get(n)}

    def support(ph):
        return sum(weights[n] * b["lock"] * math.cos(2 * math.pi * circ_diff(b["phase_at_main_bpm"], ph, P) / P)
                   for n, b in live.items())

    cands_ph = [phase] + [b["phase_at_main_bpm"] for b in live.values()]
    pick = max(cands_ph, key=support)
    # 동의하는 대역들의 위상을 무게 평균(원 위에서)
    zs = sum(weights[n] * b["lock"] * np.exp(2j * np.pi * b["phase_at_main_bpm"] / P) for n, b in live.items()
             if math.cos(2 * math.pi * circ_diff(b["phase_at_main_bpm"], pick, P) / P) > 0.5)
    new_phase = float((np.angle(zs) / (2 * np.pi) * P) % P) if abs(zs) > 0 else float(pick)
    phase_note = "대역 투표(" + ", ".join(n for n, b in live.items()
                                       if math.cos(2 * math.pi * circ_diff(b["phase_at_main_bpm"], new_phase, P) / P) > 0.5) + " 대역이 동의)"
    phase = new_phase
    split = 0
    for n, b in live.items():
        b["phase_gap_sec"] = round(float(circ_diff(b["phase_at_main_bpm"], phase, P)), 4)
        if b["lock"] > 0.05 and abs(b["phase_gap_sec"]) > 0.35 * P:
            split += 1
    offbeat_bands = [n for n, b in live.items() if b["lock"] > 0.05 and abs(b["phase_gap_sec"]) > 0.35 * P]

    # 격자 · 첫 박
    beats = np.arange(phase, dur, P)
    fps = SR / HOP
    e = env["full"]
    rms = np.sqrt(energy["full"] / N_FFT)
    rms_db = 20 * np.log10(rms / (rms.max() + 1e-12) + 1e-12)
    on_vals = np.array([e[max(0, int((b - LAG_FIX) * fps) - 6):int((b - LAG_FIX) * fps) + 7].max(initial=0) for b in beats])
    off_vals = np.array([e[max(0, int((b + P / 2 - LAG_FIX) * fps) - 6):int((b + P / 2 - LAG_FIX) * fps) + 7].max(initial=0)
                         for b in beats])
    thr = 0.3 * np.median(on_vals[on_vals > 0]) if np.any(on_vals > 0) else 0
    first = None
    for b, v in zip(beats, on_vals):
        if v > thr and rms_db[min(len(rms_db) - 1, int(b * fps))] > -40:
            first = float(b)
            break
    first = first if first is not None else float(beats[0])

    # 빠르기 흔들림(drift): 곡을 4등분해 각 구간 위상이 얼마나 어긋나나(위상을 고른 대역 가운데 가장 또렷한 것으로)
    agreeing = [n for n, b in live.items() if abs(b["phase_gap_sec"]) < 0.15 * P]
    ref = max(agreeing, key=lambda n: weights[n] * live[n]["lock"]) if agreeing else "full"
    e_ref = env[ref]
    seg = len(e) // 4
    drifts = []
    for s in range(4):
        part = np.zeros_like(e)
        part[s * seg:(s + 1) * seg] = e_ref[s * seg:(s + 1) * seg]
        if part.sum() > 1e-6:
            drifts.append(float(circ_diff(phase_of(part, P)[0], phase, P / 2)))   # 반 박 뒤집힘은 흔들림으로 안 친다
    drift = max(drifts) - min(drifts) if drifts else 0.0

    # 확신도
    comb_all, _ = comb_score(e, np.linspace(P * 0.9, P * 1.1, 81))
    prominence = (best["comb"] - np.median(comb_all)) / (best["comb"] + 1e-9)
    onoff = float(np.median(on_vals) / (np.median(off_vals) + 1e-9)) if len(on_vals) else 0
    score = 0.45 * min(1, max(0, prominence) / 0.5) + 0.35 * agree / 3 + 0.2 * min(1, max(0, onoff - 1) / 2)
    if drift > 0.03:
        score *= 0.6
    if split:
        score *= 0.8                                  # 대역끼리 위상이 갈리면 확신을 낮춘다
    label = "높음" if score >= 0.7 else ("보통" if score >= 0.45 else "낮음")

    drops, breaks = find_changes(energy, beats, P, len(e))
    alts = sorted({round(float(r["bpm"]), 2) for r in refined[1:]} | {round(float(best["bpm"]) * 2, 2), round(float(best["bpm"]) / 2, 2)})
    warnings = []
    if offbeat_bands:
        warnings.append(f"{', '.join(offbeat_bands)} 대역의 온셋이 박 사이(엇박)에 몰려 있다. 그 대역만으로 재면 첫 박이 반 박 밀린다. "
                        "반 박 옮긴 후보(first_beat_alt)도 --click-alt 로 만들어 들어 보고 고르자.")
    if drift > 0.03:
        warnings.append(f"곡 앞뒤의 박 위치가 {drift * 1000:.0f}ms 어긋난다 — 빠르기가 일정하지 않을 수 있다. 구간마다 따로 재자.")
    if agree < 2:
        warnings.append("대역끼리 박 길이가 잘 맞지 않는다. --click 으로 꼭 들어 보고, 절반 · 두 배(alternatives)도 확인하자.")
    return {
        "bpm": round(60 / P, 3), "beat_sec": round(P, 5), "first_beat": round(first, 4),
        "first_beat_alt": round(first + P / 2 if first + P / 2 < dur else first - P / 2, 4),
        "grid_origin": round(float(phase), 4), "beats_per_bar": beats_per_bar,
        "beats": [round(float(b), 4) for b in beats],
        "drops": drops, "breaks": breaks,
        "confidence": {"score": round(float(score), 2), "label": label, "band_agreement": f"{agree}/3",
                       "peak_prominence": round(float(prominence), 3), "on_off_ratio": round(onoff, 2),
                       "drift_sec": round(drift, 4), "phase_from": phase_note},
        "bands": bands, "alternatives_bpm": [a for a in alts if min_bpm / 2 <= a <= max_bpm * 2],
        "duration": round(dur, 3), "warnings": warnings,
        "note": "grid_origin 은 0초 뒤 첫 격자, first_beat 는 실제 소리가 처음 박에 떨어지는 곳. 마디 첫 박(1박)은 따로 재지 않는다 — 들어 보고 정한다.",
    }


def click_track(y, beats, sr=SR, bar=4, first_index=0):
    out = y.copy() * 0.7
    n = int(0.03 * sr)
    tt = np.arange(n) / sr
    for i, b in enumerate(beats):
        f = 1760 if (i - first_index) % bar == 0 else 1320
        c = 0.5 * np.sin(2 * np.pi * f * tt) * np.exp(-tt / 0.008)
        s = int(b * sr)
        if s + n < len(out):
            out[s:s + n] += c
    return out


# ------------------------------------------------------------------ 명령들
def cmd_analyze(a):
    y = load_audio(a.audio)
    res = analyze(y, a.min_bpm, a.max_bpm, a.bar)
    res["source"] = Path(a.audio).name
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    c = res["confidence"]
    print(f"BPM {res['bpm']}  (한 박 {res['beat_sec']}초)  첫 박 {res['first_beat']}초  격자 시작 {res['grid_origin']}초")
    print(f"확신도 {c['label']}({c['score']}) · 대역 일치 {c['band_agreement']} · 앞뒤 흔들림 {c['drift_sec'] * 1000:.0f}ms")
    print("드롭:", ", ".join(f"{d['time']}초({d['beat']}박, +{d['strength_db']}dB)" for d in res["drops"]) or "없음")
    print("브레이크:", ", ".join(f"{d['time']}초({d['beat']}박)" for d in res["breaks"]) or "없음")
    print("다른 후보 BPM:", res["alternatives_bpm"])
    for w in res["warnings"]:
        print("⚠", w)
    if a.click:
        first_idx = int(round((res["first_beat"] - res["grid_origin"]) / res["beat_sec"]))
        write_wav(a.click, click_track(y, res["beats"], first_index=first_idx), SR)
        print("확인용 소리:", a.click, "— 틱이 박과 함께 들리는지 직접 들어 보세요(높은 틱 = 4박마다).")
    if a.click_alt:
        alt = [b + res["beat_sec"] / 2 for b in res["beats"]]
        write_wav(a.click_alt, click_track(y, alt), SR)
        print("반 박 옮긴 후보:", a.click_alt, "— 두 파일을 번갈아 들어 북(쿵) · 박수(짝)에 틱이 붙는 쪽을 고르세요.")
    print("저장:", out)


def cmd_grid(a):
    P = 60 / a.bpm
    beats = np.arange(a.offset, a.dur + 1e-9, P)
    res = {"bpm": a.bpm, "beat_sec": round(P, 5), "first_beat": a.offset, "grid_origin": a.offset, "beats_per_bar": a.bar,
           "beats": [round(float(b), 4) for b in beats], "drops": [], "breaks": [],
           "confidence": {"label": "가상 격자", "score": 1.0}, "duration": a.dur, "source": "virtual",
           "note": "음악이 없어도 0초부터 이 격자 위에 동작의 도착을 올린다. 나중에 곡을 붙이면 곡의 BPM 으로 다시 만든다."}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"가상 격자 {a.bpm} BPM, 한 박 {P:.4f}초, 박 {len(beats)}개, 한 마디({a.bar}박) {P * a.bar:.3f}초 → {a.out}")


def cmd_arrive(a):
    res = json.loads(Path(a.beats).read_text(encoding="utf-8"))
    P = res["beat_sec"]
    at = res["first_beat"] + a.beat * P if a.time is None else a.time
    if a.time is not None:   # 아무 시각이나 주면 가장 가까운 격자(박 · 반 박 · 반의 반 박)로
        div = P / a.div
        k = round((a.time - res["first_beat"]) / div)
        at = res["first_beat"] + k * div
        print(f"{a.time}초 → 가장 가까운 1/{a.div}박 격자 {at:.4f}초 (차이 {abs(at - a.time) * 1000:.0f}ms)")
    move = a.move if a.move else P / 2
    print(f"도착 {at:.4f}초 · 움직임 {move:.3f}초 → 시작 {at - move:.4f}초 (박 직전에 빨라지며 도착, 도착 뒤 {a.settle:.2f}초 살짝 튐)")
    if abs(move / P - round(move / P * 4) / 4) > 0.01:
        print(f"⚠ 움직임 길이 {move:.3f}초가 박({P:.4f}초)의 1/4 배수가 아니다. {round(move / P * 4) / 4 * P:.4f}초를 권한다.")


# ------------------------------------------------------------------ 자가 시험(합성 클릭 트랙)
def synth(bpm, offset, dur, sr=44100, offbeat_bass=False, drop_bar=None, intro_silence=0.0, seed=0):
    rng = np.random.default_rng(seed)
    y = np.zeros(int(dur * sr), np.float32)
    P = 60 / bpm
    n = int(0.25 * sr)
    t = np.arange(n) / sr
    kick = np.sin(2 * np.pi * (50 * t + 70 * 0.04 * (1 - np.exp(-t / 0.04)))) * np.exp(-t / 0.12)
    kick += 0.3 * rng.standard_normal(n) * np.exp(-t / 0.004)      # 북 머리의 '딱' 하는 소리(여러 대역)
    hat = rng.standard_normal(int(0.03 * sr)) * np.exp(-np.arange(int(0.03 * sr)) / sr / 0.008)
    hat = np.diff(hat, prepend=0)  # 고음 쪽으로
    snare = (rng.standard_normal(int(0.12 * sr)) * 0.6 + np.sin(2 * np.pi * 190 * np.arange(int(0.12 * sr)) / sr)) \
        * np.exp(-np.arange(int(0.12 * sr)) / sr / 0.04)
    bass = np.sin(2 * np.pi * 55 * t) * np.minimum(1, t / 0.005) * np.exp(-t / 0.18)

    def put(sig, at, g):
        s = int(at * sr)
        if 0 <= s < len(y):
            e = min(len(y), s + len(sig))
            y[s:e] += g * sig[:e - s]

    k = 0
    b = offset
    while b < dur:
        bar = k // 4
        loud = 1.0 if (drop_bar is None or bar >= drop_bar) else 0.35
        if b >= intro_silence:
            put(kick, b, 0.5 * loud)
            put(hat, b, 0.12)                        # 하이햇: 8분음표, 엇박이 더 크게(흔한 패턴)
            put(hat, b + P / 2, 0.25)
            if k % 2 == 1:
                put(snare, b, 0.35 * loud)
            if offbeat_bass:
                put(bass, b + P / 2, 0.9 * loud)     # 저음이 박 사이에 더 크게 — 저음만 보면 틀리는 곡
            if drop_bar is not None and bar >= drop_bar:
                put(bass, b, 0.6)
        k += 1
        b = offset + k * P
    y += 0.01 * rng.standard_normal(len(y)).astype(np.float32)
    return y / (np.abs(y).max() + 1e-9) * 0.8


def cmd_selftest(a):
    cases = [
        dict(name="120BPM 기본(엇박 하이햇)", bpm=120.0, offset=0.37, dur=30),
        dict(name="97.3BPM · 앞 1.2초 무음 · 9마디째 드롭", bpm=97.3, offset=0.05, dur=40, intro_silence=1.2, drop_bar=8),
        dict(name="128BPM · 저음이 엇박에 몰림", bpm=128.0, offset=0.6, dur=30, offbeat_bass=True),
        dict(name="123.7BPM · 90초(오차 누적 확인)", bpm=123.7, offset=0.21, dur=90),
        dict(name="150BPM 빠른 곡", bpm=150.0, offset=0.1, dur=30),
    ]
    tmp = Path(tempfile.mkdtemp(prefix="beat_selftest_"))
    ok_all = True
    print(f"{'경우':<34} {'정답 BPM':>9} {'잰 BPM':>9} {'한 박 오차':>10} {'첫 박 오차':>10} {'40박 뒤':>8}  확신도  드롭")
    for c in cases:
        y44 = synth(c["bpm"], c["offset"], c["dur"], offbeat_bass=c.get("offbeat_bass", False),
                    drop_bar=c.get("drop_bar"), intro_silence=c.get("intro_silence", 0.0))
        p = tmp / "case.wav"
        write_wav(p, y44, 44100)
        res = analyze(load_audio(p))
        P = 60 / c["bpm"]
        true_first = c["offset"] + math.ceil(max(0, c.get("intro_silence", 0) - c["offset"] - 1e-9) / P) * P
        octave = round(res["beat_sec"] / P)
        err_p = res["beat_sec"] - P
        err_f = res["first_beat"] - true_first
        err40 = err_p * 40
        good = abs(err_p) < 0.0005 and abs(err_f) < 0.012 and octave == 1
        drop_txt = ""
        if c.get("drop_bar") is not None:
            true_drop = c["offset"] + c["drop_bar"] * 4 * P
            near = [d for d in res["drops"] if abs(d["time"] - true_drop) < P * 1.01]
            drop_txt = f"정답 {true_drop:.2f}초 → " + (f"{near[0]['time']:.2f}초" if near else "못 찾음")
            good &= bool(near)
        ok_all &= good
        print(f"{'✅' if good else '❌'} {c['name']:<32} {c['bpm']:>9.2f} {res['bpm']:>9.3f} {err_p * 1000:>8.2f}ms "
              f"{err_f * 1000:>8.1f}ms {err40 * 1000:>6.1f}ms  {res['confidence']['label']:<4} {drop_txt}")
        for w in res["warnings"]:
            print("     ⚠", w)
    shutil.rmtree(tmp, ignore_errors=True)
    print("\n결과:", "모두 통과" if ok_all else "통과 못 한 경우가 있음 — 위 표를 보세요")
    print("기준: 한 박 오차 0.5ms 미만, 첫 박 오차 12ms 미만, 드롭은 한 박 안. 합성 곡은 실제 곡보다 쉽다 — 실제 곡은 --click 으로 들어 보고 확인.")
    return 0 if ok_all else 1


def main():
    ap = argparse.ArgumentParser(description="박 재기 · 가상 격자 · 도착 시각")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("analyze", help="곡에서 박 재기")
    p.add_argument("audio"); p.add_argument("--out", default="beats.json")
    p.add_argument("--click", help="곡 + 박마다 틱을 섞은 확인용 wav")
    p.add_argument("--click-alt", help="반 박 옮긴 후보로 만든 확인용 wav(비교용)")
    p.add_argument("--min-bpm", type=float, default=70); p.add_argument("--max-bpm", type=float, default=180)
    p.add_argument("--bar", type=int, default=4, help="한 마디 박 수(기본 4)")
    p = sub.add_parser("grid", help="음악 없는 가상 박 격자")
    p.add_argument("--bpm", type=float, required=True); p.add_argument("--dur", type=float, required=True)
    p.add_argument("--offset", type=float, default=0.0); p.add_argument("--bar", type=int, default=4)
    p.add_argument("--out", default="beats.json")
    p = sub.add_parser("arrive", help="박에 도착하려면 언제 시작?")
    p.add_argument("beats"); p.add_argument("--beat", type=int, default=0, help="몇 번째 박(첫 박 = 0)")
    p.add_argument("--time", type=float, help="이 시각을 가장 가까운 격자로 맞춤")
    p.add_argument("--div", type=int, default=2, help="--time 을 맞출 격자: 1=박, 2=반 박, 4=반의 반 박")
    p.add_argument("--move", type=float, help="움직이는 시간(초). 기본 반 박")
    p.add_argument("--settle", type=float, default=0.15)
    sub.add_parser("selftest", help="합성 클릭 트랙으로 정확도 시험")
    a = ap.parse_args()
    if a.cmd == "selftest":
        sys.exit(cmd_selftest(a))
    {"analyze": cmd_analyze, "grid": cmd_grid, "arrive": cmd_arrive}[a.cmd](a)


if __name__ == "__main__":
    main()
