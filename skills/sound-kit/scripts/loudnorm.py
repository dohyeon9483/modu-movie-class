"""소리 크기 맞추기 — 영상(또는 소리 파일)의 통합 크기를 목표 LUFS 로 맞춘 새 파일을 만든다(영상은 그대로 복사).

    python loudnorm.py exports/p.mp4 --target -14 --out exports/p_-14.mp4      # 쇼츠 · 릴스 −14 안팎
    python loudnorm.py exports/p.mp4 --target -16 --out exports/p_-16.mp4      # 강의 · 롱폼 −16 안팎

ffmpeg loudnorm 을 두 번 돈다(먼저 재고, 잰 값으로 맞춘다). 최고점은 −1.5 dBTP 아래로 누른다 —
최고점 때문에 목표까지 다 못 올리면 그만큼 덜 커진다(결과 숫자를 보고, 필요하면 효과음 · 튀는 소리를 먼저 줄인다).
원본은 덮어쓰지 않는다. 맞춘 뒤 _shared/loudcheck.py 로 다시 재서 결과를 알려 준다.
"""
import argparse
import json
import re
import subprocess
import sys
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
from loudcheck import loudnorm_stats  # noqa: E402


def main():
    ap = argparse.ArgumentParser(description="소리 크기 맞추기")
    ap.add_argument("src"); ap.add_argument("--out", required=True)
    ap.add_argument("--target", type=float, default=-14.0); ap.add_argument("--tp", type=float, default=-1.5)
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    src, out = Path(a.src), Path(a.out)
    if src.resolve() == out.resolve():
        sys.exit("결과를 다른 이름으로 주세요(원본을 덮어쓰지 않는다).")
    r = subprocess.run([ff.ffmpeg(), "-hide_banner", "-nostats", "-i", str(src), "-vn",
                        "-af", f"loudnorm=I={a.target}:TP={a.tp}:LRA=11:print_format=json", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"\{[^{}]*input_i[^{}]*\}", r.stderr, re.S)
    if not m:
        sys.exit("소리를 재지 못했습니다(소리 트랙이 없나요?)")
    s = json.loads(m.group(0))
    af = (f"loudnorm=I={a.target}:TP={a.tp}:LRA=11:measured_I={s['input_i']}:measured_TP={s['input_tp']}:"
          f"measured_LRA={s['input_lra']}:measured_thresh={s['input_thresh']}:offset={s['target_offset']}:linear=true")
    out.parent.mkdir(parents=True, exist_ok=True)
    video = src.suffix.lower() in {".mp4", ".mov", ".m4v", ".mkv", ".webm"}
    cmd = [ff.ffmpeg(), "-v", "error", "-y", "-i", str(src), "-af", af, "-ar", "48000"]
    cmd += (["-c:v", "copy", "-c:a", "aac", "-b:a", "192k"] if video else []) + [str(out)]
    subprocess.run(cmd, check=True)
    after = loudnorm_stats(out)
    print(f"{out}\n통합 크기 {float(s['input_i']):.1f} → {after['lufs']:.1f} LUFS (목표 {a.target:g}) · 최고점 {after['tp']:.1f} dBTP")
    print("숫자로만 확인했습니다 — 귀로 한 번 들어 보세요(조용한 영상을 크게 키우면 잡음도 커진다).")


if __name__ == "__main__":
    main()
