# modu-movie-class

**Claude Code 로 쇼츠 · 릴스를 만드는 스킬 모음입니다.**
편집 프로그램 대신 Claude 에게 말로 요청하고, 결과를 보고, 정확히 말해서 고칩니다. 이 저장소의 스킬은 그 과정에서 Claude 가 따를 절차와 도구를 담고 있습니다.

- 영상 시안은 HTML 한 파일(`window.render(t)` 로 시각 t 의 화면을 그림)로 만들고, 확정한 뒤에 mp4 로 뽑습니다.
- 효과음 · 배경음은 코드로 합성합니다. 음원 파일은 들어 있지 않습니다.
- 돈이 드는 생성(이미지 · 음성 · 영상)은 호출 전에 모델 · 건수 · 예상 비용을 먼저 보여 주고 승인받습니다.

## 설치

**방법 1 — Claude Code 플러그인으로 (전부 한 번에)**

```
claude plugin marketplace add dohyeon9483/modu-movie-class
claude plugin install modu-movie-class@modu-movie-class
```

**방법 2 — 저장소를 내려받아 작업 폴더에서 쓰기**

```
git clone https://github.com/dohyeon9483/modu-movie-class
```

받은 폴더의 `skills/` 를 작업 폴더의 `.claude/skills/` 로 복사하거나, Claude 에게 «modu-movie-class 의 스킬을 이 작업 폴더에서 쓸 수 있게 설치해 줘»라고 요청하세요.

> **스킬을 골라 설치할 때**: talk-cut · captions · screen-effects · stills-sheet · html-render · sound-kit · qa-gate 등은 공용 코드 `skills/_shared/` 를 함께 씁니다. 골라 복사할 때는 `_shared/` 도 같이 복사하세요.

처음 쓸 때는 Claude 에게 이렇게 말하면 됩니다.

> studio-setup 스킬로 작업 폴더를 준비하고, 필요한 도구가 있는지 점검해 줘. 설치가 필요하면 무엇을 설치할지 먼저 알려 줘.

필요한 것: Python 3.10 이상, ffmpeg, (HTML 을 찍거나 렌더할 때) Playwright · Chromium, (three.js 템플릿) 웹 브라우저, (레퍼런스 영상을 받을 때) yt-dlp. 설치는 Claude 에게 맡기면 됩니다.

## 스킬 목록

### 기본 — 작업실과 편집

| 스킬 | 하는 일 |
|---|---|
| `studio-setup` | 작업 폴더(raw · assets · projects · exports)와 작업 규칙 파일(CLAUDE.md) 준비, 필요한 도구 점검 |
| `studio` | **편집실** — 프로젝트 격자 · 재생바 · 0.1초 이동 · 시각 · 구간별 코멘트(`comments.json`) · 앞 판과 나란히 비교 · 쇼츠 앱 가림 영역 · «확정» 버튼(`status.json`). «코멘트대로 고쳐 줘»로 고치기 |
| `storyboard` | 만들기 전에 장면표와 HTML 스토리보드로 흐름 확인 |
| `talk-cut` | 말하는 영상 컷 편집 — 받아쓰기 → 컷 목록 표 → 판단 → 자르기 → 다시 받아써서 잘린 말 확인 |
| `captions` | 하단 자막 · 번역 자막 · SRT/VTT 내보내기, 쇼츠 가림 영역 확인 |
| `screen-effects` | 확대 · 네모 · 밑줄 · 체크 · 스포트라이트 · 숫자 카드 등 화면 효과(효과 갤러리 포함) |
| `stills-sheet` | 정지 화면 시트 — 시각 목록 · 컷마다 · 구간 여러 장을 한 장에 모아 점검 |
| `html-render` | render(t) HTML 시안 → mp4(소리 합치기 포함). 확정한 뒤에만 |
| `sound-kit` | 코드로 합성하는 효과음 · 배경음, 시각표대로 섞기, 소리 크기 수치 점검 |
| `qa-gate` | 내보내기 전 점검 — 글자 겹침 · 화면 밖 · 가림 영역 · 음량 · 잘린 표본 · 길이 · 해상도 |

### 자료와 생성

