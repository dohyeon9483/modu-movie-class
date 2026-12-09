"""받아쓰기(.words.json) → 사람이 읽는 transcript.md — 문장 표(시각 · 말 · [번역] · 낱말 시각)와 내용 묶음 표.

    python transcript_md.py projects/p/연설.words.json                 # → projects/p/transcript.md
    python transcript_md.py projects/p/연설.words.json --gap 1.5 --no-word-times

- 문장 표: 번호 · 시작 · 끝 · 말 · 번역(외국어일 때, 비워 둠) · 낱말 시각(낱말(초) …)
- 묶음 표: 말이 --gap(1.2초) 넘게 쉬거나 --block(40초)을 넘으면 새 묶음. 묶음마다 시작 · 끝 · 길이 · 첫 문장 · 요약(비워 둠)
  → Claude 가 요약 칸을 채우고, 그것을 보고 쓸 구간 후보(segments.md)를 고른다. 구간 고르기는 사람이 들어 보고 정한다.
- 번역 · 요약 칸은 비워 둔다. 채울 때 없는 말을 더하지 않는다. 받아쓰기가 원고와 다르면 받아쓰기(실제로 한 말)가 기준.
"""
import argparse
import json
import sys
from pathlib import Path

# 윈도 콘솔(cp949)에서 -h · 한글 출력이 깨지지 않게
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass



def fmt(t):
    m, s = divmod(t, 60)
    return f"{int(m)}:{s:05.2f}"


def main():
    ap = argparse.ArgumentParser(description="받아쓰기 → transcript.md")
    ap.add_argument("words"); ap.add_argument("--out")
    ap.add_argument("--gap", type=float, default=1.2, help="이만큼 쉬면 새 묶음")
    ap.add_argument("--block", type=float, default=40, help="묶음 하나의 최대 길이(초)")
    ap.add_argument("--no-word-times", action="store_true", help="낱말 시각 칸 빼기")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    p = Path(a.words); d = json.loads(p.read_text(encoding="utf-8"))
    words = d["words"]; segs = d.get("segments") or []
    foreign = (d.get("lang") or "ko") != "ko"
    if not segs:   # 문장 정보가 없으면 마침표 · 쉼으로 나눈다
        cur = []
        for i, w in enumerate(words):
            cur.append(w)
            nxt = words[i + 1]["s"] if i + 1 < len(words) else None
            if w["w"][-1:] in ".?!。" or nxt is None or nxt - w["e"] > .8:
                segs.append({"start": cur[0]["s"], "end": cur[-1]["e"], "text": " ".join(x["w"] for x in cur)}); cur = []
    rows = []
    for s in segs:
        ws = [w for w in words if s["start"] - .05 <= w["s"] <= s["end"] + .05]
        rows.append((s, ws))
    head = ["번호", "시작", "끝", "말"] + (["번역"] if foreign else []) + ([] if a.no_word_times else ["낱말 시각"])
    L = [f"# 받아쓰기 — {d.get('clip', p.stem)}", "",
         f"- 언어 {d.get('lang', 'ko')} · 문장 {len(segs)} · 낱말 {len(words)} · 낱말 시각 원본: `{p.name}`",
         "- 받아쓰기는 고유명사를 틀리거나 조용한 곳에 안 한 말을 지어낼 수 있다 — 이상한 줄은 들어 보고 «확인 필요»로 표시",
         "", "## 내용 묶음", "", "| 묶음 | 시작 | 끝 | 길이 | 첫 문장 | 요약 |", "|---|---|---|---|---|---|"]
    blocks, cur = [], []
    for s, ws in rows:
        if cur and (s["start"] - cur[-1][0]["end"] > a.gap or s["end"] - cur[0][0]["start"] > a.block):
            blocks.append(cur); cur = []
        cur.append((s, ws))
    if cur:
        blocks.append(cur)
    for i, b in enumerate(blocks, 1):
        s0, s1 = b[0][0]["start"], b[-1][0]["end"]
        L.append(f"| {i} | {fmt(s0)} | {fmt(s1)} | {s1 - s0:.0f}초 | {b[0][0]['text'].strip()[:60].replace('|', '/')} |  |")
    L += ["", "## 문장", "", "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for i, (s, ws) in enumerate(rows, 1):
        cells = [str(i), fmt(s["start"]), fmt(s["end"]), s["text"].strip().replace("|", "/")]
        if foreign:
            cells.append("")
        if not a.no_word_times:
            cells.append(" ".join(f"{w['w']}({w['s']:.2f})" for w in ws).replace("|", "/"))
        L.append("| " + " | ".join(cells) + " |")
    out = Path(a.out) if a.out else p.with_name("transcript.md")
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print(f"{out}  (문장 {len(rows)} · 묶음 {len(blocks)})" + (" · 번역 · 요약 칸은 비어 있음" if foreign else " · 요약 칸은 비어 있음"))


if __name__ == "__main__":
    main()
