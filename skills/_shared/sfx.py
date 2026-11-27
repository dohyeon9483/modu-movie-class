"""효과음 사전 — 효과 종류마다 어울리는 소리를 코드로 직접 합성한다(외부 음원 파일 없음 → 저작권 걱정 없음).

    python sfx.py --list                 # 소리 목록(이름 · 길이)
    python sfx.py --export out/sfx       # 전부 wav 로 내보내기(들어 보기용)
    python sfx.py --play check           # 하나만 wav 로 만들어 out/sfx_check.wav (지금 폴더 기준)

이 파일은 공용 도구다 — sound-kit 이 주인이고, captions(shorts.py) · screen-effects(fx.py)가 불러 쓴다.

    from sfx import sound, for_effect, mix, SR
    y = sound("check")                  # 스테레오 float32 배열 (SR=48000)
    y = sound("cell", i=4)              # 매개변수가 있는 소리
    name, off, gain = for_effect("zoom")  # 효과 종류 → (소리, 시각 보정초, 크기)

두 묶음
- **미니멀 32개**(기본): 짧은 사인 음, 작은 틱, 음 두세 개. 말을 가리지 않는다. 네모·체크·확대·자막 같은 화면 효과용.
- **큰 소리 6개**: pop · ppyong(뿅) · ttaeng(땡) · dudung(두둥) · ding · whoosh(슉). 쇼츠의 반전 · 전환에만, 낮춰서.

쓰는 기준
- 크기: `DEFAULT_VOL`(.22) 이하로 말소리 위에 섞는다. 효과음 때문에 영상 전체 음량이 0.1 LUFS 넘게 바뀌면 너무 큰 것이다
  (섞기 전후를 loudcheck.py 로 잰다).
- 같은 효과에는 같은 소리, 다른 효과에는 다른 소리. 같은 소리를 줄줄이 반복하지 않는다.
- 받은 효과음 파일로 바꾸고 싶으면: 작업 폴더의 assets/sfx_pack/<팩 이름>/<소리 이름>.wav (48kHz 스테레오 16bit) 를 두고
  환경 변수 SFX_PACK=<팩 이름>. 같은 이름의 파일이 있으면 그것을, 없으면 합성 소리를 쓴다. 다른 곳이면 SFX_PACK_DIR=<폴더>.
  받은 파일은 사용 조건을 확인하고 assets/출처.md 에 적는다. 팩 파일은 저장소에 넣지 않는다.
"""
import sys
from functools import lru_cache
from pathlib import Path
import numpy as np

SR = 48000
DEFAULT_VOL = .22      # 기본 크기. 사전 소리를 이 크기로 말소리 위에 섞는다. 더 줄일 수는 있어도 키우지 않는다
_rng = np.random.default_rng(11)


# ---------------------------------------------------------------- 재료
def _t(d):
    return np.arange(int(SR * d)) / SR


def _env(n, a=.002, k=40.0):
    t = np.arange(n) / SR
    return np.minimum(1, t / a) * np.exp(-t * k)


def _tone(f, d, k=40.0, wave="sine", a=.002):
    t = _t(d); ph = 2 * np.pi * f * t
    y = {"sine": np.sin(ph), "tri": 2 / np.pi * np.arcsin(np.sin(ph)), "soft_sq": np.tanh(2.5 * np.sin(ph))}[wave]
    return y * _env(len(t), a, k)


def _glide(f0, f1, d, k=6.0, a=.004):
    t = _t(d); f = f0 * (f1 / f0) ** (t / d)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.minimum(1, t / a) * np.exp(-t * k) * np.minimum(1, (d - t) / .02)


def _seq(parts):
    """[(신호, 뒤 쉼초)] 이어 붙이기."""
    return np.concatenate([np.concatenate([y, np.zeros(int(SR * g))]) for y, g in parts])


def _noise_swipe(d, f0, f1, q=.08, shape=1.4):
    n = int(SR * d); x = _rng.standard_normal(n); f = f0 * (f1 / f0) ** (np.arange(n) / n)
    lo = bp = 0.0; y = np.zeros(n)
    for i in range(n):  # 상태 변수 대역 통과(중심 주파수가 움직인다)
        F = 2 * np.sin(np.pi * min(f[i], SR / 6) / SR); hi = x[i] - lo - q * 2 * bp
        bp += F * hi; lo += F * bp; y[i] = bp
    y /= np.abs(y).max() + 1e-9
    return y * np.sin(np.pi * np.arange(n) / n) ** shape


