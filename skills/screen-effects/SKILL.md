---
name: screen-effects
description: 말하는 영상 · 화면 녹화 위에 화면 효과를 얹는다 — 확대 · 네모 · 밑줄 · 동그라미 · 체크 · 스포트라이트 · 형광펜 · 숫자 카드 · 핵심 문장 · 참고 카드 등 화면 효과 30묶음(가로 1920×1080 원본용)과 세로 1080×1920 효과 부품 36가지(갤러리로 바로 보기). 효과를 먼저 고르지 않고 «그 순간에 하는 말»에 맞는 효과를 표로 제안한 뒤, 정지컷으로 확인하고, 확정 뒤에 mp4 로 입힌다. «효과 넣을 만한 순간을 표로 골라 줘», «○초에 이 버튼에 네모 쳐 줘», «들어 있는 효과 목록 보여 줘», «효과 갤러리 열어 줘» 같은 요청에 쓴다.
---

# 화면 효과

## 언제 쓰나

- 말하는 내용에 맞춰 화면에 표시를 얹고 싶을 때(숫자를 말할 때 숫자 카드, 여러 가지를 꼽을 때 체크리스트 …)
- 화면 녹화에서 작은 글씨 · 버튼을 짚을 때(확대 · 네모 · 밑줄 · 스포트라이트)
- 세로 쇼츠 · HTML 시안에 넣을 효과 부품을 눈으로 보고 고를 때(갤러리)

## 하는 일(순서)

1. **프로젝트 정리.** 앞 프로젝트를 고치지 않도록 복사본(예: `projects/talk-effects`)에서 할지 묻고 복사한다.
2. **순간 고르기(효과보다 말 먼저).** 받아쓰기 · 자막을 읽고 효과를 넣을 만한 순간을 4~6개 표로: 시각(초) · 그때 하는 말 · 어울리는 효과 · 고른 이유. 한 순간에 하나씩, 말하는 내용에 맞는 것만. 아래 «말 → 효과» 표와 `reference/effects.md` 를 근거로. **아직 넣지 않는다.** 사람이 두세 개를 고른다.
3. **목록 보여 주기.** 사람이 원하면 `python scripts/list_effects.py`(전부) · `parts` · `screen` · `--md` 로 이름 · 한 줄 설명 · 어울리는 순간 표를 보여 준다. 눈으로 보려면 `gallery/index.html`(브라우저로 열면 재생 · 목록, 하나만 `?only=count_up`).
4. **얹기 — 영상 종류에 따라.**
   - 가로 1920×1080 화면 녹화 · 촬영본: spec(JSON 한 장)에 효과를 적고 `scripts/fx.py <spec> --from <초> --to <초> --out projects/<p>/check.mp4` 로 **그 구간만** 확인용으로 뽑는다. 키는 `reference/spec_screen.md`, 견본은 `examples/screen_demo.json`. 좌표는 정지컷을 보고 잡거나(stills-sheet) Windows 면 `scripts/ocr.py <영상> <초> "글자"`.
   - 세로 쇼츠(가로 원본에서 다시 짜는 것): captions 스킬의 `shorts.py` spec 구간에 `{"type": "kit", "fx": "<부품 id>", "p": {…}}`.
   - HTML 시안(render(t) 방식): `_shared/kit/` 의 `tokens.css` · `fx.css` · `core.js` · `fx.js` 를 불러와 `fxMount` · `fxTick`(사용법은 `reference/spec_screen.md` 2절, 견본은 `gallery/index.html`).
   - 효과 안의 글은 **그 순간에 하는 말에서** 가져온다. 자막 · 얼굴과 겹치지 않게. 다른 구간은 건드리지 않는다.
