---
name: html-render
description: render(t) 방식 HTML 시안(window.render(t) · DURATION · READY)을 프레임마다 찍어 mp4 로 뽑고, 소리 파일(window.AUDIO 또는 지정한 wav · m4a)을 영상 길이에 맞춰 붙인다. NVIDIA GPU · 맥이면 빠른 인코더를, 없으면 CPU(libx264)를 자동으로 고른다. **사람이 «확정»한 뒤에만** 원래 크기로 한 번 뽑고, 그 전에는 저화질 · 짧은 구간 확인용만 만든다. «확정, exports/○○.mp4 로 렌더해 줘», «고친 구간만 저화질로 뽑아 줘», «소리 넣어서 mp4 로» 같은 요청에 쓴다.
---

# HTML 시안 → mp4

## 언제 쓰나

- 편집실에서 보던 HTML 시안(그래픽 쇼츠 · 랭킹 · 3D · 회사 소개 등)을 확정해서 올릴 mp4 가 필요할 때
- 확정 전에 움직임을 영상으로 한 번 보고 싶을 때(저화질 · 바뀐 구간만)

## 하는 일(순서)

1. **확정인지 확인한다.** 사람이 «확정» · «렌더해 줘»라고 했는지 본다. 아니면 정지컷(stills-sheet)이나 편집실 재생으로 충분한지 먼저 묻는다. 확인용이 필요하면 `--scale 0.5 --fps 15` 나 `--from --to` 로 짧게.
2. **시안 점검.** 장면에 `window.render(t)` · `window.DURATION` · `window.READY` 가 있는지, 소리를 붙일 거면 `window.AUDIO`(장면 파일 기준 상대 경로)나 소리 파일이 있는지 본다. 렌더 전에 qa-gate 의 `qa_html.py` 로 겹침 · 넘침을 한 번 걸러 두면 좋다.
3. **뽑는다.** `python scripts/render_html.py projects/<p>/index.html --out exports/<이름>.mp4` (가로면 `--size 1920x1080`, 소리를 바꾸려면 `--audio`, 소리를 빼려면 `--no-audio`). 진행 상황(몇 초까지 · 얼마나 걸렸는지)을 알린다.
4. **결과를 확인한다.** 길이 · 프레임 수 · 인코더 · 소리 유무를 알리고, qa-gate 의 `qa_video.py` 로 길이 · 크기 · 소리 수치를 본다. 정지컷 몇 장(stills-sheet)으로 렌더 결과가 시안과 같은지 본다.
5. **원래 프로젝트 · 지난 결과는 그대로 둔다.** 같은 이름이 있으면 새 이름(`_v2`)으로.

## 쓰는 법

> 지금 판으로 확정할게. 소리를 넣어서 exports/whatif-3d.mp4 로 한 번만 렌더해 줘. 다 되면 길이와 걸린 시간을 알려 줘.

> 고친 6초부터 9초까지만 절반 크기로 뽑아서 움직임을 확인하고 싶어. 전체 렌더는 하지 마.

> 렌더가 지금 어디까지 됐는지, 얼마나 남았는지 알려 줘.

## 지킬 것

- **렌더는 확정 뒤에만.** 확정 전에는 정지컷 · 저화질 · 짧은 구간. 전체 렌더는 시간이 걸린다(CPU 로 영상 1초에 몇 초 안팎 — 장면이 무거우면 더).
- **소리는 숫자로 확인했다고 말한다**(귀로 듣지 않았으면). 소리 크기 맞추기는 sound-kit 의 `loudnorm.py`.
- 장면 안에 `<video>` 를 넣은 시안은 프레임마다 영상을 옮기느라 느리다. 말하는 영상 위에 자막 · 효과를 입히는 mp4 는 captions(`burn_captions.py`) · screen-effects(`fx.py`) · talk-cut(`apply_cuts.py`)가 더 빠르고 정확하다.
- 돈이 드는 생성(이미지 · 음성 · 영상 API)은 이 스킬이 하지 않는다. 시안에 생성 재료가 필요하면 그 스킬에서 비용을 먼저 묻는다.
- 원본 · 앞 판은 덮어쓰지 않는다. 업로드 · 게시는 사람이 한다.

## 들어 있는 파일

| 파일 | 하는 일 | 실행 |
|---|---|---|
| `scripts/render_html.py` | HTML 장면 → mp4. `--size` · `--fps` · `--from/--to` · `--scale` · `--audio`(없으면 window.AUDIO) · `--query` · `--root` · `--gpu`(3D 장면) | `python scripts/render_html.py projects/p/index.html --scale 0.5 --fps 15` (확인용) · `--out exports/p.mp4` (확정) |

장면의 약속(stills-sheet · qa-gate · 편집실과 같다):
- `window.render(t)` — t 초의 화면을 그린다. 같은 t 면 언제 불러도 같은 화면(앞 프레임에서 계산한 값에 기대지 않기). Promise 를 돌려줘도 된다.
- `window.READY = true` — 글꼴 · 그림 준비가 끝났을 때. 한글 웹 글꼴은 쓰는 글자를 미리 불러 둔다(`document.fonts.load('900 72px Pretendard', 쓰는글자)`).
- `window.DURATION` — 길이(초). `window.AUDIO` — (선택) 붙일 소리 파일, 장면 파일 기준 상대 경로.
확인용으로 뽑은 파일 이름에는 기본으로 `_check` 가 붙는다. 인코더를 강제로 바꾸려면 환경 변수 `KIT_ENCODER=libx264`.

## 필요한 것

- Python 3.10 이상, ffmpeg(없으면 `imageio-ffmpeg`), 파이썬 패키지 `playwright`, 크로미움(`python -m playwright install chromium`).
- 인터넷 — 장면이 글꼴 · 라이브러리를 CDN 에서 받으면.
- **같은 skills 폴더 안에 `_shared/`(공용 코드: shoot.py · ff.py)가 있어야 한다.**
- 설치는 Claude 에게 맡긴다: «html-render 에 필요한 것을 확인하고 빠진 것을 설치해 줘. 설치 전에 무엇을 설치하는지 먼저 알려 줘.»
