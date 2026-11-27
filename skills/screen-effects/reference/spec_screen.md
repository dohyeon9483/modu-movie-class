# 화면 효과 spec — `scripts/fx.py`

효과는 **JSON 한 장(spec)** 에 적는다. 어디에 · 무엇을 · 몇 초에 띄울지는 spec 에만 있고, mp4 는 거기서 뽑는다.
고칠 때는 spec 만 고치고 다시 뽑는다. 경로가 상대 경로면 **spec 파일이 있는 폴더 기준**이다. 견본: `examples/screen_demo.json`.
확인은 `--from/--to` 로 그 구간만 · 정지컷으로 먼저, 전체 렌더는 «확정» 뒤.

## 1. 화면 효과(가로 원본 위)

시간은 **초(영상 기준)**, 좌표는 **원본 1920×1080 픽셀**. 원본이 다른 크기면 먼저 맞춘다:
`ffmpeg -i 원본.mp4 -vf scale=1920:1080 -c:a copy 원본_1080p.mp4`

```jsonc
{
  "src": "../../raw/내녹화.mp4",   // 원본(상대 경로는 spec 파일 위치 기준)
  "out": "../../exports/결과.mp4",
  "t0": 0, "t1": null,              // 원본의 일부만 렌더할 때(초)
  "mode": "burn",                   // burn = 효과를 입힌 mp4 | alpha = 효과만 투명 .mov(프리미어 · 다빈치 위 트랙용)
  "theme": null,                    // null(기본 파랑 강조) | "night"(차콜 · 노랑) | "elearn"(밝은 바탕 · 파랑 + 네이비)
  "scene_guard": true,              // 화면이 크게 바뀌면 화면에 붙은 표시를 자동으로 끝낸다
  "sfx_lib": true,                  // 효과마다 어울리는 효과음(_shared/sfx.py)을 자동으로
  "sfx_events": [],                 // 따로 넣을 소리 [{"t": 2.0, "name": "pop", "gain": 0.8}]
  "effects": [ ... ]
}
```

**좌표 얻는 법:** ① `python ../stills-sheet/scripts/stills.py 원본.mp4 3 7 12` 로 정지컷을 찍어 Claude 에게 보여 주고 "버튼 상자 좌표 알려 줘" ② (Windows) `python scripts/ocr.py 원본.mp4 7 "내보내기"` 가 글자 상자 `[x, y, w, h]` 를 준다.

공통 키: `t0`, `t1`(초). 등장 0.35~0.6초, 퇴장은 끝나기 0.25~0.4초 전부터 흐려짐. `"sfx": false` 면 그 효과만 소리 없음, `"sfx": "check"` 처럼 이름을 주면 그 소리. `"skip": true` 면 건너뜀. `"keep": true` 면 화면 전환에도 안 끝남.

### 화면에 붙는 표시 (확대를 따라 움직인다)
| type | 키(기본값) | 쓰임 |
|---|---|---|
| `zoom` | `box` 필수, `margin`(1.12), `max`(3.0), `ease`(0.7), `ease_in`·`ease_out`(따로, 0 이면 즉시), `cut`(true 면 바로 잘라 들어감), `rate`(초당 커지는 비율, 0.01 이면 거의 못 느끼게), `curve`(inout·linear·out·in) | 작은 글씨 · 대화상자. 2.4~2.6배를 넘으면 글자가 뭉개진다. 확대 구간끼리 겹치지 않게 |
| `box` | `box`, `pad`(10), `r`(12), `label` | 선이 한 바퀴 그려지며 나타남 |
| `underline` | `box`, `gap`(8), `width`(7) | 손으로 그은 듯한 곡선 |
| `circle` | `box`, `pad`(14), `label` | 손으로 두른 타원 |
| `check` | `at`([x, y]), `size`(34), `label` | 말하는 순서대로 0.8~1.2초 간격이면 체크리스트 |
| `spot` | `box`, `pad`(12), `dim`(0.55, 밝은 화면은 0.45) | 나머지를 어둡게. 문단 전체를 box 로 |
| `hl` | `box`, `pad`(6), `color` | 형광펜, 왼→오 |
| `hand` | `text`, `at`, `to`(화살표 끝), `rot`(−4), `bend`(60), `size`, `screen`(true 면 화면 좌표) | 손글씨 주석 |

