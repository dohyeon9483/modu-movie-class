"""들어 있는 효과 · 도구를 한눈에 — «이 저장소에 어떤 효과가 있어?»에 답하는 목록.

    python list_effects.py            # 전부(효과 부품 36 · 화면 효과 · 세로 쇼츠 효과 · 효과음)
    python list_effects.py parts      # 효과 부품 36만
    python list_effects.py screen     # 화면 효과(fx.py)만
    python list_effects.py shorts     # 세로 쇼츠 효과(captions 스킬의 shorts.py)만
    python list_effects.py sounds     # 효과음만(_shared/sfx.py)
    python list_effects.py --md       # 마크다운 표로
"""
import json
import sys
from pathlib import Path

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

# 화면 효과(가로 1920x1080 원본 위) — fx.py · overlay.html. 키 전체는 reference/spec_screen.md
SCREEN = [
    ("zoom", "화면 확대", "작은 글씨 · 대화상자를 읽히게", "box 영역으로 밀어 들어갔다 빠짐"),
    ("box", "네모", "버튼 · 입력칸 · 글자 줄 짚기", "선이 한 바퀴 그려지며 등장, label 말풍선"),
    ("underline", "밑줄", "핵심 낱말 하나", "손으로 그은 듯한 곡선"),
    ("circle", "동그라미", "사진 속 물건 · 둥근 대상", "손으로 두른 타원"),
    ("check", "체크", "여러 요소를 차례로 확인", "0.8~1.2초 간격이면 체크리스트"),
    ("spot", "스포트라이트", "한 곳만 남기고 어둡게", "문단 전체를 box 로"),
    ("hl", "형광펜", "지금 읽는 줄", "왼→오로 칠해짐"),
    ("hand", "손글씨 주석", "\"여기!\" 같은 짧은 지적 + 화살표", "night 테마에서 붓글씨"),
    ("caption", "강조자막", "요점 한 줄(25자 안팎)", "kind: title · label · list · steps · fix"),
    ("ref", "참고 카드", "출처 · 바뀔 수 있는 정보 · 원본 사진", "오른쪽 아래 카드"),
    ("subs", "말자막(하단 자막)", "말을 그대로 자막으로", "style: box · pill · card · flat, keywords 강조"),
    ("board", "분할 보드", "화면 + 지금 몇 번째 단계", "화면이 카드로 줄고 옆에 단계 목록"),
    ("hdr", "소주제 머리말", "지금 어느 부분인지", "왼쪽 위 [번호] 제목 + 진행 막대"),
    ("map", "장 지도", "영상 첫머리 목차", "전체 화면"),
    ("kinetic", "핵심 문장", "결론 한 문장(한 편에 1~3번)", "뒤 화면을 흐림"),
    ("recap", "마무리 요약", "끝 3줄 정리", "뒤 화면을 흐림"),
    ("divider", "간지", "새 주제 시작(말이 없는 틈에만)", "밀려 들어오며 '슉'"),
    ("whip", "휩 전환", "장면 바꾸기", "화면이 휙 밀려나며 모션 블러"),
    ("lower3", "이름 자막", "사람이 처음 나올 때", "왼쪽 아래"),
    ("side", "옆 패널", "사람 옆 키워드 · 대비 · 목록", "items 는 말할 때 한 줄씩"),
    ("count", "숫자 콜아웃", "숫자 하나 강조", "0부터 올라감"),
    ("odometer", "숫자 슬롯", "조회수 같은 큰 숫자", "자릿수가 굴러 올라감"),
    ("chart", "막대 그래프", "비교(실제 자료가 아니면 example:true)", "전체 화면, 뒤 흐림"),
    ("keyword", "낱말 뜻풀이", "낯선 낱말 설명", "타이핑 + 손글씨 띠"),
    ("tags", "흩뿌린 태그", "말하는 수만큼 팝", "사람을 피해 좌우에"),
    ("pip", "사람 창", "전체 화면 카드 위에 사람을 작게", "원형 · 둥근 사각"),
    ("reframe", "리프레임", "사람을 한쪽으로, 반대쪽은 글", "카메라가 키우며 밀기"),
    ("broll", "B-roll 끼우기", "말은 계속, 화면만 다른 영상 · 사진", "허락받은 파일만, credit 표기"),
    ("title · doc · contrast · cards · road · toc", "그래픽 카드", "시작 카드 · 문서 · 대비 · 아이콘 카드 · 로드맵 · 목차", "전체 화면"),
    ("def · ktext · feature · goals · quiz · summary · nametag · crumb · badge", "이러닝 효과", "정의 · 스티커 문장 · 학습목표 · 퀴즈 · 정리", "theme: elearn"),
]
# 세로 쇼츠(captions/scripts/shorts/shorts.py) — 구간(segment)마다
SHORTS = [
    ("layout: speaker", "사람 아래 · 제목 위", "말하는 영상 기본", ""),
    ("layout: split", "위 그래픽 · 아래 사람", "목록 · 문서를 함께 보여 줄 때", "split_y"),
    ("layout: board", "그래픽 + 원형 사람 창", "사람보다 내용이 중요할 때", "pip"),
    ("titles", "위 제목", "구간의 한 줄 요약", "chip · html(<mark> 강조) · speed(속도선)"),
    ("말자막(기본)", "흰 카드 + 지금 낱말 형광펜", "차분한 쇼츠", "words.json 낱말 시각"),
    ("cap_mode: box", "흰 글자 + 지금 낱말 초록 상자(튕김)", "통통 튀는 쇼츠", "style: cc"),
    ("cap_mode: karaoke", "말한 낱말까지 노랗게", "노래방식", "style: cc"),
    ("fx: emoji · chip · stamp · label", "이모지 · 스티커 · ✕ 도장 · 라벨", "반응 · 판정", "style: cc 와 함께"),
    ("fx: search · glitch_text · big · arrow", "검색창 · 글리치 글자 · 폭발 큰 글자 · 손글씨 화살표", "검색 장면 · 반전 · 강조", ""),
    ("fx: list · odo · subscribe", "말할 때 쌓이는 목록 · 숫자 굴리기 · 구독 버튼", "순서 · 숫자 · 마무리", ""),
    ("fx: kit", "효과 부품 36 중 하나를 그대로", "갤러리에서 고른 부품", "fx: <부품 id>, p: {…}, dy"),
    ("cam", "펀치인(cut) · 천천히 밀기(push)", "강조 순간", "focus = 얼굴 좌표"),
    ("shake · post(glitch · flash)", "흔들림 · 화면 전체 글리치 · 흰 번쩍", "반전에 한 번만", ""),
    ("cta", "끝 안내 띠", "마지막 행동 안내", ""),
    ("graphic: doc · chart", "문서 카드(금액 흐림) · 막대 그래프(예시 표시)", "증거 화면", ""),
    ("sfx · music", "효과음(사전 이름 전부) · 배경음악 깔개", "", "music: {src, lufs −32}"),
]


