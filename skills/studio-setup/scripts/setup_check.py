"""작업 폴더 준비 + 도구 점검 — 무엇이 있고 무엇이 없는지 표로 보여 준다.

설치는 하지 않습니다. 없는 것은 Claude 에게 «설치해 줘»라고 부탁하세요(무엇을 설치할지 먼저 보여 주고 허락받고 설치합니다).
파이썬 표준 라이브러리만 씁니다.

    python setup_check.py                    # 지금 폴더를 작업 폴더로: raw · assets · projects · exports 만들기 + 점검
    python setup_check.py --root D:/shorts-studio
    python setup_check.py --no-make          # 폴더는 만들지 않고 점검만
    python setup_check.py --copy-rules       # 작업 규칙 견본(CLAUDE.md)을 작업 폴더에 복사(이미 있으면 건드리지 않음)
"""
from __future__ import annotations

import argparse
import importlib.util
import os
import shutil
import subprocess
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

SKILL_DIR = Path(__file__).resolve().parent.parent
RULES = SKILL_DIR / "templates" / "CLAUDE.md"
FOLDERS = [("raw", "받은 원본(읽기만)"), ("assets", "사진 · 음악 · 글꼴 같은 재료"),
           ("projects", "영상 프로젝트(프로젝트마다 하위 폴더)"), ("exports", "완성 파일")]


def run_version(cmd: list[str]) -> str | None:
    """명령을 실행해 첫 줄(버전)을 돌려준다. 없으면 None."""
    exe = shutil.which(cmd[0])
    if not exe:
        return None
    try:
        out = subprocess.run([exe] + cmd[1:], capture_output=True, text=True, timeout=20,
                             encoding="utf-8", errors="replace")
        line = (out.stdout or out.stderr).strip().splitlines()
        return "있음 " + " ".join(line[0].split()[:3])[:60] if line else "있음"
    except Exception as e:
        return f"있음(버전 확인 실패: {type(e).__name__})"


def has_module(name: str) -> bool:
    return importlib.util.find_spec(name) is not None


def key_state(root: Path, name: str) -> str:
    """키 값은 읽어도 절대 출력하지 않는다. 있음 / 없음만."""
    if os.environ.get(name, "").strip():
        return "있음(환경 변수)"
    env = root / ".env"
    if env.is_file():
        try:
            for line in env.read_text(encoding="utf-8-sig").splitlines():
                k, _, v = line.partition("=")
                if k.strip() == name and v.strip().strip('"').strip("'"):
                    return "있음(.env 파일)"
        except Exception:
            pass
        return "없음(.env 파일은 있지만 값이 비었음)"
    return "없음"


def table(rows: list[list[str]], head: list[str]) -> str:
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines += ["| " + " | ".join(r) + " |" for r in rows]
    return "\n".join(lines)


