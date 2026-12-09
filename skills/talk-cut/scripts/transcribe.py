"""영상 받아쓰기 — 낱말마다 시각이 붙은 .words.json 과 자막 초안 .vtt 를 만든다(컷 편집 · 자막 · 효과 시각의 바탕).

    python -m pip install faster-whisper                                   # 처음 한 번(약 100MB + 모델)
    python transcribe.py raw/내영상.mp4 --out projects/내프로젝트             # → 내영상.words.json · 내영상.vtt
    python transcribe.py raw/연설.mp4 --lang en --out projects/speech-short   # 영어 영상
    python transcribe.py raw/내영상.mp4 --from 180 --to 190 --out projects/p/zoom   # 그 10초만 다시(반복 · 환각 의심 구간)
    python transcribe.py exports/잘린판.mp4 --out projects/p/check            # 자른 뒤 다시 받아쓰기 → check_cuts.py 로 비교
    python transcribe.py raw/내영상.mp4 --model medium                       # 더 정확, 더 느림

- 원본(raw/)에는 아무것도 쓰지 않는다. 결과는 --out 폴더(기본: 지금 폴더의 projects/<영상 이름>/).
- faster-whisper(Whisper) 로 받아 적는다. 기본은 CPU(int8). NVIDIA GPU 가 있으면 --gpu (CUDA 라이브러리가 없어 실패하면 CPU 로 다시).
- 걸리는 시간: CPU · small 모델로 영상 1분에 30초~1분 30초 안팎(컴퓨터마다 다르다). 처음 실행 때 모델을 내려받는다(small 약 500MB).
- 받아쓰기는 고유명사(사람 이름 · 제품명)를 자주 틀리고, 조용한 곳에 안 한 말을 지어내기도 한다(환각). 결과를 읽고 틀린 말은 표에 «확인 필요»로 둔다.
- 소리는 ffmpeg 로 16kHz 모노로 풀어서 넘긴다(영상 형식 · 라이브러리 버전에 덜 흔들리게).
"""
import argparse
import json
import subprocess
import sys
import time
from pathlib import Path

# 윈도 콘솔(cp949)에서 -h · 한글 출력이 깨지지 않게
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass



def _shared():
    """skills/_shared(공용 코드) 폴더 찾기 — 이 스킬 폴더와 같은 skills 폴더 안에 있어야 한다."""
    for p in Path(__file__).resolve().parents:
        if (p / "_shared" / "ff.py").exists():
            return p / "_shared"
    try:
        sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    sys.exit("skills/_shared 폴더(공용 코드)를 찾지 못했습니다 — 이 스킬 폴더 옆(같은 skills 폴더 안)에 _shared 가 있어야 합니다.")


SHARED = _shared()
sys.path.insert(0, str(SHARED))
import ff  # noqa: E402

SR = 16000


def ts(t):
    h, r = divmod(t, 3600); m, s = divmod(r, 60)
    return f"{int(h):02d}:{int(m):02d}:{s:06.3f}"


def load_audio(src, t_from=0.0, t_to=None):
    import numpy as np
    cmd = [ff.ffmpeg(), "-nostdin", "-v", "error"]
    if t_from:
        cmd += ["-ss", f"{t_from:.3f}"]
    cmd += ["-i", str(src)]
    if t_to is not None:
        cmd += ["-t", f"{t_to - t_from:.3f}"]
    cmd += ["-vn", "-ac", "1", "-ar", str(SR), "-f", "f32le", "-"]
    raw = subprocess.run(cmd, capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).copy()


def main():
    ap = argparse.ArgumentParser(description="받아쓰기(낱말 시각)")
    ap.add_argument("video")
    ap.add_argument("--out", help="결과 폴더(기본: projects/<영상 이름>/)")
    ap.add_argument("--model", default="small", help="tiny · base · small(기본) · medium · large-v3")
    ap.add_argument("--lang", default="ko", help="말하는 언어(ko · en · ja …)")
    ap.add_argument("--from", dest="t_from", type=float, default=0.0, help="이 초부터만")
    ap.add_argument("--to", dest="t_to", type=float, help="이 초까지만")
    ap.add_argument("--gpu", action="store_true", help="NVIDIA GPU 로(실패하면 CPU)")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    try:
        from faster_whisper import WhisperModel
    except ImportError:
        sys.exit("faster-whisper 가 없습니다 → python -m pip install faster-whisper")
    src = Path(a.video)
    if not src.exists():
        sys.exit(f"파일이 없습니다: {src}")
    outdir = Path(a.out) if a.out else Path.cwd() / "projects" / src.stem
    outdir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    audio = load_audio(src, a.t_from, a.t_to)
    off = a.t_from
    print(f"소리 {len(audio) / SR:.1f}초 · 모델 {a.model} · 언어 {a.lang}")

    def run(dev, ct):
        model = WhisperModel(a.model, device=dev, compute_type=ct); print(f"  장치 {dev}")
        segs, _ = model.transcribe(audio, language=a.lang, word_timestamps=True, vad_filter=True,
                                   condition_on_previous_text=False)
        out_segs, words = [], []
        for s in segs:                       # 실제 계산은 여기서 일어난다(GPU 라이브러리 문제도 여기서 난다)
            out_segs.append({"start": round(s.start + off, 2), "end": round(s.end + off, 2), "text": s.text.strip()})
            for w in s.words or []:
                if w.word.strip():
                    words.append({"s": round(w.start + off, 2), "e": round(w.end + off, 2), "w": w.word.strip()})
            print(f"  {s.start + off:7.1f}  {s.text.strip()}", flush=True)
        return out_segs, words

    try:
        out_segs, words = run("cuda", "float16") if a.gpu else run("cpu", "int8")
    except Exception as e:  # noqa: BLE001  NVIDIA 가 있어도 CUDA 라이브러리(cublas 등)가 없으면 여기서 실패 → CPU 로
        if not a.gpu:
            sys.exit(f"받아쓰기 실패: {e}")
        print(f"GPU 로 안 됨({type(e).__name__}) → CPU 로 다시 합니다"); out_segs, words = run("cpu", "int8")
    tag = f"_{a.t_from:g}-{a.t_to:g}" if (a.t_from or a.t_to is not None) else ""
    base = outdir / f"{src.stem}{tag}"
    meta = {"clip": src.stem, "src": str(src.resolve()), "lang": a.lang, "model": a.model,
            "range": [a.t_from, a.t_to], "segments": out_segs, "words": words}
    Path(f"{base}.words.json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    vtt = ["WEBVTT", ""] + [f"{ts(s['start'])} --> {ts(s['end'])}\n{s['text']}\n" for s in out_segs]
    Path(f"{base}.vtt").write_text("\n".join(vtt), encoding="utf-8")
    print(f"\n완료: {base}.words.json · {base}.vtt  (문장 {len(out_segs)} · 낱말 {len(words)} · {time.time() - t0:.0f}초 걸림)")
    if not words:
        print("⚠ 낱말이 하나도 없습니다 — 말소리가 없거나 언어(--lang)가 다를 수 있습니다.")
    print("다음: python transcript_md.py " + f"{base}.words.json  (문장 표 · 묶음 표 만들기)")


if __name__ == "__main__":
    main()
