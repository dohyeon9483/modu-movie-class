"""ffmpeg 찾기 · 인코더 고르기 — 모든 도구가 같이 쓴다.

- ffmpeg 이 PATH 에 없으면 pip 패키지 imageio-ffmpeg 에 들어 있는 ffmpeg 를 쓴다.
- 인코더는 실제로 짧게 인코딩해 보고 되는 것을 고른다: NVIDIA → h264_nvenc, 맥 → h264_videotoolbox, 그 밖 → libx264.
  환경 변수 KIT_ENCODER 로 강제할 수 있다(예: KIT_ENCODER=libx264).
"""
import os
import shutil
import subprocess
import sys
from functools import lru_cache

ENC_ARGS = {
    "h264_nvenc": ["-c:v", "h264_nvenc", "-cq", "19", "-preset", "p5"],
    "h264_videotoolbox": ["-c:v", "h264_videotoolbox", "-b:v", "10M"],
    "libx264": ["-c:v", "libx264", "-preset", "veryfast", "-crf", "18"],
}


@lru_cache(maxsize=None)
def ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("ffmpeg 를 찾지 못했습니다. ffmpeg 를 설치하거나 `pip install imageio-ffmpeg` 를 하세요.")


@lru_cache(maxsize=None)
def ffprobe():
    """ffprobe 는 없을 수도 있다(imageio-ffmpeg 에는 없음) — 없으면 None."""
    return shutil.which("ffprobe")


def duration(path):
    """영상·소리 길이(초). ffprobe 가 없으면 PyAV 로 잰다."""
    if ffprobe():
        out = subprocess.run([ffprobe(), "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                             capture_output=True, text=True).stdout.strip()
        if out:
            return float(out)
    import av
    with av.open(str(path)) as c:
        return float(c.duration / 1e6) if c.duration else 0.0


@lru_cache(maxsize=None)
def encoder():
    forced = os.environ.get("KIT_ENCODER")
    if forced:
        return forced
    order = ["h264_videotoolbox", "libx264"] if sys.platform == "darwin" else ["h264_nvenc", "libx264"]
    for enc in order:
        r = subprocess.run([ffmpeg(), "-v", "error", "-f", "lavfi", "-i", "color=c=black:s=256x256:d=0.2",
                            *ENC_ARGS[enc][:2], "-f", "null", "-"], capture_output=True)
        if r.returncode == 0:
            return enc
    return "libx264"


def enc_args():
    return ENC_ARGS.get(encoder(), ["-c:v", encoder()])