def main():
    ap = argparse.ArgumentParser(description="작업 폴더 준비 + 도구 점검(설치는 하지 않음)")
    ap.add_argument("--root", default=".", help="작업 폴더. 기본: 지금 폴더")
    ap.add_argument("--no-make", action="store_true", help="폴더를 만들지 않고 점검만")
    ap.add_argument("--copy-rules", action="store_true", help="작업 규칙 견본 CLAUDE.md 를 복사(이미 있으면 건드리지 않음)")
    args = ap.parse_args()

    root = Path(args.root).expanduser().resolve()
    print(f"# 작업 폴더 점검\n\n작업 폴더: `{root}`\n")
    if not root.is_dir():
        if args.no_make:
            raise SystemExit("작업 폴더가 없습니다. --no-make 를 빼면 만듭니다.")
        root.mkdir(parents=True)
        print("(작업 폴더를 새로 만들었습니다)\n")

    # 이름에 한글 · 띄어쓰기가 있으면 일부 도구가 경로를 못 읽는 일이 있다
    if not root.name.isascii() or " " in root.name:
        print(f"> 주의: 폴더 이름 `{root.name}` 에 한글이나 띄어쓰기가 있습니다. "
              "도구가 경로를 못 읽을 수 있으니 `shorts-studio` 처럼 영어로 붙여 쓴 이름을 권합니다.\n")

    # 1) 폴더
    rows = []
    for name, what in FOLDERS:
        p = root / name
        if p.is_dir():
            state = "있음"
        elif args.no_make:
            state = "없음"
        else:
            p.mkdir(parents=True, exist_ok=True)
            state = "새로 만듦"
        rows.append([f"`{name}/`", what, state])
    print("## 폴더\n\n" + table(rows, ["폴더", "넣는 것", "상태"]) + "\n")

    # 2) 작업 규칙
    rules = root / "CLAUDE.md"
    if args.copy_rules and not rules.exists():
        shutil.copyfile(RULES, rules)
        rstate = "새로 복사함(견본) — 열어서 내 규칙에 맞게 고치세요"
    elif rules.exists():
        rstate = "있음" + (" (이미 있어서 복사하지 않음)" if args.copy_rules else "")
    else:
        rstate = "없음 — Claude 에게 작업 규칙을 만들어 달라고 하세요(견본: templates/CLAUDE.md)"
    print(f"## 작업 규칙\n\n- `CLAUDE.md`: {rstate}\n")

    # 3) 도구
    py_ok = sys.version_info >= (3, 10)
    tools = [
        ["Python", "도구 스크립트 실행 · 편집실 서버", "필수",
         ("있음 " if py_ok else "낮음(3.10 이상 필요) ") + sys.version.split()[0]],
    ]
    for exe, what, need, cmd in [
        ("ffmpeg", "영상 자르기 · 이어 붙이기 · 형식 바꾸기 · 소리 합치기", "필수", ["ffmpeg", "-version"]),
        ("ffprobe", "영상 길이 · 크기 알아보기(ffmpeg 와 같이 설치됨)", "필수", ["ffprobe", "-version"]),
        ("node", "HTML 화면 도구 · 외부 스킬 설치에 쓰임", "필수", ["node", "--version"]),
    ]:
        v = run_version(cmd)
        tools.append([exe, what, need, v if v else "없음"])
    for mod, label, what in [
        ("playwright", "playwright(파이썬)", "HTML 화면을 찍어 정지 화면 · mp4 만들기"),
        ("faster_whisper", "faster-whisper(파이썬)", "말을 낱말 시각이 붙은 글자로 받아쓰기"),
    ]:
        tools.append([label, what, "다음 차시부터", "있음" if has_module(mod) else "없음"])
    tools.append(["yt-dlp(파이썬)", "분석할 레퍼런스 영상 · 자막 받기(reference-frames 의 fetch_ref.py)", "레퍼런스 분석 때",
                  "있음" if has_module("yt_dlp") else "없음"])
    print("## 도구\n\n" + table(tools, ["도구", "하는 일", "필요", "상태"]) + "\n")

    # 4) API 키 — 값은 절대 출력하지 않는다
    print(f"## API 키\n\n- `GEMINI_API_KEY`: {key_state(root, 'GEMINI_API_KEY')} (값은 표시하지 않습니다)\n")

    missing = [r[0] for r in tools if r[3].startswith(("없음", "낮음")) and r[2] == "필수"]
    later = [r[0] for r in tools if r[3] == "없음" and r[2] != "필수"]
    print("## 다음 할 일\n")
    if missing or later:
        if missing:
            print(f"- 지금 필요한데 없는 것: {', '.join(missing)}")
        if later:
            print(f"- 나중에 필요한 것: {', '.join(later)}")
        print("- 이 스크립트는 설치하지 않습니다. Claude 에게 이렇게 부탁하세요:\n"
              "  «표에서 없는 것을 설치해 줘. 무엇을 어떻게 설치할지 먼저 표로 보여 주고 내가 허락하면 설치해 줘. "
              "관리자 권한이 필요하거나 막히면 멈추고 알려 줘.»")
        print("- 설치한 뒤에는 Claude 앱(또는 터미널)을 다시 열고 이 점검을 한 번 더 돌리세요.")
    else:
        print("- 모두 준비됐습니다.")
    return 1 if missing else 0


if __name__ == "__main__":
    sys.exit(main())
