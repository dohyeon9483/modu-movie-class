"""효과음 · 배경음악을 시각표대로 한 트랙에 — 효과음만 wav 로 뽑거나, 영상 소리 위에 섞는다(섞기 전후 크기 비교까지).

    python sfx_track.py projects/p/sfx.json --dur 15 --out projects/p/sfx.wav                  # 효과음만(render_html.py --audio 로 붙인다)
    python sfx_track.py projects/p/sfx.json --base exports/p.mp4 --out exports/p_sfx.mp4       # 영상 소리 위에 섞기(영상은 그대로 복사)
    python sfx_track.py projects/p/sfx.json --music assets/bed.wav --music-lufs -32 --base exports/p.mp4 --out exports/p_sfx.mp4
    python sfx_track.py projects/p/sfx.json --music projects/p/bed.wav --music-lufs -20 --layer projects/p/ambience.wav:0.5 --dur 18 --out projects/p/audio.wav
        → 말 없는 그래픽 시안의 소리 한 벌. 시안 index.html 에 window.AUDIO = "audio.wav" 를 두면 편집실이 화면과 같이 재생하고,
          html-render 가 mp4 를 뽑을 때 그대로 붙인다.

시각표(sfx.json): [{"t": 1.20, "name": "pop", "gain": 0.8}, {"t": 3.0, "name": "check"}]
  또는 {"vol": 0.22, "events": [...]} — name 은 _shared/sfx.py 의 소리 이름(python ../../_shared/sfx.py --list).
  gain 은 소리마다 곱하는 값(기본 1), vol 은 전체 크기(기본 0.22 — 말을 가리지 않는 크기). 키우기보다 줄이기.
  같은 자리 0.12초 안에 두 소리가 겹치면 뒤 것은 버린다(소리가 뭉개지지 않게).

--base 로 섞으면 섞기 전후의 통합 크기(LUFS) 를 재서 알려 준다. 차이가 0.1 LUFS 를 넘으면 효과음이 큰 편(말 있는 영상일 때).
배경음악은 --music-lufs(기본 −32, 말보다 한참 작게. 말 없는 영상이면 −20 안팎)로 맞추고 끝 2초를 줄여 끝낸다. 받은 음악이면 사용 조건을 assets/출처.md 에.
--layer 파일[:크기] 는 이미 만든 소리(장면 소리 · 바람 소리처럼 Claude 가 코드로 합성한 wav)를 0초부터 그대로 더한다. 여러 번 줄 수 있다.
결과는 새 파일로만 쓴다(원본을 덮어쓰지 않는다).
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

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
from sfx import SR, mix, write_wav, SOUNDS, LOUD, DEFAULT_VOL  # noqa: E402
from loudcheck import loudnorm_stats  # noqa: E402


def music_bed(src, dur, lufs, fade=2.0):
    raw = subprocess.run([ff.ffmpeg(), "-nostdin", "-v", "error", "-t", f"{dur:.3f}", "-i", str(src),
                          "-af", f"loudnorm=I={lufs}:TP=-3:LRA=11,afade=t=in:d=0.4,afade=t=out:st={max(0, dur - fade):.3f}:d={fade}",
                          "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"], capture_output=True, check=True).stdout
    return np.frombuffer(raw, np.float32).reshape(-1, 2)


def main():
    ap = argparse.ArgumentParser(description="효과음 · 배경음악 트랙")
    ap.add_argument("events", help="시각표 json")
    ap.add_argument("--out", required=True, help="결과(wav · m4a · mp4). --base 가 영상이면 mp4")
    ap.add_argument("--base", help="섞을 바탕 영상 · 소리(그 소리 위에 섞는다)")
    ap.add_argument("--dur", type=float, help="길이(초). 없으면 --base 길이 또는 마지막 소리 + 1초")
    ap.add_argument("--vol", type=float, help=f"효과음 전체 크기(기본 {DEFAULT_VOL})")
    ap.add_argument("--music", help="배경음악 파일(music_synth.py 로 만든 것 또는 사용 허락이 분명한 것)")
    ap.add_argument("--music-lufs", type=float, default=-32, help="배경음악 크기(LUFS). 말 있는 영상 −32 안팎")
    ap.add_argument("--layer", action="append", default=[], help="더할 소리 파일[:크기] (장면 소리 등, 여러 번)")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    d = json.loads(Path(a.events).read_text(encoding="utf-8"))
    evs = d["events"] if isinstance(d, dict) else d
    vol = a.vol if a.vol is not None else (d.get("vol", DEFAULT_VOL) if isinstance(d, dict) else DEFAULT_VOL)
    names = set(SOUNDS + LOUD)
    bad = [e["name"] for e in evs if e["name"] not in names]
    if bad:
        sys.exit(f"없는 소리 이름: {sorted(set(bad))} — python sfx.py --list 로 확인")
    base = Path(a.base) if a.base else None
    dur = a.dur or (ff.duration(base) if base else max([e["t"] for e in evs] or [0]) + 1.0)
    trk = np.zeros((int(SR * (dur + 1)), 2), np.float32)
    trk = mix(trk, [(e["t"], e["name"], e.get("gain", 1.0)) for e in evs], vol)
    if a.music:
        bed = music_bed(a.music, dur, a.music_lufs); k = min(len(trk), len(bed)); trk[:k] += bed[:k]
    for lay in a.layer:
        path, _, g = lay.rpartition(":") if not Path(lay).exists() else (lay, "", "")
        raw = subprocess.run([ff.ffmpeg(), "-nostdin", "-v", "error", "-t", f"{dur:.3f}", "-i", path, "-f", "f32le", "-ac", "2", "-ar", str(SR), "-"],
                             capture_output=True, check=True).stdout
        y = np.frombuffer(raw, np.float32).reshape(-1, 2) * float(g or 1); k = min(len(trk), len(y)); trk[:k] += y[:k]
    peak = float(np.abs(trk).max()) if len(trk) else 0
    trk = np.clip(trk[:int(SR * dur)], -1, 1)
    print("시각표(화면의 사건 시각과 맞는지 대조):")
    for e in sorted(evs, key=lambda e: e["t"]):
        print(f"  {e['t']:7.2f}s  {e['name']:<10} 크기 {e.get('gain', 1.0) * vol:.2f}")
    if peak >= 1:
        print(f"⚠ 섞은 소리가 1 을 넘어 잘림(최고 {peak:.2f}) — --vol · gain · --music-lufs 를 줄이기")
    out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
    if base and base.resolve() == out.resolve():
        sys.exit("결과를 바탕 파일과 다른 이름으로 주세요(원본을 덮어쓰지 않는다).")
    if not base:
        wav = out if out.suffix.lower() == ".wav" else out.with_suffix(".tmp.wav")
        write_wav(wav, trk)
        if wav != out:
            subprocess.run([ff.ffmpeg(), "-v", "error", "-y", "-i", str(wav), "-b:a", "192k", str(out)], check=True); wav.unlink()
        print(f"{out}  ({dur:.2f}초 · 소리 {len(evs)}개 · 크기 {vol:g}" + (" · 배경음악" if a.music else "") + ")")
        return
    wav = out.with_name("_sfx_track.wav"); write_wav(wav, trk)
    is_video = base.suffix.lower() in {".mp4", ".mov", ".m4v", ".mkv", ".webm"}
    cmd = [ff.ffmpeg(), "-v", "error", "-y", "-i", str(base), "-i", str(wav), "-filter_complex",
           "[0:a][1:a]amix=inputs=2:normalize=0:duration=first[a]"]
    cmd += (["-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k"] if is_video else ["-map", "[a]"]) + [str(out)]
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    wav.unlink(missing_ok=True)
    if r.returncode:
        sys.exit("섞지 못했습니다(바탕에 소리 트랙이 없나요?):\n" + r.stderr[-400:])
    before, after = loudnorm_stats(base), loudnorm_stats(out)
    diff = after["lufs"] - before["lufs"]
    print(f"{out}  ({dur:.2f}초 · 소리 {len(evs)}개 · 크기 {vol:g}" + (" · 배경음악" if a.music else "") + ")")
    print(f"통합 크기 {before['lufs']:.1f} → {after['lufs']:.1f} LUFS ({diff:+.2f}) · 최고점 {after['tp']:.1f} dBTP"
          + ("  ⚠ 0.1 넘게 커짐 — 말 있는 영상이면 효과음 · 음악이 큰 편(--vol 을 줄이기)" if diff > .1 else "  ✓ 0.1 안"))
    print("숫자로만 확인했습니다 — 마지막에는 귀로 들어 보세요.")


if __name__ == "__main__":
    main()
