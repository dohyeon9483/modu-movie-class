"""자막 표 도구 — 표(md) ↔ captions.json, 읽히는지 점검, SRT · VTT 내보내기.

    python captions_tool.py md2json projects/p/captions.md       # 사람이(또는 Claude 가) 고친 표를 captions.json 에 반영
    python captions_tool.py json2md projects/p/captions.json     # captions.json 에서 표 다시 쓰기
    python captions_tool.py check projects/p/captions.json       # 줄 길이 · 줄 수 · 머무는 시간 · 읽는 속도 · 강조어
    python captions_tool.py srt projects/p/captions.json         # → captions.srt · captions.vtt (자막 칸)
    python captions_tool.py srt projects/p/captions.json --field src   # 원문(영어 등)으로 → captions_src.srt

표(captions.md)의 칸: 번호 · 시작 · 끝 · 자막 · 강조어 · 원문 · 메모. 시각은 «분:초.00».
자막 칸에서 « / » 는 줄바꿈 자리(직접 정할 때). 없으면 --max-chars 에 맞춰 자동으로 두 줄로 나눈다.
번호를 지우거나 줄을 합치고 나눠도 된다 — md2json 이 번호를 다시 매긴다.

check 기준(시작값 — 영상에 맞게 바꾼다): 한 줄 14자 안팎 · 두 줄까지 · 0.8초 넘게 머물기 · 1초에 9자(한국어) 넘게 읽히지 않기 ·
강조어는 그 자막 안에 있는 말 · 강조어가 있는 자막이 전체의 40% 를 넘지 않기.
"""
import argparse
import json
import re
import sys
from pathlib import Path

# 윈도 콘솔(cp949)에서 -h · 한글 출력이 깨지지 않게
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass



def fmt(t):
    m, s = divmod(max(0.0, t), 60)
    return f"{int(m)}:{s:05.2f}"


def parse_t(s):
    s = s.strip()
    if ":" in s:
        m, x = s.split(":", 1); return int(m) * 60 + float(x)
    return float(s)


def split_lines(text, max_chars, lines_max=2):
    """자막 글 → 줄 목록. « / » 로 직접 나눈 것은 그대로. 길면 가운데에 가까운 빈칸(쉼표 뒤 우선)에서 나눈다."""
    if " / " in text:
        return [x.strip() for x in text.split(" / ") if x.strip()]
    text = text.strip()
    if len(text) <= max_chars or " " not in text:
        return [text] if text else []
    if lines_max < 2:
        return [text]
    sp = [m.start() for m in re.finditer(" ", text)]
    mid = len(text) / 2
    best = min(sp, key=lambda i: abs(i - mid) - (3 if text[i - 1] in ",." else 0))
    return [text[:best].strip(), text[best:].strip()]


def save(path, doc):
    path = Path(path)
    for i, c in enumerate(sorted(doc["captions"], key=lambda c: c["s"]), 1):
        c["no"] = i
    doc["captions"].sort(key=lambda c: c["s"])
    for c in doc["captions"]:
        c["lines"] = split_lines(c.get("text", ""), doc.get("max_chars", 14), doc.get("lines_max", 2))
    path.write_text(json.dumps(doc, ensure_ascii=False, indent=1), encoding="utf-8")
    write_md(path, doc)


def write_md(path, doc):
    path = Path(path)
    L = ["# 자막 표", "",
         f"- 자막 {len(doc['captions'])}조각 · 한 줄 {doc.get('max_chars', 14)}자 안팎 · 최대 {doc.get('lines_max', 2)}줄" +
         (f" · 번역 자막(원문 {doc.get('lang')})" if doc.get("translate") else ""),
         "- 자막 칸의 « / » 는 줄바꿈 자리. 고친 뒤 `captions_tool.py md2json` 으로 captions.json 에 반영", "",
         "| 번호 | 시작 | 끝 | 자막 | 강조어 | 원문 | 메모 |", "|---|---|---|---|---|---|---|"]
    for c in doc["captions"]:
        shown = " / ".join(c.get("lines") or []) or c.get("text", "")
        L.append("| " + " | ".join([str(c["no"]), fmt(c["s"]), fmt(c["e"]), shown.replace("|", "/"), c.get("emph", ""),
                                     c.get("src", "").replace("|", "/"), c.get("note", "")]) + " |")
    md = path.with_suffix(".md"); md.write_text("\n".join(L) + "\n", encoding="utf-8")
    return md


