---
name: sound-kit
description: 효과음 38가지와 배경음악을 **코드로 합성**하고(받은 음원 없음), 시각표대로 한 트랙에 섞고, 소리 크기를 숫자로 점검 · 맞춘다 — 길이 · 통합 크기(LUFS) · 최고점 · 잘린 표본 · 초별 크기 · 섞기 전후 차이. 배경음악은 장면 길이에 박자를 맞추고(장면 하나 = 한 마디), 구간마다 쌓기 · 터뜨리기 · 비우기를 둔다. «돈 드는 호출 없이 효과음과 배경음을 코드로 만들어 넣어 줘», «장면이 3초씩이니 한 마디 3초짜리 배경음악», «소리 길이 · 최고 음량 · 잘린 곳을 수치로 알려 줘», «−14 LUFS 로 맞춰 줘» 같은 요청에 쓴다.
---

# 소리 도구

## 언제 쓰나

- 그래픽 쇼츠 · 시안에 배경음악 · 효과음을 넣을 때(낭독 없이)
- 화면 동작이 «도착»하는 시각에 효과음을 붙일 때
- 내보내기 전에 소리 크기 · 찢어짐을 숫자로 볼 때, 크기를 맞출 때

## 하는 일(순서)

1. **박자부터.** 장면 길이에서 빠르기를 정한다: 장면 하나 = 한 마디(4박)면 BPM = 240 ÷ 장면 초(3초 장면 → 80BPM). 시안이 이미 박자를 쓰면 그 값을 그대로.
2. **배경음악.** `python scripts/music_synth.py --bpm 80 --bars 12 --plan "1:intro,2-8:build,9-10:drop,11-12:outro" --out projects/<p>/bed.wav`. 출력된 마디 시각표를 보고, 화면의 큰 동작이 마디 · 박에 «도착»하는지 맞춘다. 처음부터 끝까지 같은 패턴을 깔지 않는다 — 사건이 일어나는 장면은 `break` 로 비우고, 커지는 구간은 `build` 로 쌓는다. 밝게는 `--major`, 조성은 `--key`.
3. **효과음 고르기.** `python ../_shared/sfx.py --list`(이름 · 길이 · 어울리는 효과). 들어 볼 wav 가 필요하면 `--export assets/sfx_preview`. 화면 동작의 뜻에 맞게 고른다(자라면 `rise`, 꺼지면 `fall`, 확인은 `check`, 반전은 큰 소리 하나).
4. **시각표.** `projects/<p>/sfx.json` 에 `[{"t": 초, "name": "이름", "gain": 크기}]`. 시각은 시안 · 스토리보드의 사건 시각에서 가져온다. 화면에서 하나씩 일어나는 일은 소리도 하나씩.
5. **섞기.**
   - 말 없는 시안: `python scripts/sfx_track.py projects/<p>/sfx.json --music projects/<p>/bed.wav --music-lufs -20 --dur <길이> --out projects/<p>/audio.wav` → 시안 `index.html` 에 `window.AUDIO = "audio.wav"` 를 두면 편집실이 같이 재생하고, html-render 가 mp4 에 붙인다. 장면 소리 등 따로 합성한 소리는 `--layer 파일.wav:0.5`.
   - 말 있는 영상 위: `--base exports/<p>.mp4 --out exports/<p>_sfx.mp4`(배경음악 기본 −32 LUFS). 섞기 전후 통합 크기 차이를 알려 준다.
6. **숫자로 점검.** `python ../_shared/loudcheck.py <파일> --target -14`(통합 크기 · 최고점 · 잘린 표본 · 초별 크기 · 튀는 초). 박마다 보려면 `--beats 0.75`. 소리 길이가 영상 길이와 같은지, 효과음 시각이 화면 사건 시각과 같은지 **표로** 알린다.
7. **크기 맞추기(필요하면).** `python scripts/loudnorm.py exports/<p>.mp4 --target -14 --out exports/<p>_-14.mp4`. 맞춘 뒤 결과 숫자를 알린다.

## 쓰는 법

