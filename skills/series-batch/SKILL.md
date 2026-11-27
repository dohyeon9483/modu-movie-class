---
name: series-batch
description: 같은 HTML 영상 틀 하나에 데이터 파일 여러 개를 넣어 여러 편을 한꺼번에 만든다. 편마다 사실 확인표가 있는지 · 화면 숫자가 확인표와 같은지 먼저 점검하고, 정지컷 시트를 편마다 찍어 사람이 확정한 편만 렌더한다. "같은 틀로 5편 만들어 줘", "데이터만 바꿔서 시리즈로", "랭킹 쇼츠 여러 편 한 번에" 같은 요청에 쓴다. 렌더는 확정된 편만, 사람이 승인한 뒤에 한다.
---

# 같은 틀로 여러 편 (series-batch)

## 언제 쓰나

- 랭킹 · 정보 쇼츠처럼 화면 틀은 같고 데이터(제목 · 항목 · 숫자 · 출처)만 바뀌는 영상을 여러 편 만들 때.
- 이미 한 편을 만든 틀(`format-ranking` 등)로 다음 편들을 이어서 만들 때.

## 하는 일(순서)

1. **틀을 정한다.** 이미 확정한 한 편의 HTML 틀(`render(t)` · `DURATION` · `READY` 약속을 지키는 것)을 쓴다. 틀이 `index.html?data=다른파일.js` 처럼 데이터 파일을 바꿔 읽을 수 있으면 그대로, 못 하면 편마다 틀을 복사하는 방식으로(`series.json` 의 `data_param: null`).
2. **시리즈 폴더를 만든다.** `python scripts/series_batch.py init projects/<시리즈> --template <틀 폴더> --episodes <편 수>`
   → `projects/<시리즈>/episodes/ep01 …` 마다 `data.js`(예시 값)와 `facts.md`(사실 확인표 틀)가 생긴다.
3. **편마다 자료를 찾고 사실 확인표를 먼저 채운다**(`fact-sheet` 스킬). 숫자 · 출처 · 조사 시점 · 이용 조건. 원문과 대조한 줄만 «확인됨».
4. **확인표에서 data.js 를 채운다.** 화면에 나오는 숫자는 확인표의 «확인됨» 줄에 있는 것만. 편마다 다 채우면 표로 보여 준다.
5. **점검한다.** `check projects/<시리즈>` → 편마다 «숫자 대조 ○/○ · 상태 · 걸린 것» 표(`series_check.md` 로도 저장).
   - 걸리는 것: 데이터 · 확인표 없음, 예시 표시(«예시» · «○○»)가 남음, 확인표의 출처 · 시점 · 이용 조건 칸이 빔, **화면 숫자가 확인표에 없음**.
   - 걸린 편은 정지컷 · 렌더에서 빠진다. 고칠 곳을 사람에게 보여 준다.
6. **편마다 정지컷 시트.** `stills projects/<시리즈> --every 1 [--guide]` (`stills-sheet` 스킬을 부른다). 시트를 열어 주고, 편마다 겹침 · 잘림 · 긴 이름 · 숫자를 본다.
7. **사람이 확정한 편만 기록.** `approve projects/<시리즈> ep01 ep03` — 사람이 «이 편은 됐다»고 말한 편만. Claude 가 스스로 확정하지 않는다.
8. **렌더 계획을 보여 주고 승인받는다.** `render projects/<시리즈> --scale 0.5` 는 계획만 보여 준다(어느 편 · 몇 편 · 어디에). 승인 뒤 `--yes`. 처음에는 절반 크기로 한 편만 보고, 괜찮으면 전부.

## 쓰는 법

> `format-ranking` 틀로 시리즈 폴더를 만들어 줘. 편은 ○개, 소재는 ○○ · ○○ · ○○. 편마다 자료부터 찾아서 사실 확인표를 먼저 채우고, 아직 data.js 는 건드리지 마.

> 사실 확인표대로 편마다 data.js 를 채우고 점검표 보여 줘. 확인표에 없는 숫자는 넣지 마.

> 점검 통과한 편만 정지컷 시트 찍어서 열어 줘. 가림 영역도 겹쳐서.