### 화면에 고정된 글 · 카드
| type | 키 | 쓰임 |
|---|---|---|
| `caption` | `html`(`<em>` 강조), `pos`("top" 이면 위), `kind`(title · label · list · steps · fix), `label`, `items`(앞에 `!` 면 강조) | 강조자막 **한 줄 25자 안팎**. 말을 받아쓰지 말고 요점만 |
| `ref` | `chip`("참고"), `title`, `body`(`<br>`), `url`, `img`(로컬 사진 경로) | 출처 · 바뀔 수 있는 정보 · 원본 사진 비교 |
| `subs` | `words`(words.json), `style`(box · pill · card · flat), `line`(22), `one_line`, `keywords`[…], `replace`{틀린: 맞는}, `size`, `bottom` | 말자막. 낱말 시각으로 1~2줄씩 자동으로 나눔. 늘 맨 위에 그림 |
| `hdr` | `n`, `title`, `total` | 소주제 머리말(왼쪽 위) + 진행 막대 |
| `lower3` | `name`, `role`, `x` | 이름 자막 |
| `side` | `side`(left · right), `y`, `w`, `kick`, `html`(`<mark>` `<s>`), `sub`, `items`[{t, text}] | 사람 옆 패널 |
| `count` | `side`, `y`, `label`, `value`, `from`, `prefix`, `suffix`, `arrow`(up · down), `dur` | 숫자 콜아웃 |
| `odometer` | `value`, `label`, `example`, `side`, `y`, `dur` | 자릿수가 굴러 올라감 |
| `keyword` | `text`, `x`, `y`, `size`, `note`, `note_at` | 낯선 낱말 뜻풀이 |
| `tags` | `items`[{t, text, x, y, rot}] | 흩뿌린 태그 |

### 화면 전체를 쓰는 장면
| type | 키 | 쓰임 |
|---|---|---|
| `board` | `box`(원본에서 카드에 넣을 영역), `card`([96,190,1000,660]), `label`, `chip`, `items`[{t, title, desc}] | 화면이 카드로 줄고 오른쪽에 단계 목록. 투명 레이어(alpha)에는 안 담김 |
| `map` | `chip`, `title`, `sub`, `items`[["제목","0:25"]…], `on` | 장 지도(목차) |
| `kinetic` | `chip`, `pre`, `html`(`<mark>`) | 핵심 문장. 뒤 화면 흐림. 한 편에 1~3번 |
| `recap` | `chip`, `title`, `rows`[…], `gap`(0.35) | 마무리 요약 |
| `chart` | `title`, `chip`, `values`, `labels`, `hi`, `lo`, `note`, `example` | **실제 자료가 아니면 `example: true`**(화면에 '예시') |
| `divider` | `n`, `total`, `title`, `sub` | 간지. **말이 없는 틈에만** 둔다(말 중간에 화면을 덮으면 어색하다) |
| `whip` | `t`, `dur`(0.55), `dir`(left), `blur`(240) | 휩 전환. t ±0.3초 안에서 시작 · 끝나는 효과는 t 에 맞춰 페이드 없이 |
| `title` · `doc` · `contrast` · `cards` · `road` · `toc` | overlay.html 참고 | 시작 카드 · 문서(금액 흐림) · 대비 · 아이콘 카드 · 로드맵 · 목차 |
| `pip` | `shape`(circle: cx, cy, r / rect: x, y, w, h), `crop`[x0, y0, w, h] | 원본에서 사람을 실시간으로 잘라 넣는 창 |
| `reframe` | `scale`(1.3), `speaker_x`, `to_x`, `top`, `ease_in`, `chip`, `html`, `sub`, `board_side` | 화면을 키우며 사람을 한쪽으로, 반대쪽에 글 |
| `broll` | `file`, `from`, `kb`(0.08), `pan`[x, y], `fade_in`·`fade_out`, `credit`, `label` | 다른 영상 · 사진 끼우기. **사용 허락이 분명한 파일만, 출처는 credit 과 assets/출처.md 에** |

