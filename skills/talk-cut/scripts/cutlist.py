"""컷 목록(cut_list.json) 다루기 — 사람이 판단한 결과를 표에 반영하고, 표대로 자르면 몇 초가 되는지 본다.

    python cutlist.py show projects/p/cut_list.json                 # 표 다시 쓰기(cut_list.md) + 남는 길이
    python cutlist.py set projects/p/cut_list.json 3 남김            # 3번은 자르지 않는다
    python cutlist.py set projects/p/cut_list.json 4,7 자름          # 4번 · 7번은 자른다
    python cutlist.py add projects/p/cut_list.json 81.2 95.6 곁가지 "오늘 이야기와 상관없는 일화"   # 줄 더하기(기본 «판단 필요»)
    python cutlist.py range projects/p/cut_list.json 120 360         # 쓸 구간(3~5분)을 바꾸기

결정은 세 가지: «자름» · «남김» · «판단 필요». 판단 필요가 남아 있으면 apply_cuts.py 가 자르지 않고 멈춘다
(찾는 것은 Claude 가, 자를지는 사람이 정한다).

cut_list.json 모양:
  {"src": 원본 영상, "words": 받아쓰기, "lang": "ko", "range": [시작, 끝], "rows": [
     {"no": 1, "s": 12.30, "e": 13.10, "text": "음", "tr": "", "reason": "군말", "why": "…", "decision": "자름"}, …]}
"""
import json
import sys
from pathlib import Path

DECISIONS = ("자름", "남김", "판단 필요")
REASONS = ("군말", "반복", "무음", "곁가지")


def load(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def save(path, d):
    d["rows"].sort(key=lambda r: r["s"])
    for i, r in enumerate(d["rows"], 1):
        r["no"] = i
    Path(path).write_text(json.dumps(d, ensure_ascii=False, indent=1), encoding="utf-8")
    write_md(path, d)


def union(spans):
    out = []
    for a, b in sorted(spans):
        if out and a <= out[-1][1] + 1e-3:
            out[-1][1] = max(out[-1][1], b)
        else:
            out.append([a, b])
    return out


def keep_ranges(d, undecided=None):
    """쓸 구간에서 «자름» 줄을 뺀 나머지 [[a, b], …]. undecided = None(판단 필요가 있으면 오류) · "keep" · "cut"."""
    lo, hi = d["range"]
    left = [r for r in d["rows"] if r["decision"] == "판단 필요"]
    if left and undecided is None:
        raise ValueError("판단 필요 " + ", ".join(str(r["no"]) for r in left) + "번이 남아 있습니다 — 자름/남김을 정해 주세요")
    cuts = [(max(lo, r["s"]), min(hi, r["e"])) for r in d["rows"]
            if r["decision"] == "자름" or (r["decision"] == "판단 필요" and undecided == "cut")]
    keep, t = [], lo
    merged = []
    for a, b in union([c for c in cuts if c[1] > c[0]]):      # 두 컷 사이에 0.15초도 안 남으면 그 부스러기도 자른다(이음매가 툭툭 끊기지 않게)
        if merged and a - merged[-1][1] < .15:
            merged[-1][1] = b
        else:
            merged.append([a, b])
    for a, b in merged:
        if a - t > .15:
            keep.append([round(t, 3), round(a, 3)])
        t = max(t, b)
    if hi - t > .15:
        keep.append([round(t, 3), round(hi, 3)])
    return keep


def total(keep):
    return sum(b - a for a, b in keep)


def fmt(t):
    m, s = divmod(t, 60)
    return f"{int(m)}:{s:05.2f}"


def write_md(path, d):
    path = Path(path)
    foreign = d.get("lang", "ko") != "ko"
    lo, hi = d["range"]
    head = ["번호", "시작", "끝", "길이", "말"] + (["번역"] if foreign else []) + ["자를 이유", "왜", "결정"]
    lines = [f"# 컷 목록 — {Path(d['src']).name}", "",
             f"- 쓸 구간: {fmt(lo)} ~ {fmt(hi)} ({hi - lo:.1f}초) · 구간 밖은 쓰지 않는다",
             "- 결정: «자름» · «남김» · «판단 필요». 판단 필요가 남아 있으면 자르지 않는다", "",
             "| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    for r in d["rows"]:
        cells = [str(r["no"]), fmt(r["s"]), fmt(r["e"]), f"{r['e'] - r['s']:.2f}", r.get("text", "").replace("|", "/")]
        if foreign:
            cells.append(r.get("tr", "").replace("|", "/"))
        cells += [r["reason"], r.get("why", "").replace("|", "/"), r["decision"]]
        lines.append("| " + " | ".join(cells) + " |")
    n = {k: sum(1 for r in d["rows"] if r["decision"] == k) for k in DECISIONS}
    sure = total(keep_ranges(d, "keep"))
    allcut = total(keep_ranges(d, "cut"))
    lines += ["", f"- 줄 {len(d['rows'])}개 · 자름 {n['자름']} · 남김 {n['남김']} · 판단 필요 {n['판단 필요']}",
              f"- 표대로 자르면: **{sure:.1f}초**" + (f" (판단 필요까지 모두 자르면 {allcut:.1f}초)" if n["판단 필요"] else ""),
              f"- 원래 구간 {hi - lo:.1f}초에서 {hi - lo - sure:.1f}초 줄어듦"]
    md = path.with_suffix(".md")
    md.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return md, sure


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if len(sys.argv) < 3:
        sys.exit(__doc__)
    cmd, path = sys.argv[1], sys.argv[2]
    d = load(path)
    if cmd == "set":
        nos = [int(x) for x in sys.argv[3].split(",")]; dec = sys.argv[4]
        if dec not in DECISIONS:
            sys.exit(f"결정은 {DECISIONS} 중 하나")
        for r in d["rows"]:
            if r["no"] in nos:
                r["decision"] = dec
        print(f"{nos} → {dec}")
    elif cmd == "add":
        s, e, reason = float(sys.argv[3]), float(sys.argv[4]), sys.argv[5]
        why = sys.argv[6] if len(sys.argv) > 6 else ""
        dec = sys.argv[7] if len(sys.argv) > 7 else "판단 필요"
        if reason not in REASONS:
            print(f"(참고) 자를 이유는 보통 {REASONS} 중 하나")
        text = ""
        try:
            ws = json.loads(Path(d["words"]).read_text(encoding="utf-8"))["words"]
            text = " ".join(w["w"] for w in ws if s <= (w["s"] + w["e"]) / 2 <= e)
        except Exception:
            pass
        d["rows"].append({"no": 0, "s": s, "e": e, "text": text[:200], "tr": "", "reason": reason, "why": why, "decision": dec})
    elif cmd == "range":
        d["range"] = [float(sys.argv[3]), float(sys.argv[4])]
        lo, hi = d["range"]
        d["rows"] = [r for r in d["rows"] if r["e"] > lo and r["s"] < hi]
    elif cmd != "show":
        sys.exit(__doc__)
    save(path, d)
    md, sure = write_md(path, d)
    print(f"표: {md}  ·  표대로 자르면 {sure:.1f}초")


if __name__ == "__main__":
    main()
