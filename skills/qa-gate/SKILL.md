---
name: qa-gate
description: 내보내기(렌더 · 업로드) 전 마지막 점검. HTML 시안은 처음부터 끝까지 넘기며 글자 겹침 · 화면 밖 · 글 넘침 · 쇼츠 · 릴스 가림 영역에 걸린 글자 · 그림 잘림 · 웹 글꼴 못 불러옴을 찾고, mp4 는 길이 · 화면 크기 · 9:16 비율 · fps · 형식 · 소리(통합 크기 LUFS · 최고점 · 잘린 표본 · 튀는 초) · 앞뒤 검은 화면을 재고 가림 영역을 겹친 정지컷을 만든다. 문제를 시각 · 무엇 · 어디 표로 알려 준다. «렌더 전에 겹침 · 넘침 점검해 줘», «올리기 전에 이 mp4 점검해 줘», «릴스 기준으로 봐 줘» 같은 요청에 쓴다.
---

# 내보내기 전 점검

## 언제 쓰나

- HTML 시안을 mp4 로 뽑기 직전(qa_html.py)
- mp4 를 플랫폼에 올리기 직전(qa_video.py)
- «어디가 이상한지 모르겠는데 한번 봐 줘» — 기계가 먼저 좁히고, 대표 시각을 정지컷으로 본다

## 하는 일(순서)

1. **무엇을 볼지 정한다.** 시안이면 `qa_html.py`, mp4 면 `qa_video.py`. 둘 다 있으면 시안 → mp4 순서로.
2. **시안 점검.** `python scripts/qa_html.py projects/<p>/index.html [--platform reels] [--step 0.25]` → 겹침 · 화면 밖 · 글 넘침 · 가림 영역 · 그림 잘림 · 글꼴, 같은 문제가 이어진 시각은 한 줄로. 결과 `projects/<p>/qa_index.md`. 일부러 겹친 장식이면 요소에 `data-qa="ignore"` 를 붙이거나 `--ignore` 로 빼되, 무엇을 뺐는지 사람에게 말한다.
3. **대표 시각을 눈으로.** 문제마다 한 시각을 골라 stills-sheet(`stills.py <장면> <시각들> --guide`)로 찍고 열어 본다. 기계가 잡은 것이 실제 문제인지, 얼굴 · 입 가림처럼 기계가 못 잡는 것이 있는지 본다.
4. **mp4 점검.** `python scripts/qa_video.py exports/<p>.mp4 [--platform youtube|reels|tiktok] [--sheet 8]` → 길이 · 크기 · 비율 · fps · 형식 · 소리 수치 · 첫 · 마지막 화면, 가림 영역 정지컷(`<이름>_qa.png`). 결과 `exports/<이름>_qa.md`.
5. **표로 알린다.** ⚠ 항목마다 무엇이 문제인지 · 어떻게 고치면 되는지(예: 소리 −20 LUFS → sound-kit `loudnorm.py --target -14`, 자막이 가림 영역 → captions `--bottom`) 제안만 한다. **고치는 것은 사람이 고르면.**
6. 고친 뒤 같은 점검을 다시 돌려 전후를 비교해 알린다.

## 쓰는 법

> projects/○○/index.html 을 렌더하기 전에 점검해 줘. 글자 겹침, 화면 밖, 글 넘침, 쇼츠 가림 영역에 걸린 글자, 잘린 그림이 있으면 시각 · 무엇 · 어디 표로 보여 주고, 문제마다 정지 화면 한 장씩.

> exports/○○.mp4 를 올리기 전에 점검해 줘. 릴스 기준으로 길이 · 화면 크기 · 소리 크기 · 잘린 곳, 가림 영역을 겹친 정지 화면 8장.

> 점검에서 나온 ○번 문제만 고쳐 줘. 다른 곳은 건드리지 말고, 고친 뒤 다시 점검해서 전후를 알려 줘.

## 지킬 것

- **기준값은 대략값이다.** 가림 영역(`_shared/safezones.json`) · 플랫폼 길이 · 규격(`scripts/platforms.json`)은 작성 시점에 넉넉하게 잡은 값이다. 플랫폼이 자주 바꾸므로 **올리기 전에 각 플랫폼 공식 도움말 · 내 계정 미리보기로 확인**하고, 다르면 json 을 고쳐 쓴다.
- **기계가 «문제 없음»이어도 정지컷을 한 번은 눈으로 본다.** 얼굴 · 입 가림, 글자는 겹치지 않았지만 읽기 어려운 대비, 컴퓨터에 없는 글꼴 이름(대체 글꼴로 그려짐)은 못 잡는다.
- **소리는 숫자로만 확인했다고 말한다.** 마지막에는 귀로 듣는다.
- 점검은 읽기만 한다 — 시안 · 영상을 바꾸지 않는다. 고칠 때는 해당 스킬에서, 앞 판을 남기고.
- 업로드 · 게시는 사람이 한다.

## 들어 있는 파일

| 파일 | 하는 일 | 실행 |
|---|---|---|
| `scripts/qa_html.py` | render(t) 시안 배치 점검(겹침 · 화면 밖 · 글 넘침 · 가림 영역 · 그림 잘림 · 웹 글꼴). 문제 있으면 종료 코드 1 | `python scripts/qa_html.py projects/p/index.html --step 0.25` |
| `scripts/qa_video.py` | mp4 점검(길이 · 크기 · 비율 · fps · 형식 · 소리 수치 · 앞뒤 검은 화면) + 가림 영역 정지컷 | `python scripts/qa_video.py exports/p.mp4 --platform reels --sheet 8` |
| `scripts/platforms.json` | 플랫폼별 최대 길이 · 비율 · 최소 폭 · 목표 크기(대략값, 확인 필요 표시) | 쓰는 날 고쳐 쓴다 |

함께 쓰는 공용 코드(`_shared/`): `safezones.py` · `safezones.json`(가림 영역 값) · `loudcheck.py`(소리 수치) · `shoot.py`(시안 띄우기) · `ff.py`.

## 필요한 것

- Python 3.10 이상, ffmpeg(없으면 `imageio-ffmpeg`), 파이썬 패키지 `numpy` · `av` · `Pillow` · `playwright`, 크로미움(`python -m playwright install chromium`).
- **같은 skills 폴더 안에 `_shared/`(공용 코드)가 있어야 한다.** 대표 시각을 눈으로 볼 때는 stills-sheet 를 같이 쓴다.
- 설치는 Claude 에게 맡긴다: «qa-gate 에 필요한 것을 확인하고 빠진 것을 설치해 줘. 설치 전에 무엇을 설치하는지 먼저 알려 줘.»