def _verb(y, dur=.6, decay=7.0, wet=.2):
    ir = _rng.standard_normal(int(SR * dur)) * np.exp(-_t(dur) * decay); ir /= np.abs(ir).sum() / 6
    w = np.convolve(y, ir)[:len(y) + len(ir)]
    return np.pad(y, (0, len(w) - len(y))) * (1 - wet) + w * wet



def _norm(y, peak):
    return y / (np.abs(y).max() + 1e-9) * peak



# ---------------------------------------------------------------- 소리 사전
def _make(name, **kw):
    # 디지털 미니멀 (기본 결)
    if name == "tick":       return _norm(_tone(1760, .04, 60), .40)                       # 작은 강조: 네모·칩·항목
    if name == "tick_lo":    return _norm(_tone(1175, .05, 50), .38)                       # 같은 자리의 두 번째 강조
    if name == "click":      return _norm(_tone(2600, .012, 200) + _rng.standard_normal(int(SR * .012)) * _env(int(SR * .012), .0005, 400) * .3, .35)
    if name == "key":
        n = int(SR * .016); tn = _tone(3200, .01, 300)
        return _norm(_rng.standard_normal(n) * _env(n, .0005, 260) * .6 + np.pad(tn, (0, n - len(tn))) * .4, .28)
    if name == "type":       # 타이핑: n 글자(기본 10)를 dur 동안
        n, d = kw.get("n", 10), kw.get("dur", 1.0); k = _make("key"); y = np.zeros(int(SR * (d + .05)))
        for j in range(n):
            i = int(SR * d * j / n + _rng.uniform(-.015, .015) * SR); i = max(0, i); y[i:i + len(k)] += k[:len(y) - i] * _rng.uniform(.7, 1)
        return y
    if name == "sweep":      return _norm(_seq([(_tone(880, .06, 60), .03), (_tone(1320, .06, 60), 0)]), .45)   # 등장(테두리가 돌며 줄어듦)
    if name == "sweep_down": return _norm(_seq([(_tone(1320, .06, 60), .03), (_tone(880, .06, 60), 0)]), .40)   # 퇴장·되돌아감
    if name == "rise":       return _norm(_glide(600, 1800, kw.get("dur", .35), 3), .30)   # 확대 들어감·막대가 자람(dur=자라는 시간)
    if name == "fall":       return _norm(_glide(1400, 700, kw.get("dur", .3), 4), .28)    # 확대 풀림
    if name == "shift":      return _norm(_glide(500, 900, .25, 6) * .7 + _noise_swipe(.25, 800, 3000, .12) * .3, .30)  # 판이 옆으로 밀림(좌측 전체자막)
    if name == "check":      return _norm(_seq([(_tone(1320, .05, 70), .02), (_tone(1760, .07, 50), 0)]), .40)          # 체크·단계 완료
    if name == "step":       return _norm(_tone(1046, .06, 45), .36)                       # 따라하기 단계 넘어감
    if name == "done":       return _norm(_verb(_seq([(_tone(f, .12, 30), .02) for f in (1046, 1318, 1568)] + [(np.zeros(int(SR * .3)), 0)]), .6, 7, .2), .45)  # 끝·완료
    if name == "correct":    return _norm(_verb(_seq([(_tone(f, .10, 28), .015) for f in (1318, 1568, 2093)] + [(np.zeros(int(SR * .3)), 0)]), .7, 6, .25), .45)
    if name == "wrong":      return _norm(_seq([(_tone(660, .09, 25, "tri"), .03), (_tone(494, .14, 18, "tri"), 0)]), .36)
    if name == "question":   return _norm(_seq([(_tone(1318, .07, 40), .05), (_tone(1760, .09, 30), 0)]), .38)        # 확인 문제 등장
    if name == "timer":      return _norm(_tone(2093, .02, 120), .22)                      # 생각할 시간 초침(1초마다)
    if name == "count":      # 숫자 카운터: dur 동안 빨라지며 올라가는 틱
        d = kw.get("dur", .9); n = kw.get("n", 14); y = np.zeros(int(SR * (d + .1)))
        for j in range(n):
            p = (j / (n - 1)) ** .7; i = int(SR * d * p); tk = _tone(900 * 2 ** (p * 1.2), .025, 90) * .7
            y[i:i + len(tk)] += tk[:len(y) - i]
        return _norm(y, .30)
    if name == "lock":       return _norm(_tone(2093, .09, 30) + _tone(1046, .09, 30) * .6, .40)  # 숫자·정답이 멈춰 잠김
    if name == "cell":       # 칸 하나 채움 — i 번째 칸일수록 음이 올라간다(게이지·진도)
        i = kw.get("i", 0); return _norm(_tone(880 * 2 ** (i * 2 / 12), .05, 55), .34)
    if name == "card":       return _norm(_seq([(_tone(660, .03, 70), .0), (_tone(1320, .025, 90), 0)]), .34)        # 참고 카드·정의 카드
    if name == "tag":        return _norm(_seq([(_tone(1046, .05, 60), .02), (_tone(1568, .06, 50), 0)]), .36)       # 이름표
    if name == "underline":  return _norm(_noise_swipe(kw.get("dur", .18), 1500, 4500, .1), .20)  # 펜 긋기(밑줄)
    if name == "circle":     return _norm(_noise_swipe(kw.get("dur", .3), 1200, 3800, .1, 1.0), .20)
    if name == "highlight":  return _norm(_noise_swipe(kw.get("dur", .25), 700, 2200, .14), .20)   # 형광펜
    if name == "dim":        return _norm(_tone(220, .45, 6) * np.minimum(1, _t(.45) / .08), .22)  # 스포트라이트·주변 어둡게
    if name == "warn":       return _norm(_seq([(_tone(740, .07, 30, "soft_sq"), .05), (_tone(740, .07, 30, "soft_sq"), 0)]), .30)  # 주의·바뀔 수 있음
    # 큰 자리도 미니멀 결로 (빌린 소리 대신)
    if name == "accent":     return _norm(_seq([(_tone(2093, .05, 45), .025), (_tone(2637, .09, 28), 0)]), .40)   # 이 차시 가장 중요한 한 문장
    if name == "swipe":      return _norm(_glide(1800, 700, .14, 8) * .8 + _seq([(np.zeros(int(SR * .1)), 0), (_tone(1046, .04, 60) * .5, 0)])[:int(SR * .14)], .32)  # 장면 전환
    if name == "chapter":    return _norm(_seq([(_tone(523, .07, 30), .03), (_tone(784, .07, 30), .03), (_tone(1046, .16, 14), 0)]), .45)  # 간지: 낮은 데서 세 음
    if name == "open":       return _norm(_seq([(_tone(f, .06, 50), .02) for f in (784, 1046, 1318, 1568)] + [(np.zeros(int(SR * .2)), 0)]), .40)  # 오프닝 타이틀
    if name == "close":      return _norm(_seq([(_tone(f, .07, 40), .025) for f in (1568, 1318, 1046)] + [(_tone(784, .25, 9), 0)]), .40)  # 아웃트로
    # 큰 소리 (쇼츠의 반전·전환용 — 꼭 필요할 때만, 낮춰서)
    if name == "pop":
        t = _t(.1); f = 1200 * (260 / 1200) ** (t / .1)
        return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 45) * .8
    if name == "ppyong":
        t = _t(.24); f = 480 * (1800 / 480) ** (t / .24)
        return np.tanh(3 * np.sin(2 * np.pi * np.cumsum(f) / SR)) * np.sin(np.pi * t / .24) ** .7 * .38
    if name == "ttaeng":
        t = _t(.5); y = (np.sign(np.sin(2 * np.pi * 180 * t)) + np.sign(np.sin(2 * np.pi * 191 * t))) * .5
        return y * np.minimum(1, t / .005) * (1 - t / .5) * .22
    if name == "dudung":
        y = np.zeros(int(SR * .9))
        for st in (0, .3):
            t = _t(.55); f = 110 * (45 / 110) ** (t / .45)
            hit = np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-t * 6.5) * .95
            i = int(st * SR); n = min(len(hit), len(y) - i); y[i:i + n] += hit[:n]
        return y
    if name == "ding":
        t = _t(1.3)
        return sum(a * np.sin(2 * np.pi * 1568 * m * t) for m, a in ((1, 1), (2.76, .4), (5.4, .18))) * np.exp(-t * 4.5) * .32
    raise KeyError(f"모르는 소리: {name}")