5. **정지컷으로 확인.** 효과가 들어간 시각마다 한 장씩(stills-sheet), 등장 · 퇴장은 0.3초 간격으로 촘촘히. 겹친 곳 · 잘린 곳 · 안 읽히는 글자를 표로 알린다.
6. **코멘트대로 고치기.** `comments.json` 을 읽고 spec 만 고친다. 고치기 전 spec 은 `_v1` 로 남기고, 고친 장면을 전후 정지컷으로.
7. **확정 뒤에만 전체 렌더.** «확정»이면 `--from/--to` 없이 `scripts/fx.py <spec> --out exports/<이름>.mp4` 한 번. 원래 프로젝트 · 지난 결과 파일은 그대로 둔다. 길이를 알린다.

## 말 → 효과(시작점)

| 이런 말을 할 때 | 어울리는 효과 | 어디에 |
|---|---|---|
| 숫자 · 비율 · 금액 · 기간 | 숫자 콜아웃 `count` · 숫자 슬롯 `odometer` / 부품 `count_up` · `big_number` | fx.py / 부품 |
| «첫째, 둘째»처럼 차례로 꼽기 | 체크 `check` · 마무리 요약 `recap` / 부품 `stack_list` · `toggles` | fx.py / 부품 |
| 순서 · 단계 · 연도 | 소주제 머리말 `hdr` · 장 지도 `map` / 부품 `step_dots` | fx.py / 부품 |
| 화면 속 글자 · 버튼을 가리킴 | 네모 `box` · 밑줄 `underline` · 형광펜 `hl` · 확대 `zoom` | fx.py |
| 한 곳만 보게 하고 싶음 | 스포트라이트 `spot` | fx.py |
| 결론 · 핵심 문장 | 핵심 문장 `kinetic` · 강조자막 `caption` / 부품 `design_cap` · `kw_pop` | fx.py / 부품 |
| 질문을 던지거나 화제를 바꿈 | 간지 `divider`(말 없는 틈에만) / 부품 `giant_head` · `quiz` | fx.py / 부품 |
| «A 와 B» 견주기 | 막대 `chart`(실제 자료가 아니면 `example: true`) / 부품 `ab_compare` · `wipe` | fx.py / 부품 |
| 흔한 오해 바로잡기 | 부품 `swap` · `scribble` | 부품 |
| 출처 · 바뀔 수 있는 정보 | 참고 카드 `ref` | fx.py |

전체 표(효과 부품 36 · 화면 효과 30묶음, 무엇 · 어떤 순간에): `reference/effects.md`.

## 쓰는 법

> talk-effects 영상의 받아쓰기와 자막을 읽고, 화면 효과를 넣을 만한 순간을 4~6개 골라서 표로 보여 줘. 칸은 시각(초), 그때 하는 말, 어울리는 효과, 고른 이유. 효과는 말하는 내용에 맞는 것만, 한 순간에 하나씩. 아직 넣지는 마.

> 이 저장소에 들어 있는 효과 목록을 보여 줘. 효과 이름, 한 줄 설명, 어떤 말을 할 때 어울리는지를 표로. 아직 적용하지는 마.

> talk-effects 의 ○초부터 ○초 구간에 «○○» 효과 하나만 넣어 줘. 그 구간에서 하는 말은 «○○»야. 하단 자막과 겹치지 않게 하고, 다른 구간은 건드리지 마. 렌더는 아직 하지 마.

> ○초 장면의 ○○ 효과가 ○○하게 보여. ○○하게 바꿔 줘. 다른 장면은 그대로 두고, 고치기 전과 후의 정지 화면을 나란히 보여 줘.

## 지킬 것

