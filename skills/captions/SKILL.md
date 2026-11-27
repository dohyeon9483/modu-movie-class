---
name: captions
description: 영상에 하단 자막을 넣는다 — 받아쓰기에서 자막 표(시각 · 자막 · 강조어 · 원문)를 먼저 만들어 읽고 고친 뒤, 쇼츠 · 릴스의 가림 영역 위에 읽히는 크기로 얹고, 정지컷으로 확인하고, 확정 뒤 mp4 로 입히거나 SRT · VTT 로 내보낸다. 외국어 영상이면 번역 자막(원문 칸 + 번역 칸)으로 만든다. «하단 자막 넣으려고 해, 자막 표부터 보여 줘», «자막이 바뀌는 순간마다 정지 화면에 가림 영역 겹쳐서 보여 줘», «자막 스타일을 반투명 띠로 바꿔 본 판», «SRT 로 내보내 줘» 같은 요청에 쓴다. 낱말마다 형광펜이 따라가는 세로 쇼츠 말자막(shorts.py)도 들어 있다.
---

# 하단 자막

## 언제 쓰나

- 말하는 영상 · 자른 쇼츠에 한국어 자막이나 번역 자막을 넣을 때
- 자막 위치 · 크기 · 스타일을 바꿔 보며 고를 때(흰 글자 + 테두리 · 반투명 띠 · 강조어만 색 · 강조어 튕김)
- 유튜브 · 편집 프로그램에 올릴 SRT · VTT 가 필요할 때
- 가로 영상 구간을 골라 세로로 다시 짜면서 **지금 말하는 낱말을 강조하는 말자막**을 넣을 때(`scripts/shorts/shorts.py`)

읽히는 자막의 조건 다섯 가지(시작값 — 영상에 맞게 바꾼다): **한 줄 14자 안팎 · 최대 두 줄**, 휴대폰에서 읽히는 **크기**, 가림 영역보다 위이고 얼굴 · 입을 가리지 않는 **위치**, 어떤 배경에서도 떠 보이는 **대비**(테두리 · 띠), 한 번 읽을 만큼 **머무는 시간**.

## 하는 일(순서)

1. **프로젝트 정리.** 앞 단계 프로젝트를 고치지 않도록 복사본(예: `projects/speech-caption`)에서 작업할지 묻고, 복사한다. 원래 프로젝트는 그대로 둔다.
2. **자막 표 먼저.** `scripts/make_captions.py <words.json> [--edl <talk-cut 의 edl.json>] --video <자막을 얹을 영상> --out projects/<p>` → `captions.md` · `captions.json`. `--edl` 을 주면 자른 시안의 시각으로 옮기고 잘린 말은 뺀다.
   - 외국어면 «자막» 칸이 비어 있다 — Claude 가 번역을 채운다. **뜻은 줄여도 없는 말을 더하지 않는다.** 원고 전문과 다르게 말한 곳은 «메모»에 «원고와 다름»(자막은 실제로 한 말을 따른다).
   - 쉼표 · 문장 끝 같은 말의 마디에서 끊고, 뜻 덩어리 중간에서 끊지 않는다. 줄을 직접 나눌 때는 « / ».
   - 강조어는 줄마다 0~1개, 전체에서 많지 않게 제안만 한다.
   - **아직 화면에 넣지 않는다.**
3. **표를 고치고 점검.** 사람 말대로 `captions.md` 를 고친 뒤 `scripts/captions_tool.py md2json projects/<p>/captions.md` → `captions_tool.py check projects/<p>/captions.json`(줄 길이 · 줄 수 · 머무는 시간 · 1초에 읽는 글자 수 · 강조어).
4. **정지컷으로 위치 확인.** `scripts/burn_captions.py projects/<p>/captions.json --stills projects/<p>/stills.png [--style …]` — 자막이 바뀔 때마다 한 장, 가림 영역을 반투명 빨강으로 겹친다. 가림 영역 · 화면 폭에 걸리는 자막은 번호를 알려 준다. 얼굴 · 입을 가리는지는 정지컷을 **직접 열어 보고** 말한다. 정한 글자 크기(px)와 위치를 알린다.
5. **편집실 시안.** `burn_captions.py ... --html projects/<p>/index.html`(자른 시안 위면 `--video raw/원본 --edl projects/<앞 프로젝트>/edl.json --mode blur`). 편집실(studio)로 열어 보여 준다. 소리를 끄고 한 번, 켜고 한 번 보자고 권한다.
6. **스타일 바꿔 보기.** «○○ 스타일 판»은 지금 판을 `index_스타일전.html` 처럼 남기고 `--style band|color|pop`, `--size`, `--emph-color`, `--bottom` 을 바꿔 같은 장면 세 곳을 전후로 나란히 보여 준다. 렌더하지 않는다.
7. **코멘트대로 고치기.** `comments.json` 을 읽고 고친다. 고친 자막은 `captions.md` 에도 반영하고, 고친 장면을 전후 정지컷으로 보여 준다.
8. **확정 뒤에만 입히기.** «확정»이면 `burn_captions.py ... --out exports/<이름>.mp4` 한 번. 전체 길이와 자막 개수를 알린다. 올릴 곳이 자막 파일을 받으면 `captions_tool.py srt` 로 SRT · VTT 도(원문은 `--field src`).

