"""자막 표 만들기 — 받아쓰기(낱말 시각)에서 하단 자막 조각을 나눠 captions.json · captions.md 로. **화면에 넣지 않는다.**

    python make_captions.py projects/p/내영상.words.json --out projects/p                       # 한국어 영상
    python make_captions.py projects/p/연설.words.json --edl projects/p/edl.json --out projects/p   # 자른 시안 시각으로 옮기기
    python make_captions.py projects/p/연설.words.json --translate --out projects/p              # 외국어 → 번역 자막 칸 비워 두기
    python make_captions.py ... --max-chars 14 --lines 2

- 자막 조각: 한 줄 --max-chars(14자 안팎), 최대 --lines(2)줄. 쉼표 · 문장 끝 · 0.5초 넘는 쉼(말의 마디)에서 끊는다.
- 시각: 그 말이 시작할 때 나오고, 다음 자막이 0.6초 안에 오면 그때까지, 아니면 말이 끝나고 0.3초 더 머문다.
- --edl(talk-cut 의 edl.json) 을 주면 원본 시각을 자른 시안의 시각으로 옮기고, 잘려 나간 말은 뺀다.
- --translate(또는 받아쓰기 언어가 ko 가 아니면): «자막» 칸을 비우고 «원문» 칸에 원래 말을 둔다. Claude 가 번역을 채운다 —
  뜻은 줄여도 되지만 없는 말을 더하지 않는다. 원고 전문과 다르게 말한 곳은 «메모» 칸에 «원고와 다름».
- 강조어 칸은 비워 둔다. 줄마다 0~1개, 전체에서 너무 많지 않게 사람이(또는 Claude 가 제안하고 사람이) 고른다.
다음: 표를 읽고 고친 뒤 captions_tool.py md2json → captions_tool.py check → burn_captions.py --stills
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


sys.path.insert(0, str(Path(__file__).resolve().parent))
import captions_tool as ct  # noqa: E402


def map_edl(words, edl):
    keep = edl["keep"]; starts, acc = [], 0.0
    for a, b in keep:
        starts.append(acc); acc += b - a
    out = []
    for w in words:
        m = (w["s"] + w["e"]) / 2
        for (a, b), s0 in zip(keep, starts):
            if a <= m <= b:
                out.append(dict(w, s=round(s0 + max(a, w["s"]) - a, 3), e=round(s0 + min(b, w["e"]) - a, 3)))
                break
    return out, acc


def chunk(words, limit, gap=.5):
    out, cur = [], []
    txt = lambda c: " ".join(x["w"] for x in c)
    for i, w in enumerate(words):
        over = len(txt(cur + [w])) > limit
        if over and w["w"][-1:] in ".?!,。" and len(txt(cur + [w])) <= limit * 1.3:
            over = False                 # 마디 끝 낱말 하나 때문에 끊지 않는다(«decade.» 만 따로 남지 않게)
        if cur and (over or w["s"] - cur[-1]["e"] > gap):
            out.append(cur); cur = []
        cur.append(w)
        if w["w"][-1:] in ".?!,。" and len(txt(cur)) >= limit * .35:
            out.append(cur); cur = []
    if cur:
        if out and len(txt(cur)) <= 4 and len(txt(out[-1] + cur)) <= limit + 4 and cur[0]["s"] - out[-1][-1]["e"] < gap:
            out[-1] += cur
        else:
            out.append(cur)
    return out


def main():
    ap = argparse.ArgumentParser(description="자막 표 만들기(화면에 넣지 않음)")
    ap.add_argument("words"); ap.add_argument("--out", help="결과 폴더(기본: words.json 폴더)")
    ap.add_argument("--edl", help="talk-cut 의 edl.json — 자른 시안의 시각으로 옮긴다")
    ap.add_argument("--video", help="자막을 얹을 영상(burn_captions.py 가 기본으로 쓴다)")
    ap.add_argument("--translate", action="store_true", help="번역 자막(자막 칸을 비워 둠)")
    ap.add_argument("--max-chars", type=int, default=14, help="한 줄 글자 수(빈칸 포함)")
    ap.add_argument("--lines", type=int, default=2, help="최대 줄 수")
    ap.add_argument("--src-chars", type=int, default=42, help="번역할 때 원문 한 조각의 최대 글자 수")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    wp = Path(a.words); d = json.loads(wp.read_text(encoding="utf-8"))
    lang = d.get("lang") or "ko"
    translate = a.translate or lang != "ko"
    words = [w for w in d["words"] if w["w"].strip()]
    total = None
    if a.edl:
        words, total = map_edl(words, json.loads(Path(a.edl).read_text(encoding="utf-8")))
    groups = chunk(words, a.src_chars if translate else a.max_chars * a.lines)
    caps = []
    for g in groups:
        src = " ".join(x["w"] for x in g).strip()
        if not translate and src[-1:] == ".":
            src = src[:-1]
        caps.append({"no": 0, "s": round(g[0]["s"], 3), "e": round(g[-1]["e"], 3), "text": "" if translate else src,
                     "emph": "", "src": src if translate else "", "note": ""})
    for x, y in zip(caps, caps[1:]):
        x["e"] = round(y["s"] if y["s"] - x["e"] < .6 else x["e"] + .3, 3)
    if caps:
        caps[-1]["e"] = round(caps[-1]["e"] + .3 if total is None else min(total, caps[-1]["e"] + .3), 3)
    for c in caps:
        if c["e"] - c["s"] < .7:
            c["e"] = round(c["s"] + .7, 3)
    out = Path(a.out) if a.out else wp.parent
    out.mkdir(parents=True, exist_ok=True)
    doc = {"words": str(wp.resolve()), "edl": str(Path(a.edl).resolve()) if a.edl else None,
           "video": str(Path(a.video).resolve()) if a.video else None, "lang": lang, "translate": translate,
           "max_chars": a.max_chars, "lines_max": a.lines, "captions": caps}
    path = out / "captions.json"
    ct.save(path, doc)
    print(f"자막 {len(caps)}조각 → {path} · {path.with_suffix('.md')}" + ("  (자막 칸이 비어 있음 — 번역을 채운 뒤 md2json)" if translate else ""))
    print("아직 화면에 넣지 않았습니다. 표를 읽고 고친 뒤: captions_tool.py check → burn_captions.py --stills")


if __name__ == "__main__":
    main()