- **효과는 덜어 낸다.** 1분에 3~4개, 같은 순간 2개 이하. 강한 효과(글리치 · 번쩍 · 두둥)는 한 편에 한 번.
- **말에 붙인다.** 그 말을 할 때 뜨고, 말이 넘어가면 사라진다. 시각은 받아쓰기의 낱말 시각에서 잡는다. 화면이 바뀌면(스크롤 · 창 전환) 화면에 붙은 표시는 자동으로 끝난다(`scene_guard`).
- **지어내지 않는다.** 숫자 · 그래프 · 후기는 원본과 자료에 있는 것만. 없으면 화면에 «예시»(`example: true`).
- **사진 · 영상 끼우기(`broll`)는 사용 허락이 분명한 파일만**, 출처를 `credit` 과 `assets/출처.md` 에. 남의 영상 캡처 · 로고는 쓰지 않는다.
- **확정 전에는 구간 · 정지컷까지.** 전체 렌더는 CPU 로 영상 길이의 몇 배가 걸릴 수 있다(시험: 3.5초 구간에 약 25초).
- 남이 만든 효과 스킬을 같이 쓸 때는 설치 전에 README 를 읽고 무엇을 설치 · 실행하는지 먼저 사람에게 알린다.

## 들어 있는 파일

| 파일 | 하는 일 | 실행 |
|---|---|---|
| `scripts/fx.py` · `scripts/overlay.html` | 화면 효과 렌더러(가로 1920×1080 원본만). 확대는 OpenCV, 표시는 HTML 을 찍어 합성. `"sfx_lib": true` 면 효과마다 짝 효과음 | `python scripts/fx.py examples/screen_demo.json --from 0 --to 3.5 --out exports/check.mp4` |
| `scripts/list_effects.py` | 효과 · 효과음 목록(`parts` · `screen` · `shorts` · `sounds`, `--md` 표) | `python scripts/list_effects.py parts --md` |
| `scripts/ocr.py` | (Windows) 화면 글자 위치 → 효과 좌표 `[x, y, w, h]` | `python scripts/ocr.py raw/녹화.mp4 7 "내보내기"` |
| `gallery/index.html` | 효과 부품 36 갤러리(render(t) 약속). 브라우저로 열기 · `?only=<id>` · `?ids=a,b` · `?label=0` · `?media=<그림 폴더/>` | stills-sheet · html-render 로 찍기 |
| `examples/screen_demo.json` | 화면 효과 견본 spec | 시험 재료 먼저: `python ../_shared/make_sample.py` |
| `reference/spec_screen.md` | spec 키 전체 · 효과 부품을 내 HTML 에 쓰는 법 · render(t) 약속 | — |
| `reference/effects.md` | «어느 순간에 어울리나» 전체 표 | — |

효과 부품 자체(`fx.js` · `fx.css` · `core.js` · `tokens.css` · `catalog.js`)는 captions 의 쇼츠 렌더러도 같이 쓰므로 `_shared/kit/` 에 있다. 색 · 글꼴은 `_shared/kit/tokens.css` 한 곳에서 바꾼다(`--k-acc` 강조색 · `--k-font` 글꼴).
`spec` 의 상대 경로는 spec 파일 위치 기준이다 — 견본을 내 프로젝트로 복사하면 경로를 고친다.

## 필요한 것

- Python 3.10 이상, ffmpeg(없으면 `imageio-ffmpeg`), 파이썬 패키지 `numpy` · `opencv-python-headless` · `av` · `Pillow` · `playwright`, 크로미움(`python -m playwright install chromium`).
- 인터넷 — 글꼴을 CDN 에서 받는다(Pretendard · Noto Sans KR · East Sea Dokdo · Noto Color Emoji 는 SIL OFL, G마켓 산스는 무료 배포 글꼴 — 쓰기 전에 각 공식 배포처에서 이용 조건을 확인한다. 글꼴 파일은 저장소에 없다).
- (선택, Windows) `ocr.py` 용 `winrt` 패키지들과 Windows 한국어 OCR 언어 팩.
- **같은 skills 폴더 안에 `_shared/`(공용 코드)가 있어야 한다.** 정지컷 확인은 stills-sheet, mp4 는 html-render · 이 스킬의 fx.py.
- 설치는 Claude 에게 맡긴다: «screen-effects 에 필요한 것을 확인하고 빠진 것을 설치해 줘. 설치 전에 무엇을 설치하는지 먼저 알려 줘.»
