# _shared — 여러 스킬이 같이 쓰는 코드

이 폴더는 스킬이 아니라 **공용 코드**다. talk-cut · captions · screen-effects · stills-sheet · html-render · sound-kit · qa-gate 가
같은 파일을 복사해 두지 않고 여기 한 곳에서 불러 쓴다. 그래서 **이 폴더는 그 스킬들과 같은 `skills/` 폴더 안에 함께 있어야 한다**
(저장소를 통째로 설치하면 함께 들어 있다. 스킬만 골라 복사할 때도 `_shared/` 는 같이 복사한다).
각 스킬의 스크립트는 자기 위쪽 폴더에서 `_shared/ff.py` 를 찾아 쓰고, 못 찾으면 그렇게 알려 주고 멈춘다.

| 파일 | 하는 일 | 쓰는 스킬 |
|---|---|---|
| `ff.py` | ffmpeg 찾기(없으면 imageio-ffmpeg) · 인코더 고르기(NVIDIA → 맥 → CPU) · 길이 재기 | 전부 |
| `shoot.py` | render(t) HTML 장면을 로컬 주소로 띄워 찍기(정지컷 · 프레임) | stills-sheet · html-render · qa-gate |
| `safezones.py` · `safezones.json` | 쇼츠 · 릴스 가림 영역 값 · 겹쳐 그리기 · 걸림 검사(대략값 — 쓰는 날 확인) | captions · stills-sheet · qa-gate |
| `sfx.py` | 코드로 합성한 효과음 38가지 사전 | sound-kit · screen-effects(fx.py) · captions(shorts.py) |
| `loudcheck.py` | 소리 수치 점검(LUFS · 최고점 · 잘린 표본 · 초별 크기) | sound-kit · qa-gate |
| `scenes.py` | 화면이 크게 바뀌는 시점 찾기 | screen-effects · stills-sheet |
| `kit/` | 세로 효과 부품 36가지(`fx.js` · `fx.css` · `core.js` · `tokens.css` 색 · 글꼴 · `catalog.js` 목록과 견본 값) | screen-effects(갤러리) · captions(shorts.py) |
| `make_sample.py` | 시험 재료를 코드로 만들기(가짜 앱 화면 · 시험 영상 · 낱말 시각) → `sample_media/` (저장소에 올리지 않음) | 갤러리 · 견본 spec |
| `check_env.py` | 설치 점검(`--smoke` 면 시험 재료 + 정지컷 한 장까지) | 전부 |

```bash
python _shared/check_env.py --smoke     # 무엇이 빠졌는지 + 실제로 한 장 찍어 보기
python _shared/make_sample.py           # 내 영상이 아직 없을 때 시험 재료
```

`kit/tokens.css` 의 색 · 글꼴만 바꿔도 효과 부품 전체의 모양이 바뀐다. 글꼴 파일은 넣지 않았다 — CDN 에서 받는다(이용 조건은 각 배포처에서 확인).