> projects/○○/index.html 에 소리를 넣어 줘. 돈이 드는 호출은 쓰지 말고 코드로 합성해 줘. 박자는 장면 길이에 맞춰서 장면이 바뀔 때 마디가 바뀌게, 처음부터 끝까지 같은 패턴을 깔지 마. 효과음은 화면 동작이 «도착»하는 시각에. 편집실에서 재생하면 화면과 같이 나오게 연결하고, 고치기 전 파일은 index_v1.html 로 남겨 줘.

> 넣은 소리를 수치로 알려 줘. 길이가 영상과 같은지, 최고 음량, 잘린 곳이 있는지, 초마다 음량이 어떻게 바뀌는지, 효과음 시각과 화면 사건 시각이 같은지.

> ○초 효과음이 화면의 ○○보다 빨라(늦어). 화면의 ○○ 순간에 맞춰 줘.

> exports/○○.mp4 소리 크기를 −14 LUFS 로 맞춘 판을 따로 만들어 줘. 원본은 그대로 두고.

## 지킬 것

- **Claude 는 소리를 듣지 못한다.** 숫자로만 확인했다고 말하고, 마지막 판단은 사람이 귀로 한다.
- **효과음은 작게.** 기본 크기 0.22. 말 있는 영상에서 섞기 전후 통합 크기가 0.1 LUFS 넘게 바뀌면 효과음 · 음악이 큰 것이다. 키우기보다 줄이기.
- **받은 음원은 쓰지 않는 것이 기본.** 이 스킬의 소리는 전부 코드 합성이라 저작권 걱정이 없다. 받은 음악 · 효과음을 쓰려면 사용 허락이 분명한 것만(예: Pixabay · YouTube 오디오 보관함 — 각 라이선스와 Content ID 여부를 받는 날 확인), 출처는 `assets/출처.md` 에. 레퍼런스 영상 · 음원은 분석용으로 받아도 된다(박자 · 효과음 시각 · 크기 흐름 · 음색) — 분석용 폴더에만 두고 내 영상에는 넣지 않는다(표절 금지). 받은 효과음으로 바꿔 끼우려면 `assets/sfx_pack/<팩>/<소리 이름>.wav` + 환경 변수 `SFX_PACK=<팩>`.
- **돈이 드는 생성(AI 음악 · TTS)은 이 스킬이 하지 않는다.** 필요하면 그 스킬에서 무엇을 몇 개 · 예상 비용을 먼저 묻는다.
- 결과는 새 파일로만. 원본 · 앞 판을 덮어쓰지 않는다.

## 들어 있는 파일

| 파일 | 하는 일 | 실행 |
|---|---|---|
| `scripts/music_synth.py` | 배경음악 합성(BPM · 마디 · 구간 plan · 조성), 마디 시각표 출력 | `python scripts/music_synth.py --bpm 80 --bars 6 --out projects/p/bed.wav` |
| `scripts/sfx_track.py` | 시각표대로 효과음(+배경음악 · 다른 소리 층)을 한 트랙에, 또는 영상 소리 위에 섞고 전후 크기 비교 | `python scripts/sfx_track.py projects/p/sfx.json --dur 18 --out projects/p/audio.wav` |
| `scripts/loudnorm.py` | 통합 크기를 목표 LUFS 로 맞춘 새 파일(두 번 재서 맞춤) | `python scripts/loudnorm.py exports/p.mp4 --target -14 --out exports/p_-14.mp4` |

함께 쓰는 공용 코드(`_shared/`):
- `sfx.py` — 효과음 사전 38가지(미니멀 32 + 큰 소리 6: pop · ppyong · ttaeng · dudung · ding · whoosh). `--list` · `--export <폴더>` · `--play <이름>`. 화면 효과(fx.py) · 쇼츠 렌더러(shorts.py)도 이 사전을 쓴다.
- `loudcheck.py` — 소리 수치 점검. 두 파일을 주면 통합 크기 차이. qa-gate 도 쓴다.

## 필요한 것

- Python 3.10 이상, ffmpeg(없으면 `imageio-ffmpeg`), 파이썬 패키지 `numpy` · `scipy`.
- **같은 skills 폴더 안에 `_shared/`(공용 코드)가 있어야 한다.**
- 설치는 Claude 에게 맡긴다: «sound-kit 에 필요한 것을 확인하고 빠진 것을 설치해 줘. 설치 전에 무엇을 설치하는지 먼저 알려 줘.»