이러닝 테마(`"theme": "elearn"`) 전용: `def`(정의 카드) · `ktext`(스티커 문장) · `feature`(특징 칩) · `goals`(학습목표) · `quiz`(퀴즈) · `summary`(정리) · `nametag`(이름표 pill · marker) · `crumb`(위치 표시) · `badge`(과정 배지). 키는 `scripts/overlay.html` 의 같은 이름 함수 주석에 있다.

### 고르는 기준
- **덜어내기가 더 중요하다.** 1분에 3~4개, 같은 순간에 표시 2개 이하.
- **효과는 말에 붙인다.** "이 부분"이라고 말하는 순간 뜨고, 말이 넘어가면 사라진다. 시각은 words.json 낱말 시각에서 잡는다.
- 화면이 바뀌면(스크롤 · 창 전환) 그 화면에 붙은 표시는 끝나야 한다 — `scene_guard` 가 자동으로 끝내고, 1.5초가 안 남으면 빼고 알려 준다. 시점은 `python ../_shared/scenes.py 원본.mp4` 로 확인.

---


---

## 2. 효과 부품 36 — `_shared/kit/fx.js`

`FX[id] = {html(p, bg, imgs), tick(el, u, d, p)}`. `u` = 부품이 시작된 뒤의 초, `d` = 길이.
값(p)의 견본은 `_shared/kit/catalog.js`. 세로 1080×1920 무대, 글자는 안전 영역(위 250 아래 · 아래 1540 위 · 오른쪽 90 비움) 안.

쓰는 길 세 가지:
1. **갤러리에서 보기:** `screen-effects/gallery/index.html` 을 브라우저로 열기(왼쪽 화면, 오른쪽 목록). 하나만: `gallery/index.html?only=count_up`
2. **쇼츠 구간에 끼우기:** `shorts.py` spec 의 `fx` 에 `{"type": "kit", "fx": "count_up", "t": 0.3, "t1": 3.0, "dy": -340, "p": {...}}`
3. **내 HTML 장면에서:** `_shared/kit/tokens.css` · `fx.css` · `core.js` · `fx.js` 를 불러와 `fxMount(root, list, bg, imgs)` 한 번, 프레임마다 `fxTick(root, list, t)`. list = `[{fx, a, b, p}]`(a~b 초 동안). `screen-effects/gallery/index.html` 이 그대로 견본.

색 · 글꼴은 `_shared/kit/tokens.css` 한 파일에서 바꾼다(`--k-acc` 강조색, `--k-ink` 글자, `--k-page` 바탕, `--k-font` 글꼴).

---


---

## 3. HTML 장면의 약속 — `_shared/shoot.py` · `html-render/scripts/render_html.py`

- `window.render(t)` : t 초의 화면을 그린다. **같은 t 면 언제 불러도 같은 화면** — 앞 프레임에서 계산한 값에 기대면 정지컷과 렌더가 어긋난다.
- `window.READY = true` : 글꼴 · 그림 준비가 끝났을 때. 한글 웹 글꼴은 글자 묶음별로 늦게 오므로 **쓰는 글자를 전부 미리 불러온다**(`document.fonts.load('900 72px Pretendard', 쓰는글자)`).
- `window.DURATION` : 길이(초).
- 밖의 파일(소리 · 데이터)을 `fetch` 로 읽으면 파일을 직접 열었을 때(file://) 막힌다 — js 파일 하나로 묶어 `<script>` 로 넣는다(`_shared/kit/catalog.js` 처럼).