def md2json(md_path):
    md = Path(md_path); jp = md.with_suffix(".json")
    doc = json.loads(jp.read_text(encoding="utf-8")) if jp.exists() else {"captions": [], "max_chars": 14, "lines_max": 2}
    caps = []
    for line in md.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|") or line.startswith("|---") or "| 번호 |" in line:
            continue
        cells = [x.strip() for x in line.strip().strip("|").split("|")]
        if len(cells) < 4 or not re.match(r"^\d", cells[1] or ""):
            continue
        cells += [""] * (7 - len(cells))
        caps.append({"no": 0, "s": parse_t(cells[1]), "e": parse_t(cells[2]), "text": cells[3], "emph": cells[4],
                     "src": cells[5], "note": cells[6]})
    doc["captions"] = caps
    save(jp, doc)
    return jp, len(caps)


def check(doc, cps_max=9.0):
    rows = []
    caps = doc["captions"]; mc = doc.get("max_chars", 14); lm = doc.get("lines_max", 2)
    for c in caps:
        lines = c.get("lines") or split_lines(c.get("text", ""), mc, lm)
        d = c["e"] - c["s"]; n = len("".join(lines).replace(" ", ""))
        if not lines:
            rows.append((c["no"], "자막이 비어 있음" + (" — 번역을 채우세요" if doc.get("translate") else ""))); continue
        if len(lines) > lm:
            rows.append((c["no"], f"{len(lines)}줄 — {lm}줄까지"))
        for l in lines:
            if len(l) > mc + 3:
                rows.append((c["no"], f"한 줄 {len(l)}자 «{l}» — {mc}자 안팎으로 나누거나 줄이기"))
        if d < .8:
            rows.append((c["no"], f"{d:.2f}초만 머묾 — 읽기 전에 사라질 수 있음"))
        if d > 0 and n / d > cps_max:
            rows.append((c["no"], f"1초에 {n / d:.1f}자 — 빠름(기준 {cps_max:g}). 줄이거나 나누기"))
        if c.get("emph") and c["emph"] not in " ".join(lines):
            rows.append((c["no"], f"강조어 «{c['emph']}» 가 자막 글에 없음"))
    for a, b in zip(caps, caps[1:]):
        if b["s"] < a["e"] - 1e-3:
            rows.append((a["no"], f"{b['no']}번과 시각이 겹침({fmt(b['s'])} < {fmt(a['e'])})"))
    n_emph = sum(1 for c in caps if c.get("emph"))
    if caps and n_emph / len(caps) > .4:
        rows.append(("전체", f"강조어가 있는 자막 {n_emph}/{len(caps)} — 많으면 강조가 안 된다"))
    return rows


def srt(doc, path, field="text"):
    path = Path(path)
    def ts(t, sep):
        h, r = divmod(max(0.0, t), 3600); m, s = divmod(r, 60)
        return f"{int(h):02d}:{int(m):02d}:{int(s):02d}{sep}{int(round((s - int(s)) * 1000)):03d}"
    S, V = [], ["WEBVTT", ""]
    n = 0
    for c in doc["captions"]:
        body = "\n".join(c.get("lines") or []) if field == "text" else c.get(field, "")
        if not body.strip():
            continue
        n += 1
        S += [str(n), f"{ts(c['s'], ',')} --> {ts(c['e'], ',')}", body, ""]
        V += [f"{ts(c['s'], '.')} --> {ts(c['e'], '.')}", body, ""]
    suffix = "" if field == "text" else "_" + field
    sp = path.with_name(path.stem + suffix + ".srt"); vp = path.with_name(path.stem + suffix + ".vtt")
    sp.write_text("\n".join(S), encoding="utf-8"); vp.write_text("\n".join(V), encoding="utf-8")
    return sp, vp, n


def main():
    ap = argparse.ArgumentParser(description="자막 표 도구")
    ap.add_argument("cmd", choices=["md2json", "json2md", "check", "srt"]); ap.add_argument("path")
    ap.add_argument("--field", default="text", help="srt: text(자막) · src(원문)")
    ap.add_argument("--cps", type=float, default=9.0, help="check: 1초에 읽는 글자 수 기준(한국어 9 안팎)")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    p = Path(a.path)
    if a.cmd == "md2json":
        jp, n = md2json(p); print(f"{n}조각 → {jp}"); return
    doc = json.loads(p.read_text(encoding="utf-8"))
    if a.cmd == "json2md":
        save(p, doc); print(write_md(p, doc))
    elif a.cmd == "check":
        rows = check(doc, a.cps)
        print(f"자막 {len(doc['captions'])}조각 점검 — 문제 {len(rows)}건")
        for no, msg in rows:
            print(f"  {no}번: {msg}" if no != "전체" else f"  전체: {msg}")
        if not rows:
            print("  ✓ 줄 길이 · 줄 수 · 머무는 시간 · 읽는 속도 문제 없음(화면 위치 · 가림 영역은 burn_captions.py --stills 로)")
        sys.exit(1 if rows else 0)
    elif a.cmd == "srt":
        sp, vp, n = srt(doc, p, a.field); print(f"{n}개 → {sp} · {vp}")


if __name__ == "__main__":
    main()
