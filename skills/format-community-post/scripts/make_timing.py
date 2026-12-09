"""낭독 시각 파일(timing.js) 만들기 — 커뮤니티 글 쇼츠 틀(index.html)이 글 줄을 낭독에 맞출 때 읽는다.

두 가지 방법 중 하나로 쓴다.

1) 줄마다 따로 만든 낭독 파일(wav)이 있을 때 — 이어 붙여 voice/all.wav 를 만들고 줄마다 시각을 적는다.
     python make_timing.py --wavs "projects/ad-01/voice"
   · 파일 이름 순서(01.wav, 02.wav … 또는 line_01.wav …)가 곧 줄 순서다. 제목도 읽었다면 제목 파일이 맨 앞.
   · --lead 0.5 : 맨 앞 쉼(초), --gap 0.15 : 줄 사이 쉼(초). wav 형식(채널 · 표본 빠르기)이 모두 같아야 한다.

2) 한 번에 만든 낭독 파일을 받아쓰기 해 둔 낱말 시각(words.json, segments 가 들어 있는 것)이 있을 때
     python make_timing.py --words "projects/ad-01/voice/all.words.json" --audio voice/all.wav
   · segments 하나 = 글 줄 하나로 본다. 개수가 data.js 의 줄 수(+제목)와 다르면 받아쓰기 결과를 먼저 고친다.

결과: voice/timing.js — 내용은 window.TIMING = { audio, duration, items: [{start, end, text}] }.
data.js 의 timing 칸이 이 파일을 가리키면(기본 'voice/timing.js') 화면이 이 시각에 맞춰진다.
돈이 드는 호출은 하지 않는다(이미 있는 소리 파일만 읽는다).
"""
import argparse
import json
import re
import sys
import wave
from pathlib import Path

# 윈도 콘솔(cp949)에서 -h · 한글 출력이 깨지지 않게
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass


def natural_key(p: Path):
    return [int(s) if s.isdigit() else s.lower() for s in re.split(r"(\d+)", p.name)]


def from_wavs(folder: Path, lead: float, gap: float, out_wav: Path):
    files = sorted([p for p in folder.glob("*.wav") if p.resolve() != out_wav.resolve()], key=natural_key)
    if not files:
        sys.exit(f"wav 파일이 없습니다: {folder}")
    params, frames, items = None, [], []
    t = lead
    for f in files:
        with wave.open(str(f), "rb") as w:
            p = (w.getnchannels(), w.getsampwidth(), w.getframerate())
            if params is None:
                params = p
                silence = lambda sec: b"\x00" * (int(sec * p[2]) * p[0] * p[1])
                frames.append(silence(lead))
            elif p != params:
                sys.exit(f"wav 형식이 다릅니다: {f.name} {p} ≠ {params} — 같은 설정으로 다시 만들거나 하나로 맞춘 뒤 실행하세요.")
            data = w.readframes(w.getnframes())
            dur = w.getnframes() / p[2]
        items.append({"start": round(t, 3), "end": round(t + dur, 3), "text": f.stem})
        frames.append(data)
        frames.append(silence(gap))
        t += dur + gap
    out_wav.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(out_wav), "wb") as w:
        w.setnchannels(params[0]); w.setsampwidth(params[1]); w.setframerate(params[2])
        w.writeframes(b"".join(frames))
    return items, round(t, 3)


def from_words(path: Path):
    d = json.loads(path.read_text(encoding="utf-8"))
    segs = d.get("segments") if isinstance(d, dict) else None
    if not segs:
        sys.exit("segments 가 없습니다 — 받아쓰기 결과(words.json)에 문장 단위 segments 가 있어야 합니다.")
    items = [{"start": round(float(s["start"]), 3), "end": round(float(s["end"]), 3), "text": s.get("text", "").strip()} for s in segs]
    return items, items[-1]["end"]


def main():
    ap = argparse.ArgumentParser(description="낭독 시각 파일(timing.js) 만들기")
    g = ap.add_mutually_exclusive_group(required=True)
    g.add_argument("--wavs", help="줄마다 만든 wav 가 들어 있는 폴더")
    g.add_argument("--words", help="받아쓰기 결과 words.json (segments 포함)")
    ap.add_argument("--audio", help="--words 일 때: 화면과 함께 재생할 낭독 파일(index.html 기준 상대 경로, 예: voice/all.wav)")
    ap.add_argument("--out", help="timing.js 를 쓸 곳(기본: 낭독 폴더/timing.js)")
    ap.add_argument("--project", help="index.html 이 있는 폴더(기본: 낭독 폴더의 한 단계 위)")
    ap.add_argument("--lead", type=float, default=0.5, help="맨 앞 쉼(초)")
    ap.add_argument("--gap", type=float, default=0.15, help="줄 사이 쉼(초)")
    a = ap.parse_args()

    src = Path(a.wavs or a.words).resolve()
    voice_dir = src if a.wavs else src.parent
    out = Path(a.out).resolve() if a.out else voice_dir / "timing.js"
    project = Path(a.project).resolve() if a.project else voice_dir.parent
    if a.wavs:
        all_wav = voice_dir / "all.wav"
        items, total = from_wavs(src, a.lead, a.gap, all_wav)
        audio = all_wav.relative_to(project).as_posix() if project in all_wav.parents else all_wav.name
    else:
        items, total = from_words(src)
        audio = a.audio
    data = {"audio": audio, "duration": total, "items": items}
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text("// make_timing.py 가 만든 낭독 시각. 손으로 고쳐도 된다(초 단위).\nwindow.TIMING = "
                   + json.dumps(data, ensure_ascii=False, indent=1) + ";\n", encoding="utf-8")
    print(f"{'번호':>4}  {'시작':>7}  {'끝':>7}  내용")
    for i, it in enumerate(items):
        print(f"{i:>4}  {it['start']:>7.2f}  {it['end']:>7.2f}  {it['text']}")
    print(f"\n줄 {len(items)}개 · 전체 {total:.2f}초 · 낭독 파일 {audio or '(없음)'}")
    print(f"→ {out}")
    print("확인: 이 개수가 data.js 의 lines 수(제목도 읽으면 +1)와 같아야 화면이 낭독에 맞춰진다.")


if __name__ == "__main__":
    main()