SOUNDS = ["tick", "tick_lo", "click", "key", "type", "sweep", "sweep_down", "rise", "fall", "shift", "check", "step", "done", "correct",
          "wrong", "question", "timer", "count", "lock", "cell", "card", "tag", "underline", "circle", "highlight", "dim", "warn",
          "accent", "swipe", "chapter", "open", "close"]
LOUD = ["pop", "ppyong", "ttaeng", "dudung", "ding", "whoosh"]   # 큰 소리 6개

# 효과 종류 → (소리, 시각 보정초, 크기). 보정이 음수면 효과보다 먼저 시작(차오르는 소리)
EFFECT_SFX = {
    # 화면 위 강조 (screen-effects fx.py spec 의 type)
    "zoom": ("rise", 0.0, .8), "zoom_out": ("fall", 0.0, .7), "box": ("tick", 0.0, 1), "underline": ("underline", 0.0, 1),
    "circle": ("circle", 0.0, 1), "check": ("check", 0.0, 1), "spotlight": ("dim", 0.0, 1), "caption": ("tick_lo", 0.0, .9),
    "highlight": ("highlight", 0.0, 1), "ref": ("card", 0.0, 1), "def": ("card", 0.0, 1), "click": ("click", 0.0, 1),
    "shortcut": ("key", 0.0, 1), "steps": ("step", 0.0, 1), "steps_done": ("check", 0.0, 1), "lower3": ("tag", 0.0, 1), "nametag": ("tag", 0.0, 1),
    # 판·장면
    "divider": ("chapter", 0.0, 1), "keypanel": ("shift", 0.0, 1), "keypanel_back": ("sweep_down", 0.0, .8), "key_sentence": ("accent", 0.15, .9),
    "goals_item": ("tick", 0.0, 1), "summary_card": ("tick", 0.0, 1), "summary_end": ("done", 0.0, .9),
    "opening": ("open", 0.0, 1), "outro": ("close", 0.0, 1), "whip": ("swipe", -0.05, 1), "header_chip": ("sweep", 0.0, .8),
    # 숫자·그래프
    "count": ("count", 0.0, 1), "count_end": ("lock", 0.0, 1), "odometer": ("count", 0.0, 1), "chart_bar": ("rise", 0.0, .7),
    "chart_pie": ("rise", 0.0, .6), "gauge_cell": ("cell", 0.0, 1), "chart_label": ("tick", 0.0, .8),
    # 확인 문제
    "quiz": ("question", 0.0, 1), "quiz_timer": ("timer", 0.0, 1), "quiz_correct": ("correct", 0.0, 1), "quiz_wrong": ("wrong", 0.0, 1),
    # 글자
    "typing": ("type", 0.0, 1), "keyword": ("type", 0.0, 1), "warn": ("warn", 0.0, 1),
    # screen-effects fx.py 의 효과 이름(spot·hl·kinetic·recap·hand·map·hdr)도 같은 소리로
    "spot": ("dim", 0.0, 1), "hl": ("highlight", 0.0, 1), "kinetic": ("accent", 0.15, .9), "recap": ("done", 0.0, .9),
    "hand": ("underline", 0.0, .8), "map": ("chapter", 0.0, .8), "hdr": ("sweep", 0.0, .8), "board": ("shift", 0.0, 1),
}