> ep01 · ep03 확정. 절반 크기로 렌더 계획 보여 주고, 내가 괜찮다고 하면 그때 렌더해.

## 지킬 것

- **숫자는 사실 확인표에서만.** 점검은 «화면 숫자가 확인표에 있다»만 본다 — 확인표 자체가 원문과 맞는지는 사람이 원문을 열어 대조해야 한다.
- **예시 값을 내보내지 않는다.** 틀의 예시 데이터 · 시험용 데이터(«화면 시험용 · 사실 아님»)가 남은 편은 점검에서 걸린다.
- **편마다 출처 · 조사 시점 · 이용 조건.** 같은 시리즈라도 자료가 다르면 조건도 다르다. 상업 이용(광고)이면 그 조건이 허락하는지 편마다 본다.
- **렌더는 확정된 편만, 승인 뒤에.** 여러 편 렌더는 시간이 오래 걸린다(이 PC 에서 12.5초짜리 한 편을 절반 크기로 약 1분 20초). 편 수 × 길이로 걸릴 시간을 먼저 말한다.
- **낭독 · 이미지 생성처럼 돈이 드는 호출**은 편 수 × 건수 × 예상 비용을 먼저 말하고 승인받는다(`gemini-media`).
- 틀을 고치면 모든 편이 바뀐다. 틀을 고치기 전 판을 남기고, 고친 뒤 모든 편의 정지컷을 다시 찍는다.

## 들어 있는 파일

| 파일 | 하는 일 |
|---|---|
| `scripts/series_batch.py` | `init` 시리즈 폴더 · `check` 점검표 · `stills` 편마다 정지컷 · `approve` 확정 기록 · `render` 확정된 편 렌더 |

```
python scripts/series_batch.py init    projects/시리즈 --template skills/format-ranking/templates --episodes 3
python scripts/series_batch.py check   projects/시리즈 [--only ep01 ep02]
python scripts/series_batch.py stills  projects/시리즈 [--every 1] [--guide] [--force]
python scripts/series_batch.py approve projects/시리즈 ep01 ep02 [--remove]
python scripts/series_batch.py render  projects/시리즈 [--scale 0.5] [--yes] [--audio-name voice.wav]
```

`series.json`(시리즈 폴더에 생김)

| 칸 | 뜻 |
|---|---|
| `template` | 틀 파일(기본 `index.html`) |
| `data_param` | 틀이 주소 뒤 `?data=` 로 데이터 파일을 바꿔 읽으면 `"data"`. 못 하면 `null`(편 폴더마다 틀을 복사 — 편의 data.js · facts.md 는 덮어쓰지 않는다) |
| `data_file` · `facts_file` | 편 폴더 안의 데이터 · 사실 확인표 파일 이름 |
| `check_keys` | 확인표와 대조할 숫자 칸 이름(기본 `["value"]`) |
| `approved` | 사람이 확정한 편 |

- `data.js` 는 `window.DATA = {…}` 모양을 node 로 읽는다(node 가 없으면 `data.json` 을 쓴다).
- 사실 확인표는 `fact-sheet` 스킬의 표 모양(머리줄에 «항목 · 값 · 출처 · 시점 · 이용 조건 · 확인»)을 읽는다.

## 함께 쓰는 스킬

- `format-ranking` — 데이터 파일 하나로 다른 편이 되는 랭킹 틀(이 스킬의 기본 예).
- `fact-sheet` — 편마다 사실 확인표.
- `stills-sheet` — 편마다 정지컷 시트(이 스킬이 부른다).
- `html-render` — 확정된 편 렌더(이 스킬이 부른다).
- `platform-export` · `cover-thumbnail` — 편마다 내보내기 · 표지.

## 필요한 것

- Python 3.10 이상, Node.js(data.js 읽기), 그리고 `stills-sheet` · `html-render` 스킬이 쓰는 것(Playwright 크로미움, ffmpeg).
- 이 스킬은 같은 `skills/` 폴더 안의 `stills-sheet` · `html-render` 를 찾아 부른다. 따로 설치했으면 `--stills-script` · `--render-script` 로 경로를 준다.
- 설치는 Claude 에게 «series-batch 에 필요한 것 점검하고 설치해 줘»라고 맡긴다.
