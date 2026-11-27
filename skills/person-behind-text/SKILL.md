---
name: person-behind-text
description: 말하는 영상에서 사람을 분리(무료 인물 분리 모델)해, 큰 제목 글자가 사람 «뒤로» 지나가게 만든다. 원본 → 큰 제목 → 사람만 다시 얹기 → 자막 순으로 겹치고, 사람으로 잡힌 곳을 빨강으로 덮은 마스크 점검 화면을 먼저 보여 준다. "제목이 사람 뒤로 들어가게 해 줘", "글자가 머리 뒤에 걸치게", "인물 뒤 자막 효과" 같은 요청에 쓴다. 정지컷으로 확인하고 저화질 시안을 본 뒤, 확정되면 완성본을 만든다.
---

# 사람 뒤로 지나가는 큰 제목 (person-behind-text)

## 언제 쓰나

- 세로로 바꾼 말하는 영상에 한두 낱말의 큰 제목을 넣는데, 글자가 사람 앞을 덮지 않고 머리 · 어깨 뒤로 들어가게 하고 싶을 때.
- 말의 반전(«편집 → 기획» 같은 낱말 교체)을 큰 글자 교체로 보여 주고 싶을 때.

## 하는 일(순서)

1. **구간을 고른다.** 사람이 크게 안 움직이는 5~15초가 쉽다(카메라가 고정, 배경과 옷 색이 다름). 가로 영상이면 먼저 `reframe-vertical` 로 세로로 바꾼다.
2. **모델을 정한다.** 아래 «필요한 것»의 받는 곳과 라이선스를 사람에게 보여 주고, 받을지 묻는다. 모델 파일은 `assets/models/` 같은 곳에 두고 저장소 · 공개 자료에 다시 올리지 않는다.
3. **사람 마스크를 만든다.** `python scripts/behind.py mask <영상> --model <모델 파일> --out projects/<프로젝트>/work/mask.mkv [--from 초 --to 초]`
   - 걸린 시간(프레임당 ms)을 알려 준다. CPU 만으로는 원본 길이의 몇 배가 걸릴 수 있다.
4. **마스크 점검 화면을 보여 준다.** `masksheet` — 빨강 = 사람으로 본 곳, 초록 = 반투명 가장자리. 머리카락 · 손 · 손에 든 물건이 빠지지 않았는지, 의자 · 책장이 사람으로 잡히지 않았는지 사람이 본다.
5. **제목을 정한다.** `templates/titles.example.json` 을 복사해 글자 · 시각 · 위치 · 크기 · 색 · 등장 방식을 적는다. **글자 윗부분은 머리 위로 보이고 아랫부분이 머리 · 어깨 뒤로 들어가는 높이**가 읽힌다 — 마스크 점검 화면에서 머리 꼭대기 높이를 보고 정한다. 너무 내리면 글자 대부분이 가려진다.
6. **정지컷으로 확인한다.** `stills ... --times <초 여러 개>` 로 몇 장 찍어 보여 준다. 비교가 필요하면 `--front`(제목을 사람 앞에 둔 판)도 같이.
7. **저화질 시안** `compose ... --scale 0.5` → 사람이 보고 고칠 점을 말한다 → 고친다.
8. **확정 뒤 완성본** `compose ... --out exports/<이름>.mp4`. 소리는 원본 그대로 붙는다. 효과음 · 배경음은 `sound-kit` 으로 따로.

## 쓰는 법

> `projects/○○/세로.mp4` 의 ○○초~○○초에서 사람 마스크를 뽑아 줘. 무료 모델을 쓰고, 받기 전에 받는 곳이랑 라이선스부터 알려 줘. 걸린 시간도 재 줘.

> 마스크를 빨강으로 덮은 점검 화면 보여 줘.

> «○○» 를 흰색 큰 글자로 ○초에 오른쪽에서 밀려 들어오게 하고, ○초에 «○○» 로 바꿔서 노랑으로 쿵 내려앉게 해 줘. 글자 윗부분은 머리 위로 보이게. 렌더 말고 정지컷부터.

> 제목을 앞에 둔 판이랑 나란히 비교해 줘. 괜찮으면 절반 크기 시안으로.

## 지킬 것

