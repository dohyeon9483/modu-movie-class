---
name: gemini-media
description: Google Gemini API 로 이미지 · 음성(TTS, 낭독) · 영상을 만든다. 호출하기 전에 공식 문서에서 모델과 가격을 다시 확인하고, 모델 · 건수 · 예상 비용을 먼저 보여 준 뒤 사용자가 승인해야만 호출하며, 호출할 때마다 작업 폴더의 cost-log.md 에 한 줄을 남긴다. «이 장면 이미지 한 장 만들어 줘», «이 대사를 음성으로 만들어 줘», «이 이미지로 4초 영상 만들어 줘», «지금 쓸 수 있는 Gemini 모델과 가격 알려 줘», «오늘 쓴 비용 정리해 줘» 같은 요청에 쓴다. 모델 이름과 가격은 코드에 박지 않고 models.json 에 날짜 · 출처와 함께 둔다.
---

# Gemini 로 이미지 · 음성 · 영상 만들기

## 언제 쓰나

- 장면 이미지(세로 9:16 등)를 만들 때
- 대사를 AI 목소리로 낭독할 때(TTS)
- 이미지 한 장을 시작 화면으로 짧은 영상 클립(3~15초, 소리 포함)을 만들 때
- 지금 쓸 수 있는 모델 · 가격 · 무료 등급 여부를 확인할 때
- 오늘 생성한 것과 비용을 `cost-log.md` 에 정리할 때

## 하는 일(순서)