def parts():
    s = (SHARED / "kit" / "catalog.js").read_text(encoding="utf-8")
    return json.loads(s[s.index("["):s.rindex("]") + 1])


def sounds():
    from sfx import SOUNDS, LOUD, EFFECT_SFX
    rows = []
    for nm in SOUNDS + LOUD:
        kinds = [k for k, v in EFFECT_SFX.items() if v[0] == nm]
        rows.append((nm, "큰 소리" if nm in LOUD else "미니멀", ", ".join(kinds)))
    return rows


def main():
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    md = "--md" in sys.argv
    want = set(args) or {"parts", "screen", "shorts", "sounds"}
    if "parts" in want:
        P = parts()
        print(f"\n## 효과 부품 {len(P)}가지 (세로 1080×1920 · _shared/kit/fx.js — 갤러리 screen-effects/gallery/index.html)\n")
        if md:
            print("| # | 이름 | 무엇 | 어떤 순간에 어울리나 | id |\n|---|---|---|---|---|")
        for c in P:
            what = c["what"].replace("*", "")
            print(f"| {c['no']} | {c['name']} | {what} | {c['when']} | `{c['id']}` |" if md else f"{c['no']:>2}. {c['name']:<12} [{c['id']}]  {what}  — {c['when']}")
    if "screen" in want:
        print(f"\n## 화면 효과 {len(SCREEN)}묶음 (가로 1920×1080 원본 위 · screen-effects/scripts/fx.py)\n")
        if md:
            print("| 이름(type) | 무엇 | 어떤 순간에 | 메모 |\n|---|---|---|---|")
        for t, n, w, m in SCREEN:
            print(f"| `{t}` | {n} | {w} | {m} |" if md else f"- {t:<12} {n} — {w}  ({m})")
    if "shorts" in want:
        print(f"\n## 세로 쇼츠 효과 (captions/scripts/shorts/shorts.py spec 의 구간 값)\n")
        if md:
            print("| 값 | 무엇 | 어떤 순간에 | 메모 |\n|---|---|---|---|")
        for t, n, w, m in SHORTS:
            print(f"| `{t}` | {n} | {w} | {m} |" if md else f"- {t:<22} {n} — {w}  {m}")
    if "sounds" in want:
        S = sounds()
        print(f"\n## 효과음 {len(S)}가지 (_shared/sfx.py — 전부 코드로 합성)\n")
        for nm, kind, k in S:
            print(f"| `{nm}` | {kind} | {k} |" if md else f"- {nm:<11} {kind:<5} {('← ' + k) if k else ''}")


if __name__ == "__main__":
    main()