@lru_cache(maxsize=None)
def _cached(name, kw):
    return _make(name, **dict(kw)).astype(np.float32)


def whoosh(dur=.6, seed=7):
    """'슉' — 잡음에 차단 주파수가 250Hz→4kHz→250Hz 로 움직이는 저역 통과 필터 + 산 모양 볼륨. 왼→오로 지나간다."""
    rng = np.random.default_rng(seed)
    n = int(SR * dur); x = np.linspace(0, 1, n)
    noise = rng.standard_normal(n)
    fc = 250 + 3800 * np.sin(np.pi * np.clip(x / .9, 0, 1)) ** 2
    alpha = 1 - np.exp(-2 * np.pi * fc / SR)
    y = np.empty(n); acc = 0.0
    for i in range(n):
        acc += alpha[i] * (noise[i] - acc); y[i] = acc
    env = np.sin(np.pi * np.clip(x, 0, 1)) ** 2 * (1 - .3 * x)
    y = y * env; y = y / (np.abs(y).max() + 1e-9) * .5
    return np.stack([y * (1 - .35 * x), y * (.65 + .35 * x)], 1).astype(np.float32)


_WHOOSH = None


def synth(name, **kw):
    """합성 소리만(팩을 보지 않음) → 스테레오 float32 (n, 2)."""
    global _WHOOSH
    if name == "whoosh":
        if _WHOOSH is None:
            _WHOOSH = whoosh()
        return _WHOOSH
    y = _cached(name, tuple(sorted(kw.items())))
    return np.stack([y, y], 1)