1. **작업 폴더 확인.** `shorts-studio/` 처럼 `projects/` · `assets/` 가 있는 폴더인지 본다. 없으면 만들지 사용자에게 먼저 묻는다.
2. **키 확인(값은 보지 않는다).** 환경 변수 `GEMINI_API_KEY` 또는 작업 폴더 `.env` 에 있는지 «있음 / 없음»만 말한다. 키 값을 대화창 · 화면 · 파일 · 로그에 출력하지 않는다. 사용자에게 키를 붙여 넣으라고 하지 않는다. 없으면 발급 주소(https://aistudio.google.com/apikey)와 직접 넣는 방법만 안내한다.
3. **공식 문서 다시 확인.** 모델과 가격은 몇 달 단위로 바뀐다. 호출하기 전에 아래 문서를 열어 `models.json` 의 값과 대조한다.
   - 가격: https://aistudio.google.com/docs/pricing
   - 이미지: https://aistudio.google.com/docs/image-generation
   - 음성: https://aistudio.google.com/docs/speech-generation
   - 영상: https://aistudio.google.com/docs/omni
   - 바뀐 것이 있으면 `models.json` 을 고치고 `checked` 를 오늘 날짜로 바꾼다. 고친 칸을 사용자에게 한 줄씩 알린다. 문서를 열 수 없으면 «확인 못 함, models.json 의 ○월 ○일 값 기준»이라고 말한다.
4. **견적.** `--yes` 없이 스크립트를 돌려 모델 · 건수 · (음성 · 영상은) 모두 몇 초 · 예상 비용 · 저장할 곳 · 가격 확인 날짜를 보여 준다. 무료 등급에서 안 되는 것(이미지 · 영상)은 그렇다고 함께 말한다.
5. **승인 받기.** 사용자가 «승인»이라고 한 건수만큼만 같은 명령에 `--yes` 를 붙여 실행한다. 건수 · 길이 · 크기를 바꾸면 견적부터 다시 한다. 다시 뽑기도 같다.
6. **결과 보여 주기.** 저장된 파일을 열어 보여 준다(이미지는 열기, 음성은 재생, 영상은 편집실이나 정지 화면). 이미 있는 파일은 덮어쓰지 않고 `_v2` 를 붙여 남긴다.
7. **비용 기록 확인.** 스크립트가 `cost-log.md` 에 한 줄씩 더한다(날짜 · 프로젝트 · 무엇 · 모델 · 건수 · 초 · 예상 비용 · 실제 비용 · 파일). 실제 비용 칸은 비워 두고, AI Studio 의 사용량 화면에서 직접 확인해 적으라고 안내한다.
8. **실패하면** 오류를 쉬운 말로 설명하고(키 · 결제 연결 · 선불 잔액 · 모델 이름 · 요청 한도 중 무엇인지), **다시 호출하기 전에 묻는다.**

## 쓰는 법

> Gemini API 공식 문서에서 지금 쓸 수 있는 이미지 · 음성 · 영상 모델과 가격을 확인해서 표로 보여 줘. 확인한 문서 주소와 날짜도 같이. models.json 과 다른 게 있으면 알려 주고, 아직 아무것도 만들지 마.

> 대사 «○○○○»를 한국어 ○○한 목소리로 음성으로 만들려고 해. 어떤 모델 · 목소리로 몇 건, 예상 비용이 얼마인지, 무료 등급으로 되는지 먼저 알려 줘. 승인하면 assets/api-test/voice_01.wav 로 저장해 줘.

> projects/○○/prompts.json 의 1번 장면 이미지를 세로 9:16 으로 한 장만 만들려고 해. 모델 · 건수 · 예상 비용을 먼저 알려 주고 아직 호출하지 마.

> images 의 ○장을 각각 시작 화면으로 ○초짜리 영상 클립을 만들려고 해. 720p, 세로 9:16. 몇 건 · 모두 몇 초 · 예상 비용을 먼저 알려 줘. 아직 호출하지 마.

## 지킬 것

- **돈이 드는 호출은 견적 → 승인 → 호출.** 승인한 건수를 넘기지 않는다. 넘겨야 하면 다시 묻는다.
- **키는 비밀번호처럼.** 출력 · 복사 · 커밋하지 않는다. `.env` 를 쓰면 `.gitignore` 에 넣는다.
- **무료 등급에서 되는 것은 음성(TTS)뿐**(2026-11 확인). 이미지 · 영상은 결제 연결과 선불 충전이 필요하다. 충전할지, 얼마나 할지는 사용자가 AI Studio 화면에서 직접 정한다. Claude 가 결제 화면을 대신 누르지 않는다.
- **모델 이름을 외워 쓰지 않는다.** `models.json` 에 없는 모델은 공식 문서에서 가격을 확인해 먼저 넣은 뒤 쓴다. Veo 는 Gemini API 에서 종료됐다 — 영상은 Gemini Omni Flash 계열.
- **그림 안에 글자 · 숫자를 맡기지 않는다.** 작은 글자는 깨지기 쉽다. 글자는 화면(HTML)에 코드로 얹는다.
- **실존 인물 · 브랜드 로고 · 남의 사진을 참고 이미지로 넣지 않는다.** 참고 이미지는 직접 찍었거나 자유롭게 쓸 수 있는 것만.
- **렌더(mp4 합치기)는 사용자가 «확정»한 뒤에.** 이 스킬은 재료(이미지 · 음성 · 클립)만 만든다.
- 견적은 어림값이다. 음성 길이는 1초 7음절로 어림하고(바꾸려면 `--rate`), 입력 글자 · 참고 이미지 비용은 작아서 뺐다. 실제 청구는 AI Studio 의 **Dashboard > Usage**(사용량) · **Billing**(잔액)에서 본다. 지출 상한은 **Spend**.

## 들어 있는 파일

| 파일 | 하는 일 |
|---|---|
| `models.json` | 모델 이름 · 가격 · 무료 등급 여부 · 확인 날짜(`checked`) · 출처 주소. 스크립트는 이 파일에서만 읽는다. 30일이 지나면 스크립트가 다시 확인하라고 경고한다 |
| `scripts/gemini_media.py` | 하위 명령 `models` · `image` · `tts` · `video`. 기본은 견적만, `--yes` 일 때만 호출 |

작업 폴더(`projects/` 가 있는 곳)에서 실행한다. 다른 곳에서 돌리면 `--root <작업 폴더>`.

```
python <스킬 폴더>/scripts/gemini_media.py models

# 이미지 — 견적만
python <스킬 폴더>/scripts/gemini_media.py image --project first-gen --prompt "○○" --name scene1 --aspect 9:16 --size 1K
#   참고 이미지: --ref projects/first-gen/images/scene1.png   여러 장: --prompt-file prompts.txt (한 줄에 하나)

# 음성 — 견적만
python <스킬 폴더>/scripts/gemini_media.py tts --project first-gen --text "○○" --voice Kore --style "차분하고 조금 천천히" --out assets/api-test/voice_01.wav
#   여러 줄: --text-file lines.txt → 줄마다 voice_01.wav, voice_02.wav …

# 영상 — 견적만(시작 이미지마다 클립 하나, 이름은 이미지 이름을 따름)
python <스킬 폴더>/scripts/gemini_media.py video --project first-gen --image projects/first-gen/images/scene1.png --prompt "○○" --seconds 4 --resolution 720p

# 승인 뒤: 같은 명령 끝에 --yes
```

저장 위치: `projects/<프로젝트>/images/` · `voice/` · `clips/` (또는 `--out`). 비용 기록: 작업 폴더 맨 위 `cost-log.md`.

공식 Python SDK(`google-genai`)의 `client.interactions.create(...)` 형식을 쓴다(2026-11 공식 문서 예제 기준). 스크립트 안의 «[확인 필요]» 표시는 문서에서 직접 확인하지 못한 부분이다 — 첫 호출 전에 공식 문서와 맞춰 본다.
- [확인 필요] 이미지 · 영상 호출에 `api_version="v1beta"` 를 같이 써도 되는지(음성 예제만 이 값을 씀)
- [확인 필요] 4MB 가 넘는 영상은 문서가 `delivery: "uri"` 로 받기를 권한다 — 스크립트는 기본(응답에 바로 오는 방식)만 처리한다
- [확인 필요] 이미지 모델이 받는 참고 이미지 수, 입력 토큰 가격

## 필요한 것

- Python 3.10 이상
- 공식 SDK: `python -m pip install -U google-genai` (견적만 낼 때는 없어도 된다)
- Gemini API 키(환경 변수 `GEMINI_API_KEY`). 이미지 · 영상은 결제 연결 · 선불 충전된 키
- 설치는 Claude 에게 «무엇이 필요한지 먼저 알려 주고, 내가 허락하면 설치해 줘»라고 맡긴다. 키 값은 직접 넣는다.
