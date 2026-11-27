# 세로 쇼츠 spec — `scripts/shorts/shorts.py`

가로 원본에서 구간을 골라 **순서를 바꿔** 붙이고, 낱말 강조 말자막과 함께 1080×1920 으로 다시 짠다.
경로가 상대 경로면 spec 파일 위치 기준. 견본: `examples/shorts_demo.json`. 확인은 `--preview`(구간마다 한 장), mp4 는 «확정» 뒤.

## 쓰는 키

가로 원본에서 구간을 골라 **순서를 바꿔** 붙이고 1080×1920 으로 다시 짠다. 결과부터 보여 주는 순서가 기본.

```jsonc
{
  "src": "../../raw/내영상.mp4", "words": "내영상.words.json", "out": "../../exports/쇼츠.mp4",
  "fps": 30, "max_chars": 14,          // 말자막 한 줄 최대 글자
  "replace": {"틀린": "맞는"},          // 받아쓰기 교정(근거 있는 것만)
  "sfx_vol": 0.5, "sfx_auto": true,     // 레이아웃이 바뀌는 경계에 '슉'
  "music": {"src": "../../assets/bed.wav", "from": 0, "lufs": -32, "fade": 2.0},   // 배경음악(말보다 한참 작게)
  "segments": [
    {"in": 2.7, "out": 4.95,            // 원본 초
     "layout": "speaker",               // speaker | split | board
     "speaker": {"cx": 960, "cy": 20, "cw": 860},   // 원본에서 잘라 올 폭 cw(→1080), 가로 중심 cx, 위 cy
     "titles": [{"t": 0, "chip": "…", "html": "<mark>강조</mark>", "size": 88}],   // t = 구간 안 초
     "style": "cc",                     // 통통 튀는 판(G마켓 산스 제목 · 흰 글자 자막)
     "cap_mode": "box",                 // cc 일 때: box(지금 낱말 초록 상자) | karaoke(말한 데까지 노랗게)
     "fx": [{"type": "emoji", "t": 0.4, "ch": "⏱️", "x": 780, "y": 330}],
     "cam": [{"t": 0.8, "z": 1.25, "mode": "cut"}], "focus": [960, 410],
     "sfx": [{"t": 0.8, "kind": "pop"}],
     "cta": {"at": 1.2, "html": "…", "y": 560}}
  ]
}
```

| 키 | 값 |
|---|---|
| `layout` | `speaker`(사람 아래, 제목 위) · `split`(위 그래픽, 아래 사람, `split_y`) · `board`(그래픽 + 원형 사람 창 `pip`{x, y, size, crop}) |
| `titles[]` | `t`, `t1`, `chip`, `html`, `size`, `speed`(cc 속도선) |
| `fx[]` (`t`, `t1` = 구간 안 초) | `emoji`(ch, x, y, size, rot) · `chip`(html, emoji, x, y, rot) · `stamp`(x, y, size — 빨간 ✕) · `search`(html, y) · `glitch_text`(text, y) · `label`(text, x, y, color) · `big`(small, html, y, burst) · `list`(items[{t, text, emoji}], y) · `odo`(value, unit, dur, to_html, to_at, y) · `subscribe`(x, y) · `arrow`(x, y, text) · **`kit`(fx: 부품 id, p: 부품 값, dy: 세로 이동)** |
| `cam[]` | `{t, z, mode: "cut" | "push", dur}` — 펀치인 · 천천히 밀기. `focus` = 원본 얼굴 좌표 |
| `shake[]` | `{t, dur, amp}` 흔들림 |
| `post[]` | `{type: "glitch" | "flash", t, dur}` 화면 전체 |
| `graphic` | `{type: "doc", title, rows, hl_at, hand}` · `{type: "chart", title, chip, values, colors, note}` — 둘 다 '예시' 표시 |
| `sfx[]` | `{t, kind}` — `_shared/sfx.py` 의 이름 전부(pop · whoosh · check · count · done …) |

**레이아웃 규칙:** 위 0~288 은 앱 UI 자리 · 제목 300~580 · 사람 600~맨 아래 · **얼굴은 y 890~1230 안**(제목 · 자막에 안 가리게) · 말자막 y 1420 · 오른쪽 버튼 열(x 888~)은 비운다.
**세로 원본**(휴대폰 촬영)을 쓰면 `"speaker": {"cx": 540, "cy": 0, "cw": 1080}` 처럼 폭을 원본 폭으로 둔다(위쪽 600px 는 제목 자리로 가려진다).
**리듬:** 컷은 4초에 한 번쯤, 화면 변화는 1초에 한 번쯤. 강한 효과(글리치 · 두둥)는 반전에 한 번만.

---

