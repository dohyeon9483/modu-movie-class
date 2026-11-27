"""잘린 말 확인 — 자른 결과를 다시 받아쓴 것과 «남기기로 한 말»을 비교해 빠지거나 잘린 말을 찾는다.

    python check_cuts.py projects/p/edl.json projects/p/check/p.words.json          # 다시 받아쓴 것과 비교
    python check_cuts.py projects/p/edl.json                                         # 다시 받아쓰기 전: 이음매에 걸친 낱말만

edl.json 은 apply_cuts.py 가 만든다(원본 받아쓰기 경로는 그 안의 cut_list.json 에서 찾는다).
결과: 표(시안 시각 · 원본 시각 · 앞뒤 말 · 무엇이 이상한지)를 화면에 출력하고 <edl 폴더>/check_cuts.md 로 저장.
문제가 없으면 «빠지거나 잘린 말 없음». 종료 코드: 문제 있으면 1.

보는 것
1. 이음매에 걸친 낱말 — 남긴 조각의 끝 · 시작이 낱말 한가운데를 지나면 그 낱말이 반쯤 잘린다(받아쓰기 없이도 안다)
2. 빠진 말 — 남기기로 한 낱말이 다시 받아쓴 결과에 없다(잘렸거나 묻혔다)
3. 새로 생긴 말 — 다시 받아쓴 결과에만 있다(이음매에서 소리가 붙어 다른 말로 들림 · 받아쓰기 환각). 들어 보고 판단
받아쓰기는 매번 조금씩 다르게 적으므로, 한두 낱말 차이는 직접 들어 보고 정한다.
"""
import difflib
import json
import re
import sys
from pathlib import Path


def norm(w):
    return re.sub(r"[^\w가-힣']", "", w.lower())


def fmt(t):
    m, s = divmod(t, 60)
    return f"{int(m)}:{s:05.2f}"


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    edl_p = Path(sys.argv[1]); edl = json.loads(edl_p.read_text(encoding="utf-8"))
    cl = json.loads(Path(edl["cut_list"]).read_text(encoding="utf-8"))
    src_words = json.loads(Path(cl["words"]).read_text(encoding="utf-8"))["words"]
    keep = edl["keep"]
    starts, acc = [], 0.0
    for a, b in keep:
        starts.append(acc); acc += b - a

    def to_out(t):
        for (a, b), s0 in zip(keep, starts):
            if a - 1e-3 <= t <= b + 1e-3:
                return s0 + t - a
        return None

    rows = []
    # 1. 이음매에 걸친 낱말
    for i, (a, b) in enumerate(keep):
        for w in src_words:
            for edge, side in ((a, "시작"), (b, "끝")):
                if w["s"] + .03 < edge < w["e"] - .03:
                    ot = to_out(edge)
                    rows.append(("이음매에 걸침", ot, w["s"], f"«{w['w']}» 가 조각 {i + 1} {side}({edge:.2f}초)에서 반쯤 잘림 — 끝점을 낱말 밖으로"))
    # 기대하는 말: 남긴 조각 안에 가운데가 든 낱말
    exp = []
    for w in src_words:
        m = (w["s"] + w["e"]) / 2
        ot = to_out(m)
        if ot is not None:
            exp.append((w, ot))
    if len(sys.argv) > 2:
        new = json.loads(Path(sys.argv[2]).read_text(encoding="utf-8"))["words"]
        A = [norm(w["w"]) for w, _ in exp]; B = [norm(w["w"]) for w in new]
        sm = difflib.SequenceMatcher(a=A, b=B, autojunk=False)
        for tag, i1, i2, j1, j2 in sm.get_opcodes():
            if tag in ("delete", "replace"):
                miss = exp[i1:i2]
                ctx_a = " ".join(w["w"] for w, _ in exp[max(0, i1 - 3):i1]); ctx_b = " ".join(w["w"] for w, _ in exp[i2:i2 + 3])
                got = " ".join(w["w"] for w in new[j1:j2])
                rows.append(("빠진 말" if tag == "delete" else "다르게 들림", miss[0][1], miss[0][0]["s"],
                             f"«{' '.join(w['w'] for w, _ in miss)}»" + (f" → 다시 받아쓰니 «{got}»" if got else "") + f"  (앞: {ctx_a} / 뒤: {ctx_b})"))
            elif tag == "insert":
                got = " ".join(w["w"] for w in new[j1:j2])
                rows.append(("새로 생긴 말", new[j1]["s"], None, f"«{got}» — 남긴 말에 없던 말. 이음매에서 소리가 붙었거나 받아쓰기 환각"))
        ratio = sm.ratio()
    else:
        ratio = None
    rows.sort(key=lambda r: (r[1] if r[1] is not None else 1e9))
    lines = [f"# 잘린 말 확인 — {Path(edl['src']).name}", "",
             f"- 조각 {len(keep)}개 · 길이 {acc:.2f}초 · 남기기로 한 낱말 {len(exp)}개" + (f" · 다시 받아쓴 것과 같은 비율 {ratio * 100:.0f}%" if ratio is not None else " · 다시 받아쓰기 전(이음매만 봄)"), ""]
    if rows:
        lines += ["| 무엇 | 시안 시각 | 원본 시각 | 내용 |", "|---|---|---|---|"]
        for kind, ot, st, msg in rows:
            lines.append(f"| {kind} | {fmt(ot) if ot is not None else '-'} | {fmt(st) if st is not None else '-'} | {msg.replace('|', '/')} |")
    else:
        lines.append("빠지거나 잘린 말 없음." + ("" if ratio is not None else " (다시 받아쓴 결과와는 아직 비교하지 않았습니다)"))
    out = edl_p.with_name("check_cuts.md"); out.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print("\n".join(lines)); print(f"\n→ {out}")
    sys.exit(1 if rows else 0)


if __name__ == "__main__":
    main()
