"""장면표(JSON) → 스토리보드 html 한 장 + 대화창에 붙일 장면표(마크다운 표).

파이썬 표준 라이브러리만 씁니다.

    python build_storyboard.py projects/first-video/scenes.json
        → projects/first-video/storyboard.html (장면표 옆에 만든다)
    python build_storyboard.py scenes.json -o projects/first-video/storyboard.html

만든 html 은 파일만 열어도(서버 없이) 보입니다. 장면표를 고치면 이 명령을 다시 돌리세요.
장면표 형식: templates/scenes.example.json
"""
from __future__ import annotations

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


try:  # Windows 콘솔에서 한글이 깨지지 않게
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

TEMPLATE = Path(__file__).resolve().parent.parent / "templates" / "storyboard.html"
OPEN = '<script type="application/json" id="scenes-data">'
CLOSE = "</script>"


def num(x) -> float:
    try:
        return float(x)
    except (TypeError, ValueError):
        return 0.0


def check(data: dict) -> list[str]:
    """장면 사이 빈 시간 · 겹침 · 길이 0 · 자막 없음을 찾는다(스토리보드 화면에도 같은 점검이 뜬다)."""
    out, cursor = [], 0.0
    scenes = sorted(data.get("scenes") or [], key=lambda s: num(s.get("start")))
    if not scenes:
        out.append("장면이 하나도 없습니다")
    for i, s in enumerate(scenes):
        name = f"장면 {s.get('no', i + 1)}"
        a, b = num(s.get("start")), num(s.get("end"))
        if b <= a:
            out.append(f"{name}: 끝({b:.1f}초)이 시작({a:.1f}초)보다 앞이거나 같습니다")
        if a > cursor + 0.05:
            out.append(f"{cursor:.1f}~{a:.1f}초가 어느 장면에도 없습니다")
        if a < cursor - 0.05:
            out.append(f"{name}이 앞 장면과 {cursor - a:.1f}초 겹칩니다")
        if not str(s.get("caption") or "").strip():
            out.append(f"{name}: 자막이 비었습니다")
        cursor = max(cursor, b)
    return out


def md_table(data: dict) -> str:
    def cell(v):
        return str(v or "").replace("|", "/").replace("\n", " ")
    rows = ["| 장면 | 시작–끝(초) | 길이 | 화면에 보이는 것 | 자막 | 소리 | 메모 |", "|---|---|---|---|---|---|---|"]
    for i, s in enumerate(sorted(data.get("scenes") or [], key=lambda s: num(s.get("start")))):
        a, b = num(s.get("start")), num(s.get("end"))
        rows.append(f"| {s.get('no', i + 1)} | {a:.1f}–{b:.1f} | {b - a:.1f}초 | {cell(s.get('screen'))} | "
                    f"{cell(s.get('caption'))} | {cell(s.get('sound'))} | {cell(s.get('note'))} |")
    return "\n".join(rows)


def main():
    ap = argparse.ArgumentParser(description="장면표(JSON) → 스토리보드 html")
    ap.add_argument("scenes", help="장면표 JSON 파일")
    ap.add_argument("-o", "--out", help="만들 html 경로. 기본: 장면표 옆 storyboard.html")
    args = ap.parse_args()

    src = Path(args.scenes).expanduser().resolve()
    try:
        data = json.loads(src.read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise SystemExit(f"장면표 파일이 없습니다: {src}")
    except json.JSONDecodeError as e:
        raise SystemExit(f"장면표가 JSON 형식이 아닙니다: {e}")
    if not isinstance(data, dict) or not isinstance(data.get("scenes"), list):
        raise SystemExit('장면표에는 "scenes": [ … ] 목록이 있어야 합니다(templates/scenes.example.json 참고)')

    out = Path(args.out).expanduser().resolve() if args.out else src.with_name("storyboard.html")
    html = TEMPLATE.read_text(encoding="utf-8")
    i = html.index(OPEN) + len(OPEN)
    j = html.index(CLOSE, i)
    payload = json.dumps(data, ensure_ascii=False, indent=2).replace("</", "<\\/")  # html 안에서 안전하게
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(html[:i] + "\n" + payload + "\n" + html[j:], encoding="utf-8")

    scenes = data["scenes"]
    total = max((num(s.get("end")) for s in scenes), default=0)
    print(f"스토리보드: {out}")
    print(f"장면 {len(scenes)}개 · 전체 {total:.1f}초\n")
    print(md_table(data))
    problems = check(data)
    if problems:
        print("\n확인할 것:")
        for p in problems:
            print(f"- {p}")


if __name__ == "__main__":
    main()
