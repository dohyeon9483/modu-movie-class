---
name: talk-cut
description: 말하는 영상(강연 · 인터뷰 · 촬영본)을 받아쓰기해서 군말 · 반복 · 무음 · 곁가지를 찾아 컷 목록 표로 보여 주고, 사람이 정한 대로 시안(HTML) → 확정 뒤 mp4 로 자른 다음, 다시 받아써서 잘린 말이 없는지 확인한다. 영어 등 외국어 영상이면 받아쓰기와 컷 목록에 번역 칸을 둔다. «이 영상 받아쓰기 해 줘», «자를 곳을 컷 목록 표로 보여 줘, 아직 자르지 마», «컷 목록대로 시안 만들어 줘», «다시 받아써서 잘린 말 있는지 봐 줘» 같은 요청에 쓴다.
---

# 말하는 영상 컷 편집

## 언제 쓰나

- 긴 말하는 영상을 쇼츠 길이(30~60초 안팎)로 줄일 때
- 군말(음 · 어), 같은 말 두 번, 긴 쉼을 덜어 낼 때
- 자른 뒤 문장이 중간에 끊기지 않았는지 확인할 때

찾는 것은 Claude 가, **자를지는 사람이 정한다.** 그래서 이 스킬은 표를 먼저 내고, 판단을 받은 뒤에만 자른다.

## 하는 일(순서)

1. **작업 폴더 확인.** `raw/`(원본, 읽기만) · `projects/<프로젝트>/` · `exports/` 가 있는지 본다. 없으면 만들자고 제안한다. 받은 영상이면 `raw/출처.md` 에 제목 · 받은 주소 · 이용 조건이 적혀 있는지 확인하고, 없으면 사람에게 적자고 한다(이용 조건은 그 페이지에 적힌 그대로).
2. **받아쓰기.** `scripts/transcribe.py <영상> --out projects/<p>` (외국어면 `--lang en` 등). 영상 길이와 걸린 시간을 알린다. 18분 영상이면 CPU 로 십수 분 걸릴 수 있다고 미리 말한다.
3. **읽는 표 만들기.** `scripts/transcript_md.py <words.json>` → `transcript.md`(문장 표 · 낱말 시각 · 내용 묶음 표). 외국어면 Claude 가 번역 칸을 채운다 — 뜻은 줄여도 없는 말을 더하지 않는다. 원고 전문이 있으면 같이 보되, **기준은 받아쓰기(실제로 한 말)**.
4. **쓸 구간 후보(긴 영상일 때).** 내용 묶음 표의 요약 칸을 채우고, 목표 길이로 줄일 구간 후보 두세 개를 `segments.md` 로(시작 · 끝 · 어떤 이야기 · 고른 이유). 사람이 들어 보고 고른다. 여기서 자르지 않는다.
5. **컷 목록 표.** `scripts/find_cuts.py <영상> <words.json> --from <구간 시작> --to <구간 끝> --out projects/<p>` → `cut_list.md` · `cut_list.json`. 기계가 찾는 것은 무음(소리 크기로도 확인) · 군말 · 반복. **곁가지는 Claude 가 받아쓰기를 읽고** `scripts/cutlist.py add <cut_list.json> <시작> <끝> 곁가지 "이유"` 로 «판단 필요» 줄을 더한다. 외국어면 번역 칸을 채운다. 표 아래 «표대로 자르면 몇 초»를 알린다. **아직 자르지 않는다.**
6. **사람 판단 반영.** «○번은 남겨 / ○번은 빼»를 `scripts/cutlist.py set <cut_list.json> <번호> 남김|자름` 으로. 바꿀 때마다 남는 길이를 알린다. 목표 길이와 멀면 더 빼거나 남길 후보만 제안한다.
7. **시안.** `scripts/apply_cuts.py <cut_list.json> --html [--vertical blur|crop --cx <x>]` → `projects/<p>/index.html`(원본을 건너뛰며 보여 주는 render(t) 시안) + `preview_audio.m4a` + `edl.json`. 편집실(studio 스킬)로 열어 보여 준다. «판단 필요»가 남아 있으면 이 단계에서 멈춘다 — 사람에게 묻는다.
8. **다시 받아써서 확인.** 확인용으로 `--mp4 projects/<p>/check.mp4`(또는 확정본)를 만들어 `transcribe.py` 로 다시 받아쓰고, `scripts/check_cuts.py <edl.json> <다시 받아쓴 words.json>` 으로 빠지거나 잘린 말 · 이음매에 걸친 낱말을 표로 보여 준다. 없으면 없다고 말한다.
9. **코멘트대로 고치기.** `projects/<p>/comments.json` 을 읽고 고친다. 고치기 전 판은 `index_v1.html` · `cut_list_v1.md` 처럼 남긴다(apply_cuts 는 index.html 을 자동으로 `_v1` 로 남긴다). 코멘트마다 무엇을 어떻게 고쳤는지, 길이가 어떻게 바뀌었는지 알린다.
10. **확정 뒤에만 mp4.** «확정»을 들으면 `scripts/apply_cuts.py <cut_list.json> --mp4 exports/<이름>.mp4 --vertical …` 한 번. 끝나면 전체 길이 · 자른 곳 수를 알린다.

## 쓰는 법

> raw 에 받은 연설 영상을 받아쓰기 해 줘. 낱말마다 시각이 필요해. 문장마다 한국어 번역을 옆에 붙여서 projects/speech-short/transcript.md 로 저장하고, 영상 길이와 받아쓰기에 걸린 시간을 알려 줘.