## 쓰는 법

> speech-caption 에 넣을 하단 자막을 만들려고 해. 화면에 넣기 전에 자막 표부터 보여 줘. 영어 연설이니 자막은 한국어 번역으로, 뜻은 줄여도 없는 말은 더하지 마. 컷을 반영한 시안 시각으로 맞추고, 한 줄 14자 안팎 최대 두 줄, 줄마다 강조어 0~1개. 칸: 번호 · 시작 · 끝 · 자막 · 강조어 · 원문. 아직 화면에 넣지 마.

> captions.md 의 ○번 자막을 «○○»로 바꿔 줘. ○번과 ○번은 한 자막으로 합쳐 줘. 아직 화면에 넣지 마.

> 자막이 바뀌는 순간마다 정지 화면을 찍어서 한 장에 모아 줘. 쇼츠 · 릴스 아래 가림 영역을 반투명으로 겹쳐서. projects/speech-caption/stills.png 로.

> 자막 스타일을 «반투명 띠»로 바꿔 본 판을 만들어 줘. 지금 판은 index_스타일전.html 로 남기고, 같은 장면 세 곳을 바꾸기 전 · 후로 나란히 보여 줘. 렌더는 하지 마.

## 지킬 것

- **표 먼저, 화면은 그다음, mp4 는 확정 뒤.** 확인은 정지컷 · 편집실 시안으로.
- **번역은 지어내지 않는다.** 숫자 · 이름 · 인용은 원문에 있는 그대로. 받아쓰기가 의심스러운 곳은 «확인 필요»로 두고 사람이 들어 본다.
- **가림 영역 값은 대략값**이다(`_shared/safezones.json`). 플랫폼 화면이 바뀌므로 쓰는 날 공식 안내나 내 계정 미리보기로 확인한다.
- **글꼴 파일은 저장소에 없다.** 기본 Pretendard 는 인터넷(CDN)에서 받는다(라이선스 SIL OFL — 배포처 github.com/orioncactus/pretendard 에서 확인). 다른 글꼴(예: G마켓 산스 — 공식 배포 페이지에서 받고 이용 조건 확인)을 쓰려면 사람이 받은 파일을 `assets/fonts/` 에 두고 `--font-file`, 출처 · 이용 조건은 `assets/출처.md` 에.
- 원래 프로젝트 · 앞 판은 덮어쓰지 않는다(`index.html` 은 자동으로 `_v1` 로 남는다).

## 들어 있는 파일

| 파일 | 하는 일 | 실행 |
|---|---|---|
| `scripts/make_captions.py` | 받아쓰기 → 자막 표 `captions.json` · `captions.md`(번역이면 자막 칸 비움) | `python make_captions.py projects/p/영상.words.json --edl projects/p/edl.json --video exports/p.mp4 --out projects/p` |
| `scripts/captions_tool.py` | 표 ↔ json(`md2json` · `json2md`), 점검(`check`), 내보내기(`srt` → .srt · .vtt) | `python captions_tool.py check projects/p/captions.json` |
| `scripts/burn_captions.py` | 정지컷 시트(`--stills`) · 편집실 시안(`--html`) · 확정본(`--out`). 스타일 `outline`(기본) · `band` · `color` · `pop` | `python burn_captions.py projects/p/captions.json --stills projects/p/stills.png` |
| `templates/caption_page.html` | 자막 모양 하나로 시안과 mp4 를 같이 그리는 틀(render(t) · DURATION · READY · AUDIO) | — |
| `scripts/shorts/shorts.py` · `shorts_overlay.html` | 세로 쇼츠 렌더러 — 가로 영상 구간을 골라 순서를 바꾸고, 지금 낱말 강조 말자막(기본 · `box` · `karaoke`) · 제목 · 효과 부품까지 | `python shorts/shorts.py ../examples/shorts_demo.json --preview --out exports/demo.mp4` → 확정 뒤 `--preview` 빼고 |
| `reference/spec_shorts.md` | shorts.py spec 의 키 전체 · 레이아웃 규칙 | — |
| `examples/shorts_demo.json` | 견본 spec(시험 재료: `python ../_shared/make_sample.py`) | — |

실행 예의 `python <파일>` 은 이 스킬 `scripts/` 폴더 안의 파일이다. 작업 폴더(예: shorts-studio)에서 실행할 때는 스킬 폴더 경로를 앞에 붙인다.

## 필요한 것

- Python 3.10 이상, ffmpeg(없으면 `imageio-ffmpeg`), 파이썬 패키지 `numpy` · `opencv-python-headless` · `av` · `Pillow` · `playwright`, 크로미움(`python -m playwright install chromium`).
- 인터넷 — 글꼴을 CDN 에서 받는다.
- **같은 skills 폴더 안에 `_shared/`(공용 코드: ffmpeg 찾기 · 가림 영역 · 효과음 · 효과 부품)가 있어야 한다.** 받아쓰기(words.json)는 talk-cut 스킬이 만든다.
- 설치는 Claude 에게 맡긴다: «captions 에 필요한 것을 확인하고 빠진 것을 설치해 줘. 설치 전에 무엇을 설치하는지 먼저 알려 줘.»