| 스킬 | 하는 일 |
|---|---|
| `gemini-media` | Google Gemini API 로 이미지 · 음성 · 영상 생성. 기본은 견적만, 승인하면 호출. 비용 기록 |
| `fact-sheet` | 숫자 · 인용의 사실 확인표(출처 · 시점 · 이용 조건). 화면에는 표에 있는 것만 |
| `viral-analysis` | 잘 된 쇼츠 · 릴스를 다섯 가지 눈(숫자 · 대본 순서 · 속도 · 화면 장치 · 반응)으로 분석 |
| `reference-frames` | 레퍼런스 영상 받기(`fetch_ref.py` → `assets/ref-NN/` 에 영상 · 자막 · 숫자 틀) + 내 영상 · 레퍼런스에서 장면을 뽑아 한 장으로(분석용 · 표절 금지) |

### 형식 템플릿 — 데이터와 문장만 바꾸면 되는 빈 틀

| 스킬 | 형식 |
|---|---|
| `format-ssul` | 썰 쇼츠(공감 → 왜? → 근거 → 결론) |
| `format-community-post` | 커뮤니티 글 읽어 주기(글 화면 + 한 줄씩 쌓임 + 낭독), 광고판 옵션 |
| `format-ranking` | 랭킹(끝 순위부터 공개, 데이터 파일 하나로 여러 편) |
| `format-brand-typo` | 글자 중심 회사 · 브랜드 소개(동작이 박에 도착) |
| `format-product-ad` | 제품 광고(이름 → 뜻 → 특징 → 종류 → 끝 화면) |
| `format-whatif-3d` | three.js 3D 도시 «만약 ○○라면?» |
| `format-dot-science` | 도트 + 투명 3D 과학 원리 설명 |
| `format-miniature` | 생성 API 로 만든 장면을 이어 붙이고 자막 · 라벨을 얹는 미니어처 쇼츠 |
| `format-solve-note` | «해결 노트» — 곤란한 사연을 사건 → 위기 → 해결(번호) → 한 줄 정리로 낭독하는 게시물형 쇼츠(낭독은 Typecast API, 유료 · 호출 전 견적) |

### 더 쓸 만한 것

| 스킬 | 하는 일 |
|---|---|
| `beat-sync` | 곡의 박 길이 · 첫 박 · 드롭을 재고 동작이 박에 «도착»하게 맞추기 |
| `reframe-vertical` | 가로 영상을 세로 9:16 으로, 얼굴을 따라 자르기 |
| `person-behind-text` | 사람 분리로 큰 제목이 사람 뒤로 지나가게 |
| `series-batch` | 같은 틀에 데이터 여러 개로 여러 편을 한꺼번에 |
| `cover-thumbnail` | 쇼츠 표지 · 가로 썸네일 |
| `platform-export` | 유튜브 쇼츠 · 릴스 · 틱톡용 내보내기와 설명 · 해시태그 초안 |

## 사용하는 재료의 권리

이 스킬로 만든 결과물에 쓰는 사진 · 음악 · 영상 · 글꼴 · 데이터의 권리는 사용자가 직접 확인해야 합니다. 스킬과 문서에 적힌 이용 조건은 작성 시점의 정보이며, 쓰기 전에 원본 출처에서 다시 확인하세요.

- 이 저장소에는 음원 · 효과음 · 글꼴 · 사진 · 영상 · AI 모델 파일을 넣지 않았습니다.
- `reference-frames` 의 `fetch_ref.py` 로 받은 레퍼런스는 분석용입니다. `assets/ref-NN/` 안에서 분석에만 쓰고, 내 영상의 재료로 쓰거나 재배포하지 않습니다. 가져오는 것은 구조 · 장치 · 속도뿐입니다(표절 금지). 로그인 · 유료 · 비공개 영상은 받지 않습니다.
- 글꼴은 웹 주소(CDN)에서 불러옵니다. 각 글꼴의 이용 조건은 배포처에서 확인하세요.
- `person-behind-text` 가 쓰는 인물 분리 모델은 직접 받아야 하며, 모델마다 라이선스가 다릅니다(예: GPL-3.0). 쓰기 전에 확인하세요.
- 플랫폼 규격(길이 · 가림 영역 등)과 API 모델 · 가격은 자주 바뀝니다. 파일에 적힌 값은 작성 시점의 대략값이니, 쓰는 날 공식 도움말 · 문서에서 다시 확인하세요.

## 라이선스

[MIT](LICENSE)