> segments.md 의 ○번 구간을 60초 안팎 세로 쇼츠로 줄이려고 해. 이 구간 안에서 자를 곳을 컷 목록 표로 보여 줘. 칸: 번호 · 시작 · 끝 · 말 · 번역 · 자를 이유(군말 · 반복 · 무음 · 곁가지) · 왜. 애매한 줄은 «판단 필요». 무음은 소리 크기로도 확인하고, 말 위는 자르지 마. 아직 자르지 마.

> 컷 목록의 ○번은 남겨 줘. ○번은 빼 줘. 나머지는 표대로. 고친 뒤 몇 초가 되는지 알려 줘. 아직 자르지 마.

> cut_list.md 대로 원본을 건너뛰며 재생하는 세로 시안을 만들어 줘. 렌더는 하지 마. 그리고 이어 붙인 소리를 다시 받아써서 빠지거나 잘린 말이 있는지 표로 보여 줘.

## 지킬 것

- **원본은 읽기만.** 결과는 프로젝트 폴더 · `exports/` 에 새 파일로. 고치기 전 판은 이름에 `_v1` · `_v2` 를 붙여 남긴다.
- **표 먼저, 자르기는 판단 뒤.** «판단 필요»가 남아 있으면 자르지 않는다(`apply_cuts.py` 가 멈춘다). 일부러 미리 보려면 사람에게 묻고 `--undecided keep`.
- **말 위는 자르지 않는다.** 끝점은 낱말 시각 밖, 가장 조용한 곳으로 옮긴다. 무음은 앞뒤 0.15초씩 숨 쉴 틈을 남긴다. 말끝이 잘려 들리면 그 컷만 0.2~0.3초 늦게 끊는다.
- **확정 전에는 시안까지.** mp4 는 «확정» 뒤 한 번. 확인용 mp4 는 `check.mp4` 처럼 이름을 다르게.
- **번역 · 요약은 지어내지 않는다.** 줄여도 되지만 없는 말을 더하지 않는다. 받아쓰기가 의심스러운 낱말(고유명사 · 조용한 곳의 말)은 «확인 필요»로 표시하고 그 구간만 다시 받아쓴다(`--from --to`).
- **받은 영상의 출처 · 이용 조건**을 `raw/출처.md` 에. 실존 인물이 나오는 영상은 얼굴을 보증처럼 쓰지 않고, 기관 로고는 쓰지 않는다.
- 결과는 사실대로 알린다: 자른 곳 수, 줄어든 초, 실패하거나 건너뛴 것, 귀로 듣지 않고 숫자로만 확인한 것.

## 들어 있는 파일

| 파일 | 하는 일 | 실행 |
|---|---|---|
| `scripts/transcribe.py` | 받아쓰기 → `.words.json`(낱말 시각) · `.vtt` | `python transcribe.py raw/영상.mp4 --lang en --out projects/p` · 일부만 `--from 180 --to 190` |
| `scripts/transcript_md.py` | 받아쓰기 → `transcript.md`(문장 표 · 낱말 시각 · 내용 묶음 표, 번역 · 요약 칸은 비움) | `python transcript_md.py projects/p/영상.words.json` |
| `scripts/find_cuts.py` | 무음 · 군말 · 반복 후보 → `cut_list.json` · `cut_list.md` (자르지 않음) | `python find_cuts.py raw/영상.mp4 projects/p/영상.words.json --from 245 --to 470 --out projects/p` |
| `scripts/cutlist.py` | 판단 반영(`set`) · 곁가지 줄 더하기(`add`) · 구간 바꾸기(`range`) · 표 다시 쓰기(`show`) | `python cutlist.py set projects/p/cut_list.json 3,5 남김` |
| `scripts/apply_cuts.py` | 시안(`--html`) · 확정본(`--mp4`) · 조각 목록(`--edl`). 세로 `--vertical crop` · `--vertical blur` | `python apply_cuts.py projects/p/cut_list.json --html --vertical blur` |
| `scripts/check_cuts.py` | 다시 받아쓴 것과 비교 → 빠진 말 · 이음매에 걸친 낱말 · 새로 생긴 말 표(`check_cuts.md`) | `python check_cuts.py projects/p/edl.json projects/p/check/check.words.json` |
| `templates/cut_preview.html` | 시안 틀(render(t) · DURATION · READY · AUDIO). apply_cuts 가 채운다 | — |

실행 예의 `python <파일>` 은 이 스킬 `scripts/` 폴더 안의 파일이다. 작업 폴더(예: shorts-studio)에서 실행할 때는 스킬 폴더 경로를 앞에 붙인다.

`edl.json`(남길 조각 `[[원본 시작, 원본 끝], …]`)은 captions(자막 시각 옮기기) · stills-sheet(이음매 정지컷)도 읽는다.

## 필요한 것

- Python 3.10 이상, ffmpeg(없으면 `imageio-ffmpeg` 가 대신), 파이썬 패키지 `numpy` · `av`, 받아쓰기용 `faster-whisper`(처음 실행 때 모델을 내려받는다 — small 약 500MB).
- **같은 skills 폴더 안에 `_shared/`(공용 코드)가 있어야 한다.** 이 저장소를 통째로 설치하면 함께 들어 있다.
- 시안을 보려면 편집실(studio 스킬)이 있으면 편하다. 없으면 `index.html` 을 브라우저로 직접 연다(원본이 브라우저가 못 푸는 형식이면 `--proxy`).
- 설치는 Claude 에게 맡긴다: «talk-cut 에 필요한 것을 확인하고 빠진 것을 설치해 줘. 설치 전에 무엇을 설치하는지 먼저 알려 줘.» (`python ../_shared/check_env.py` 가 점검표를 보여 준다.)
