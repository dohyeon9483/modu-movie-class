"""자를 곳 후보 찾기 — 받아쓰기(낱말 시각) + 소리 크기로 «무음 · 군말 · 반복» 후보를 컷 목록 표로 만든다. **자르지 않는다.**

    python find_cuts.py raw/연설.mp4 projects/p/연설.words.json --from 245 --to 470 --out projects/p
    python find_cuts.py raw/내영상.mp4 projects/p/내영상.words.json --min-gap 0.6 --keep-gap 0.2

→ projects/p/cut_list.json (기계가 읽는 표) · cut_list.md (사람이 읽는 표: 번호 · 시작 · 끝 · 말 · [번역] · 자를 이유 · 왜 · 결정)

찾는 것
- 무음: 낱말 사이 빈틈이 --min-gap(0.7초) 넘고, **소리 크기로도 조용한** 곳. 숨 쉴 틈으로 앞뒤 --keep-gap(0.15초)씩 남긴다.
  받아쓰기로는 빈틈인데 소리가 큰 곳(박수 · 웃음 · 잡음 · 화면 시연)은 «판단 필요».
- 군말: 음 · 어 · 아 · 에 · um · uh 같은 뜻 없는 소리. «이제 · 약간 · 그러니까 · like · you know» 처럼 뜻이 있을 수도 있는 말은 «판단 필요».
- 반복: 같은 낱말 · 두세 낱말 묶음이 바로 이어서 다시 나온 곳(더듬기). 기본은 앞의 것을 자르는 «판단 필요».
- 곁가지(오늘 이야기와 상관없는 부분)는 기계가 못 찾는다 — Claude 가 받아쓰기를 읽고 cutlist.py add 로 «판단 필요» 줄을 더한다.

자르는 끝점은 말 위에 두지 않는다: 낱말 시각 안으로 들어가지 않게 하고, 앞뒤 0.08초 안에서 가장 조용한 곳으로 옮긴다.
외국어(--lang 이 ko 가 아니면) 표에 «번역» 칸이 생긴다 — 비워 두고 Claude 가 채운다(없는 말을 더하지 않기).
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ff  # noqa: E402
import cutlist  # noqa: E402

SR = 16000
WIN = .02                    # 소리 크기를 재는 창(초)
FILLER = {"ko": {"음", "어", "아", "에", "으", "엄", "흠", "그", "저"},
          "en": {"um", "uh", "erm", "er", "ah", "hmm", "mm", "uhm", "eh"}}
MAYBE = {"ko": {"이제", "약간", "그러니까", "그니까", "뭐", "막", "좀", "그냥", "아무튼"},
         "en": {"like", "so", "well", "basically", "actually", "okay", "right"}}
MAYBE2 = {"en": {("you", "know"), ("i", "mean"), ("sort", "of"), ("kind", "of")}, "ko": set()}


def norm(w):
    return re.sub(r"[^\w가-힣']", "", w.lower())


def loudness(src):
    raw = subprocess.run([ff.ffmpeg(), "-nostdin", "-v", "error", "-i", str(src), "-vn", "-ac", "1", "-ar", str(SR),
                          "-f", "f32le", "-"], capture_output=True, check=True).stdout
    y = np.frombuffer(raw, np.float32)
    n = int(SR * WIN); m = len(y) // n
    rms = np.sqrt((y[:m * n].reshape(m, n).astype(np.float64) ** 2).mean(1))
    return 20 * np.log10(rms + 1e-9)


def main():
    ap = argparse.ArgumentParser(description="자를 곳 후보 찾기(자르지 않음)")
    ap.add_argument("video"); ap.add_argument("words")
    ap.add_argument("--from", dest="t_from", type=float, help="쓸 구간 시작(초). 없으면 처음")
    ap.add_argument("--to", dest="t_to", type=float, help="쓸 구간 끝(초). 없으면 끝")
    ap.add_argument("--out", help="결과 폴더(기본: words.json 이 있는 폴더)")
    ap.add_argument("--lang", help="말 언어(기본: words.json 에 적힌 것, 없으면 ko)")
    ap.add_argument("--min-gap", type=float, default=.7, help="이만큼(초) 넘는 쉼을 무음 후보로")
    ap.add_argument("--keep-gap", type=float, default=.15, help="무음을 자를 때 앞뒤로 남길 숨 쉴 틈(초)")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    src, wpath = Path(a.video), Path(a.words)
    wd = json.loads(wpath.read_text(encoding="utf-8"))
    lang = (a.lang or wd.get("lang") or "ko").split("-")[0]
    dur = ff.duration(src)
    lo = a.t_from if a.t_from is not None else 0.0
    hi = min(a.t_to, dur) if a.t_to is not None else dur
    ws = [w for w in wd["words"] if lo - .01 <= w["s"] and w["e"] <= hi + .01]
    if not ws:
        sys.exit("이 구간에 낱말이 없습니다 — --from/--to 와 받아쓰기를 확인하세요.")
    db = loudness(src)
    idx = lambda t: min(len(db) - 1, max(0, int(t / WIN)))
    speech = np.concatenate([db[idx(w["s"]):idx(w["e"]) + 1] for w in ws]) if ws else db
    level = float(np.percentile(speech, 75)); quiet = level - 20

    def snap(t, lo_, hi_):
        """t 를 [lo_, hi_] 안에서 앞뒤 0.08초 중 가장 조용한 곳으로."""
        a0, b0 = max(lo_, t - .08), min(hi_, t + .08)
        if b0 - a0 < WIN:
            return t
        i0, i1 = idx(a0), idx(b0)
        j = i0 + int(np.argmin(db[i0:i1 + 1]))
        return round(min(max(j * WIN + WIN / 2, a0), b0), 3)

    rows = []
    fill, maybe, maybe2 = FILLER.get(lang, set()), MAYBE.get(lang, set()), MAYBE2.get(lang, set())

    def add(s, e, text, reason, why, decision):
        if e - s >= .12:
            rows.append({"no": 0, "s": round(s, 3), "e": round(e, 3), "text": text, "tr": "", "reason": reason, "why": why, "decision": decision})

    # 무음: 구간 시작 ~ 첫 낱말, 낱말 사이, 마지막 낱말 ~ 구간 끝
    bounds = [(lo, ws[0]["s"])] + [(ws[i]["e"], ws[i + 1]["s"]) for i in range(len(ws) - 1)] + [(ws[-1]["e"], hi)]
    for i, (g0, g1) in enumerate(bounds):
        if g1 - g0 < a.min_gap:
            continue
        seg = db[idx(g0):idx(g1) + 1]
        q = seg < quiet
        edge = i == 0 or i == len(bounds) - 1
        keep_l = 0 if i == 0 else a.keep_gap
        keep_r = 0 if i == len(bounds) - 1 else a.keep_gap
        loud_share = 1 - float(q.mean()) if len(q) else 0
        s, e = g0 + keep_l, g1 - keep_r
        if loud_share > .5:
            add(s, e, "(말 없음 · 소리 있음)", "무음", f"받아쓰기로는 {g1 - g0:.1f}초 빈틈인데 소리가 크다(박수 · 잡음 · 시연?) — 들어 보고 정하기", "판단 필요")
            continue
        s, e = snap(s, g0, g1), snap(e, g0, g1)
        mean_db = max(-90.0, float(seg.mean())) if len(seg) else -90
        add(s, e, "(쉼)", "무음", f"{'구간 ' + ('앞' if i == 0 else '끝') + ' ' if edge else '말 사이 '}{g1 - g0:.1f}초 쉼 · 소리 {mean_db:.0f}dB(말 {level:.0f}dB)" +
            ("" if edge else f" · 앞뒤 {a.keep_gap:g}초 남김"), "자름")

    # 군말 · 반복
    N = [norm(w["w"]) for w in ws]
    i = 0
    while i < len(ws):
        w = ws[i]; n = N[i]
        prev_e = ws[i - 1]["e"] if i else lo
        nxt_s = ws[i + 1]["s"] if i + 1 < len(ws) else hi
        if n in fill or (n and n in maybe) or (i + 1 < len(ws) and (n, N[i + 1]) in maybe2):
            two = i + 1 < len(ws) and (n, N[i + 1]) in maybe2
            last = ws[i + 1] if two else w
            nxt_s2 = ws[i + 2]["s"] if two and i + 2 < len(ws) else nxt_s
            s = snap(max(prev_e, w["s"] - .03), prev_e, w["s"])
            e = snap(min(nxt_s2, last["e"] + .03), last["e"], nxt_s2)
            sure = n in fill
            add(s, e, w["w"] + (" " + ws[i + 1]["w"] if two else ""), "군말",
                "뜻 없는 소리" if sure else "뜻이 있을 수도 있는 말버릇 — 문장에서 빼도 뜻이 같은지 보기", "자름" if sure else "판단 필요")
            i += 2 if two else 1
            continue
        hit = 0
        for k in (3, 2, 1):                              # 같은 말 묶음이 바로 다시 나오는가
            if i + 2 * k <= len(ws) and all(N[i + j] and N[i + j] == N[i + k + j] for j in range(k)):
                hit = k; break
        if hit:
            first = ws[i:i + hit]; again = ws[i + hit]
            s = snap(max(prev_e, first[0]["s"] - .03), prev_e, first[0]["s"])
            e = snap(again["s"] - .02, first[-1]["e"], again["s"])
            add(s, e, " ".join(x["w"] for x in first), "반복",
                f"«{' '.join(x['w'] for x in first)}» 를 바로 다시 말함 — 앞의 것을 자르는 안. 어느 쪽을 남길지 들어 보고 정하기", "판단 필요")
            i += hit
            continue
        i += 1

    outdir = Path(a.out) if a.out else wpath.parent
    outdir.mkdir(parents=True, exist_ok=True)
    d = {"src": str(src.resolve()), "words": str(wpath.resolve()), "lang": lang, "range": [round(lo, 3), round(hi, 3)], "rows": rows}
    path = outdir / "cut_list.json"
    cutlist.save(path, d)
    md, sure = cutlist.write_md(path, d)
    by = {}
    for r in d["rows"]:
        by.setdefault(r["reason"], []).append(r)
    print(f"구간 {lo:.1f}~{hi:.1f}초({hi - lo:.1f}초) · 낱말 {len(ws)} · 말소리 크기 {level:.0f}dB, 조용함 기준 {quiet:.0f}dB")
    print("후보: " + " · ".join(f"{k} {len(v)}" for k, v in by.items()) + f"  (판단 필요 {sum(1 for r in d['rows'] if r['decision'] == '판단 필요')})")
    print(f"표: {md}\n«자름» 줄만 자르면 {sure:.1f}초. 아직 자르지 않았습니다 — 표를 읽고 정한 뒤 apply_cuts.py.")


if __name__ == "__main__":
    main()