# 효과음 팩 — 같은 이름의 wav 가 팩에 있으면 그것을, 없으면 합성 소리를 쓴다.
# 기본값 = 팩 없음(합성만). 켜기: 환경 변수 SFX_PACK=<팩 이름> 또는 use_pack("<팩 이름>").
# use_pack(None) 은 기본값으로 되돌린다.
import os  # noqa: E402
PACK_DIR = Path(os.environ.get("SFX_PACK_DIR") or (Path.cwd() / "assets" / "sfx_pack"))
DEFAULT_PACK = os.environ.get("SFX_PACK", "none")
_pack = None if DEFAULT_PACK in ("", "none", "synth") else DEFAULT_PACK


def use_pack(name):
    """팩 이름 → 그 팩, "none"/"synth" → 합성만, None → 기본값(DEFAULT_PACK)."""
    global _pack
    name = DEFAULT_PACK if name is None else name
    _pack = None if name in ("", "none", "synth") else name


@lru_cache(maxsize=None)
def _pack_wav(pack, name):
    import wave
    f = PACK_DIR / pack / f"{name}.wav"
    if not f.exists():
        return None
    with wave.open(str(f)) as w:
        a = np.frombuffer(w.readframes(w.getnframes()), "<i2").astype(np.float32) / 32767
    return a.reshape(-1, 2)


def sound(name, **kw):
    """이름(+매개변수) → 스테레오 float32 (n, 2). 팩이 켜져 있고 그 이름이 팩에 있으면 팩 소리(매개변수는 무시)."""
    if _pack:
        y = _pack_wav(_pack, name)
        if y is not None:
            return y
    return synth(name, **kw)


def for_effect(kind):
    """효과 종류 → (소리, 시각 보정초, 크기). 사전에 없으면 None — 그 효과에는 소리를 넣지 않는다."""
    return EFFECT_SFX.get(kind)


def mix(track, events, vol=DEFAULT_VOL):
    """track(n,2) 에 [(초, 소리이름 또는 (이름, {매개변수}), 크기)] 를 더한다. 같은 자리에 0.12초 안으로 겹치면 뒤 것을 버린다."""
    last = -9
    for ev in sorted(events, key=lambda e: e[0]):
        t, nm = ev[0], ev[1]; g = ev[2] if len(ev) > 2 else 1.0
        if t - last < .12:
            continue
        last = t
        nm, kw = (nm, {}) if isinstance(nm, str) else nm
        s = sound(nm, **kw) * g * vol; i = max(0, int(t * SR)); m = min(len(s), len(track) - i)
        if m > 0:
            track[i:i + m] += s[:m]
    return track


def write_wav(path, y):
    import wave
    path = Path(path); path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())
    return path


def _export(folder):
    folder = Path(folder)
    for nm in SOUNDS + LOUD:
        write_wav(folder / f"{nm}.wav", sound(nm, i=4) if nm == "cell" else sound(nm))
    print(f"{len(SOUNDS) + len(LOUD)}개 → {folder}")


if __name__ == "__main__":
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    if "--list" in sys.argv:
        for nm in SOUNDS + LOUD:
            y = sound(nm, i=4) if nm == "cell" else sound(nm)
            kinds = [k for k, v in EFFECT_SFX.items() if v[0] == nm]
            print(f"{nm:12s} {len(y) / SR:5.2f}s  {'큰 소리' if nm in LOUD else ''}{' ← ' + ', '.join(kinds) if kinds else ''}")
    elif "--play" in sys.argv:
        nm = sys.argv[sys.argv.index("--play") + 1]
        print(write_wav(Path("out") / f"sfx_{nm}.wav", sound(nm)))
    elif "--export" in sys.argv:
        _export(sys.argv[sys.argv.index("--export") + 1])
    else:
        print(__doc__)