- **모델은 받기 전에 묻는다.** 받는 곳 · 크기 · 라이선스를 말하고 승인받는다. 모델 파일을 저장소에 넣지 않는다.
- **사람이 나오는 영상**은 그 사람의 동의 · 쓸 권리를 확인한다. 남의 영상에 이 효과를 얹어 다시 올리지 않는다.
- **마스크 점검 → 정지컷 → 저화질 시안 → 완성본** 순서. 완성본 렌더는 확정 뒤에.
- 결과를 단정하지 않는다. 가장자리 번짐 · 깜빡임은 저화질 시안에서 안 보이다가 완성본에서 보일 수 있다 — 완성본도 한 번 더 보자고 말한다.
- 사람이 많이 움직이거나 손이 글자 높이로 올라오면 글자가 끊겨 보인다. 그런 구간은 피하거나 제목을 짧게 둔다.

## 들어 있는 파일

| 파일 | 하는 일 |
|---|---|
| `scripts/behind.py` | `mask` 사람 마스크 영상(흑백 무손실 .mkv), `masksheet` 빨강 덮기 점검, `stills` 정지컷, `compose` 합성 영상 |
| `templates/titles.example.json` | 제목 · 자막 시각표 예시(값은 모두 예시). 좌표는 세로 1080×1920 기준 |

```
python scripts/behind.py mask      영상.mp4 --model 모델.onnx --out work/mask.mkv [--from 10 --to 22] [--backend rvm|mediapipe|synthetic]
python scripts/behind.py masksheet 영상.mp4 work/mask.mkv --out work/mask_check.jpg
python scripts/behind.py stills    영상.mp4 work/mask.mkv titles.json --times 1 2.5 4 --out work/stills.jpg [--front]
python scripts/behind.py compose   영상.mp4 work/mask.mkv titles.json --out work/draft.mp4 --scale 0.5
```

titles.json 의 등장 방식: `enter` = `fade` · `slide-left`(오른쪽에서 들어옴) · `slide-right` · `slide-up` · `drop`(크게 나타나 내려앉음), `exit` = `fade` · `slide-left` · `slide-right` · `cut`, `drift` = 머무는 동안 왼쪽으로 흐르는 속도(px/초). 박에 맞추려면 `beat-sync` 로 잰 박 시각을 `start` 에 넣는다(도착이 박에 오게 `start = 박 − enter_sec`).

다른 프로그램(편집 프로그램의 «배경 제거» 등)에서 뽑은 흑백 마스크 영상(흰색 = 사람)이 있으면 `mask` 단계 없이 바로 `compose` 에 넣을 수 있다. 길이 · 프레임 수가 원본 구간과 같아야 한다.

## 함께 쓰는 스킬

- `reframe-vertical` — 가로 영상을 먼저 세로로.
- `captions` — 아래 자막을 더 꾸밀 때(이 스킬의 자막은 단순한 상자 자막).
- `beat-sync` — 제목 교체를 박에 맞출 때.
- `stills-sheet` · `html-render` — HTML 시안으로 만들 때(마스크를 PNG 로 뽑아 캔버스에서 겹치는 방식).

## 필요한 것

- Python 3.10 이상, `numpy`, `Pillow`, `ffmpeg`.
- 인물 분리 모델(둘 중 하나, **직접 받는다**):
  - **Robust Video Matting(RVM)** — 공식 GitHub 저장소(PeterL1n/RobustVideoMatting)의 Releases 에 있는 ONNX 파일(예: mobilenetv3 fp32, 약 15MB). `pip install onnxruntime` 필요. 저장소 라이선스는 GPL-3.0 으로 표시돼 있다 — 모델 파일을 다시 배포하거나 상업적으로 쓸 때의 조건은 **저장소 LICENSE 를 직접 확인** [확인 필요].
  - **MediaPipe 셀피 분할** — Google AI Edge 의 MediaPipe Image Segmenter 문서에서 모델(.tflite)을 받는다. `pip install mediapipe` 필요. 모델별 이용 조건은 문서의 모델 카드에서 확인 [확인 필요]. 이 백엔드는 이 저장소에서 **시험하지 않았다**.
- 한글 글꼴(Windows 맑은 고딕을 기본으로 찾는다. 다른 글꼴은 titles.json 의 `font` 에 파일 경로).
- 설치는 Claude 에게 «person-behind-text 에 필요한 것 설치해 줘»라고 맡긴다(모델 받기는 따로 승인).
