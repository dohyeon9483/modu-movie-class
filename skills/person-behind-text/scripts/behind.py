"""사람 뒤로 지나가는 큰 제목(text-behind-subject).

겹치는 순서:  원본 → 큰 제목 → 원본 × 사람 마스크(사람만 다시 얹음) → 자막
사람을 원본에서 다시 오려 얹기 때문에 가장자리 색이 어긋나지 않는다.

    python behind.py mask      영상.mp4 --model rvm_mobilenetv3_fp32.onnx --out work/mask.mkv     # 1) 사람 마스크 영상
    python behind.py masksheet 영상.mp4 work/mask.mkv --out work/mask_check.jpg                    # 2) 마스크 점검(빨강 덮기)
    python behind.py stills    영상.mp4 work/mask.mkv titles.json --times 1 2.5 4 --out work/stills.jpg   # 3) 정지컷으로 확인
    python behind.py compose   영상.mp4 work/mask.mkv titles.json --out work/draft.mp4 --scale 0.5          # 4) 저화질 시안
    python behind.py compose   영상.mp4 work/mask.mkv titles.json --out exports/결과.mp4                     # 5) 확정 뒤 완성본

마스크 만드는 방법(--backend)
  rvm       : Robust Video Matting(ONNX, onnxruntime). 앞 프레임을 기억해 프레임 사이 깜빡임이 적다. 모델은 공식 GitHub 배포본에서 받는다.
  mediapipe : MediaPipe 이미지 분할(셀피 분할 모델 .tflite). mediapipe 패키지 필요. [이 저장소에서는 시험하지 않음]
  synthetic : 시험용 — 가운데에 사람 모양 타원을 그린다(모델 없이 겹치기 단계만 확인할 때)
  다른 프로그램에서 뽑은 마스크(흑백 영상, 흰색 = 사람)도 그대로 compose 에 넣을 수 있다.
"""
import argparse
import io
import itertools
import json
import re
import shutil
import subprocess
import sys
import time
from functools import lru_cache
from pathlib import Path

import numpy as np
from PIL import Image, ImageColor, ImageDraw, ImageFont

# 윈도 콘솔(cp949)에서 -h · 한글 출력이 깨지지 않게
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass


# ------------------------------------------------------------------ ffmpeg 읽기 · 쓰기
def ffmpeg():
    exe = shutil.which("ffmpeg")
    if exe:
        return exe
    try:
        import imageio_ffmpeg
        return imageio_ffmpeg.get_ffmpeg_exe()
    except Exception:
        sys.exit("ffmpeg 를 찾지 못했습니다. ffmpeg 를 설치하거나 `pip install imageio-ffmpeg` 를 하세요.")


def probe(src):
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", str(src)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", r.stderr)
    if not m:
        sys.exit(f"영상을 읽지 못했습니다: {src}")
    fm = re.search(r"([\d.]+) fps", r.stderr)
    dm = re.search(r"Duration: (\d+):(\d+):([\d.]+)", r.stderr)
    dur = int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3)) if dm else 0.0
    return {"w": int(m.group(1)), "h": int(m.group(2)), "fps": float(fm.group(1)) if fm else 30.0, "dur": dur,
            "audio": "Audio:" in r.stderr}


def read_frames(src, w, h, t0=None, t1=None, gray=False, frames=None):
    cmd = [ffmpeg(), "-v", "error"]
    if t0:
        cmd += ["-ss", f"{t0:.3f}"]
    cmd += ["-i", str(src)]
    if t1 is not None:
        cmd += ["-t", f"{t1 - (t0 or 0):.3f}"]
    cmd += ["-vf", f"scale={w}:{h}"]
    if frames:
        cmd += ["-frames:v", str(frames)]
    cmd += ["-f", "rawvideo", "-pix_fmt", "gray" if gray else "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL if frames else None)
    size = w * h * (1 if gray else 3)
    try:
        while True:
            b = p.stdout.read(size)
            if len(b) < size:
                break
            a = np.frombuffer(b, np.uint8)
            yield a.reshape(h, w) if gray else a.reshape(h, w, 3)
    finally:
        p.stdout.close()
        p.wait()


def frame_at(src, w, h, t, gray=False):
    return next(read_frames(src, w, h, t0=t, gray=gray, frames=1), None)


# ------------------------------------------------------------------ 1) 마스크
def rvm_masks(frames, model, downsample, warm_frames):
    import onnxruntime as ort
    # 경로에 한글이 있어도 되도록 모델을 바이트로 읽어 넘긴다
    sess = ort.InferenceSession(Path(model).read_bytes(), providers=["CPUExecutionProvider"])
    rec = [np.zeros((1, 1, 1, 1), np.float32)] * 4
    ds = np.array([downsample], np.float32)

    def run(fr):
        nonlocal rec
        x = fr.astype(np.float32).transpose(2, 0, 1)[None] / 255
        _, pha, *rec = sess.run(None, {"src": x, "r1i": rec[0], "r2i": rec[1], "r3i": rec[2], "r4i": rec[3], "downsample_ratio": ds})
        return (pha[0, 0] * 255).clip(0, 255).astype(np.uint8)

    it = iter(frames)
    head = list(itertools.islice(it, max(0, warm_frames)))
    for fr in head:            # 앞 몇 프레임을 먼저 돌려 기억을 채운다(첫 프레임 마스크가 덜 익는 것 방지)
        run(fr)
    for fr in head:
        yield run(fr)
    for fr in it:
        yield run(fr)


def mediapipe_masks(frames, model, fps):
    # [시험하지 않음] MediaPipe Tasks 의 ImageSegmenter. 모델: 셀피 분할(selfie_segmenter.tflite 등)
    import mediapipe as mp
    from mediapipe.tasks.python import BaseOptions, vision
    opts = vision.ImageSegmenterOptions(base_options=BaseOptions(model_asset_buffer=Path(model).read_bytes()),
                                        running_mode=vision.RunningMode.VIDEO, output_confidence_masks=True,
                                        output_category_mask=False)
    with vision.ImageSegmenter.create_from_options(opts) as seg:
        for i, fr in enumerate(frames):
            res = seg.segment_for_video(mp.Image(image_format=mp.ImageFormat.SRGB, data=np.ascontiguousarray(fr)),
                                        int(i * 1000 / fps))
            ms = [m.numpy_view() for m in res.confidence_masks]
            person = ms[0] if len(ms) == 1 else 1 - ms[0]     # 여러 갈래 모델은 0번이 배경
            person = np.squeeze(person)
            yield (np.clip(person, 0, 1) * 255).astype(np.uint8)


def synthetic_masks(frames, w, h):
    yy, xx = np.mgrid[0:h, 0:w]
    for i, _ in enumerate(frames):
        cx = w / 2 + 0.05 * w * np.sin(i / 30)
        head = ((xx - cx) / (0.13 * w)) ** 2 + ((yy - 0.42 * h) / (0.09 * h)) ** 2 < 1
        body = ((xx - cx) / (0.33 * w)) ** 2 + ((yy - 0.95 * h) / (0.42 * h)) ** 2 < 1
        m = (head | body).astype(np.float32)
        img = Image.fromarray((m * 255).astype(np.uint8))
        yield np.asarray(img.resize((w // 4, h // 4)).resize((w, h), Image.BILINEAR))  # 가장자리를 살짝 부드럽게


def cmd_mask(a):
    info = probe(a.src)
    W, H, fps = info["w"], info["h"], info["fps"]
    mw, mh = int(round(W * a.mask_scale / 2)) * 2, int(round(H * a.mask_scale / 2)) * 2
    t0, t1 = a.t_from, a.t_to
    frames = read_frames(a.src, mw, mh, t0=t0, t1=t1)
    if a.backend == "rvm":
        if not a.model or not Path(a.model).exists():
            sys.exit("RVM 모델 파일(--model)이 없습니다. SKILL.md «필요한 것»의 받는 곳 · 라이선스를 확인하고 받으세요.")
        gen = rvm_masks(frames, a.model, a.downsample, int(round(a.warmup * fps)))
    elif a.backend == "mediapipe":
        if not a.model or not Path(a.model).exists():
            sys.exit("MediaPipe 분할 모델 파일(--model, .tflite)이 없습니다.")
        gen = mediapipe_masks(frames, a.model, fps)
    else:
        gen = synthetic_masks(frames, mw, mh)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    # 마스크는 흑백 무손실 영상(FFV1, .mkv)으로 — 프레임 수가 많아도 메모리를 안 먹는다
    enc = subprocess.Popen([ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "gray", "-s", f"{mw}x{mh}", "-r", f"{fps}",
                            "-i", "-", "-c:v", "ffv1", "-pix_fmt", "gray", str(out)], stdin=subprocess.PIPE)
    t_start, n, cover = time.time(), 0, []
    for m in gen:
        enc.stdin.write(np.ascontiguousarray(m).tobytes())
        cover.append(float((m > 127).mean()))
        n += 1
    enc.stdin.close()
    enc.wait()
    sec = time.time() - t_start
    meta = {"source": Path(a.src).name, "backend": a.backend, "frames": n, "fps": fps, "from": t0 or 0.0,
            "mask_size": [mw, mh], "seconds": round(sec, 1), "ms_per_frame": round(sec * 1000 / max(n, 1), 1),
            "person_area_mean": round(float(np.mean(cover)) if cover else 0, 3),
            "person_area_min": round(float(np.min(cover)) if cover else 0, 3)}
    Path(str(out) + ".json").write_text(json.dumps(meta, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"마스크 {n}프레임({mw}x{mh}) · {meta['seconds']}초 걸림(프레임당 {meta['ms_per_frame']}ms) · "
          f"사람 넓이 평균 {meta['person_area_mean'] * 100:.0f}% → {out}")
    if cover and min(cover) < 0.01:
        print("⚠ 사람이 거의 안 잡힌 프레임이 있다 — masksheet 로 확인하자.")


def mask_frames(mask, W, H, t0_mask=0.0, t_from=None, t_to=None):
    """마스크 영상을 원본 크기로 읽는다. 마스크가 원본의 어느 시각부터인지(t0_mask)를 맞춘다."""
    s = (t_from or 0.0) - t0_mask
    return read_frames(mask, W, H, t0=max(0.0, s) if s > 0 else None, t1=(t_to - t0_mask) if t_to else None, gray=True)


def mask_start(mask):
    p = Path(str(mask) + ".json")
    return json.loads(p.read_text(encoding="utf-8")).get("from", 0.0) if p.exists() else 0.0


# ------------------------------------------------------------------ 2) 마스크 점검
def cmd_masksheet(a):
    info = probe(a.src)
    t0m = mask_start(a.mask)
    minfo = probe(a.mask)
    tw = 360
    th = int(round(info["h"] * tw / info["w"] / 2)) * 2
    times = [t0m + minfo["dur"] * (i + 0.5) / a.count for i in range(a.count)]
    tiles = []
    for t in times:
        fr = frame_at(a.src, tw, th, t)
        m = frame_at(a.mask, tw, th, t - t0m, gray=True)
        if fr is None or m is None:
            continue
        al = m.astype(np.float32)[..., None] / 255
        img = fr.astype(np.float32)
        red = np.array([255, 40, 40], np.float32)
        img = img * (1 - 0.55 * al) + red * 0.55 * al                      # 사람 = 빨강 덮기
        edge = ((al > 0.06) & (al < 0.94))[..., 0]
        img[edge] = img[edge] * 0.3 + np.array([40, 255, 90]) * 0.7         # 반투명 가장자리 = 초록
        im = Image.fromarray(img.clip(0, 255).astype(np.uint8))
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 92, 20], fill=(0, 0, 0)); d.text((5, 4), f"{t:6.2f}s", fill=(255, 255, 255))
        tiles.append(im)
    save_sheet(tiles, a.out, cols=min(6, len(tiles)))
    print(f"마스크 점검 {len(tiles)}칸 → {a.out}  (빨강 = 사람으로 본 곳, 초록 = 반투명 가장자리)")
    print("볼 것: 머리카락 · 손 · 손에 든 물건이 빠지지 않았나, 의자 · 책장 같은 배경이 사람으로 잡히지 않았나, 첫 프레임이 덜 익지 않았나.")


def save_sheet(tiles, out, cols=4, pad=8):
    if not tiles:
        sys.exit("칸을 하나도 못 만들었습니다(시각 범위를 확인하세요).")
    tw, th = tiles[0].size
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * pad, rows * th + (rows + 1) * pad), (24, 24, 24))
    for i, im in enumerate(tiles):
        sheet.paste(im, (pad + (i % cols) * (tw + pad), pad + (i // cols) * (th + pad)))
    Path(out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out, quality=90)


# ------------------------------------------------------------------ 3) 제목 · 자막 그리기
FONT_CANDIDATES = [
    "C:/Windows/Fonts/malgunbd.ttf", "C:/Windows/Fonts/malgun.ttf",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc", "/Library/Fonts/AppleGothic.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Black.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
]


@lru_cache(maxsize=8)
def font_bytes(path):
    cands = [path] if path else FONT_CANDIDATES
    for c in cands:
        if c and Path(c).exists():
            return Path(c).read_bytes()     # 한글 경로라도 되게 바이트로 읽는다
    sys.exit("한글 글꼴을 못 찾았습니다. titles.json 의 \"font\" 나 --font 에 글꼴 파일(.ttf · .otf) 경로를 주세요.")


@lru_cache(maxsize=64)
def font(path, size):
    return ImageFont.truetype(io.BytesIO(font_bytes(path)), max(8, int(size)))


def ease_out(x):
    x = min(max(x, 0.0), 1.0)
    return 1 - (1 - x) ** 3


def ease_in(x):
    x = min(max(x, 0.0), 1.0)
    return x ** 3


def draw_titles(spec, t, W, H, k, font_path):
    """큰 제목 층(RGBA). k = 출력 배율(--scale). 좌표 · 크기는 1080x1920 같은 기준 크기 값."""
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    for tt in spec.get("titles", []):
        s, e = tt["start"], tt["end"]
        ein, eout = tt.get("enter_sec", 0.6), tt.get("exit_sec", 0.5)
        if not (s <= t <= e + eout):
            continue
        u = t - s
        size = tt.get("size", 400) * k
        scale, alpha, dx, dy = 1.0, 1.0, 0.0, 0.0
        enter, exit_ = tt.get("enter", "fade"), tt.get("exit", "fade")
        p_in = ease_out(u / ein) if ein > 0 else 1
        if enter == "fade":
            alpha = p_in
        elif enter == "slide-left":           # 오른쪽 밖에서 들어온다
            dx = (1 - p_in) * W
        elif enter == "slide-right":
            dx = -(1 - p_in) * W
        elif enter == "slide-up":
            dy = (1 - p_in) * H * 0.3; alpha = min(1, u / max(ein, 1e-3) * 2)
        elif enter == "drop":                 # 크게 나타나 쿵 내려앉는다
            scale = 1.35 - 0.35 * p_in; alpha = min(1, u / 0.15)
        dx += -tt.get("drift", 0) * u * k     # 머무는 동안 천천히 흐름(px/초)
        if t > e:
            q = ease_in((t - e) / eout) if eout > 0 else 1
            if exit_ == "fade":
                alpha *= 1 - q
            elif exit_ == "slide-left":
                dx -= q * W * 1.2
            elif exit_ == "slide-right":
                dx += q * W * 1.2
            elif exit_ == "cut":
                alpha = 0
        if alpha <= 0.01:
            continue
        f = font(tt.get("font") or font_path, size * scale)
        text = tt["text"]
        tw = f.getlength(text)
        x = tt.get("x", "center")
        x = (W - tw) / 2 if x == "center" else float(x) * k
        y = tt.get("y", 170) * k + size * (1 - scale) / 2
        col = ImageColor.getrgb(tt.get("color", "#FFFFFF"))
        one = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        ImageDraw.Draw(one).text((x + dx, y + dy), text, font=f, fill=col + (int(255 * alpha),))
        layer = Image.alpha_composite(layer, one)
    return layer


def draw_captions(spec, t, W, H, k, font_path):
    layer = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(layer)
    cs = spec.get("caption_style", {})
    for c in spec.get("captions", []):
        if not (c["start"] <= t < c["end"]):
            continue
        f = font(cs.get("font") or font_path, cs.get("size", 64) * k)
        tw = f.getlength(c["text"])
        y = cs.get("y", 1380) * k
        pad = 18 * k
        x = (W - tw) / 2
        bbox = d.textbbox((x, y), c["text"], font=f)
        d.rounded_rectangle([bbox[0] - pad, bbox[1] - pad, bbox[2] + pad, bbox[3] + pad], radius=int(14 * k),
                            fill=ImageColor.getrgb(cs.get("box", "#000000")) + (int(255 * cs.get("box_alpha", 0.6)),))
        d.text((x, y), c["text"], font=f, fill=ImageColor.getrgb(cs.get("color", "#FFFFFF")))
    return layer


def compose_frame(fr, m, spec, t, k, font_path, front=False):
    """원본 → 제목 → 원본×마스크 → 자막. front=True 면 비교용으로 제목을 사람 앞에."""
    H, W = fr.shape[:2]
    base = Image.fromarray(fr).convert("RGBA")
    title = draw_titles(spec, t, W, H, k, font_path)
    out = Image.alpha_composite(base, title)
    if not front:
        person = Image.fromarray(fr).convert("RGBA")
        person.putalpha(Image.fromarray(m))
        out = Image.alpha_composite(out, person)
    out = Image.alpha_composite(out, draw_captions(spec, t, W, H, k, font_path))
    return out.convert("RGB")


def out_size(info, spec, scale):
    base_w = spec.get("base_width", 1080)
    W = int(round(info["w"] * scale / 2)) * 2
    H = int(round(info["h"] * scale / 2)) * 2
    return W, H, W / base_w          # k: 기준 폭(1080) 대비 배율


# ------------------------------------------------------------------ 4) 정지컷 · 합성
def cmd_stills(a):
    spec = json.loads(Path(a.titles).read_text(encoding="utf-8"))
    info = probe(a.src)
    W, H, k = out_size(info, spec, a.scale)
    t0m = mask_start(a.mask)
    tiles = []
    for t in a.times:
        fr = frame_at(a.src, W, H, t)
        m = frame_at(a.mask, W, H, t - t0m, gray=True)
        if fr is None or m is None:
            print(f"· {t}초: 프레임 없음(마스크 범위 밖?)")
            continue
        im = compose_frame(fr, m, spec, t, k, a.font or spec.get("font"), front=a.front)
        d = ImageDraw.Draw(im)
        d.rectangle([0, 0, 110, 24], fill=(0, 0, 0)); d.text((6, 6), f"{t:6.2f}s", fill=(255, 255, 255))
        tiles.append(im)
    save_sheet(tiles, a.out, cols=min(a.cols, len(tiles)))
    print(f"정지컷 {len(tiles)}장 → {a.out}" + ("  (비교용: 제목이 사람 앞)" if a.front else ""))


def cmd_compose(a):
    spec = json.loads(Path(a.titles).read_text(encoding="utf-8"))
    info = probe(a.src)
    W, H, k = out_size(info, spec, a.scale)
    t0m = mask_start(a.mask)
    minfo = probe(a.mask)
    t_from = a.t_from if a.t_from is not None else t0m
    t_to = a.t_to if a.t_to is not None else min(info["dur"], t0m + minfo["dur"])
    fps = info["fps"]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cmd = [ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-r", f"{fps}", "-i", "-",
           "-ss", f"{t_from:.3f}", "-t", f"{t_to - t_from:.3f}", "-i", str(a.src), "-map", "0:v", "-map", "1:a?",
           "-c:v", "libx264", "-preset", "veryfast", "-crf", str(a.crf), "-pix_fmt", "yuv420p",
           "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    start, n = time.time(), 0
    fonts = a.font or spec.get("font")
    for i, (fr, m) in enumerate(zip(read_frames(a.src, W, H, t0=t_from, t1=t_to),
                                    mask_frames(a.mask, W, H, t0m, t_from, t_to))):
        enc.stdin.write(compose_frame(fr, m, spec, t_from + i / fps, k, fonts, front=a.front).tobytes())
        n += 1
    enc.stdin.close()
    enc.wait()
    print(f"{n}프레임 · {n / fps:.1f}초 · {W}x{H} · {time.time() - start:.0f}초 걸림 → {out}")


def main():
    ap = argparse.ArgumentParser(description="사람 뒤로 지나가는 큰 제목")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("mask"); p.add_argument("src"); p.add_argument("--out", default="mask.mkv")
    p.add_argument("--backend", choices=["rvm", "mediapipe", "synthetic"], default="rvm"); p.add_argument("--model")
    p.add_argument("--from", dest="t_from", type=float); p.add_argument("--to", dest="t_to", type=float)
    p.add_argument("--mask-scale", type=float, default=1.0, help="마스크 크기(원본 대비). 0.5 면 빠르지만 가장자리가 거칠다")
    p.add_argument("--downsample", type=float, default=0.4, help="RVM 내부 축소 비율(1080p 세로면 0.4 안팎)")
    p.add_argument("--warmup", type=float, default=1.0, help="RVM 첫 프레임을 익히려고 먼저 돌릴 길이(초)")
    p = sub.add_parser("masksheet"); p.add_argument("src"); p.add_argument("mask"); p.add_argument("--out", default="mask_check.jpg")
    p.add_argument("--count", type=int, default=12)
    for name in ("stills", "compose"):
        p = sub.add_parser(name); p.add_argument("src"); p.add_argument("mask"); p.add_argument("titles")
        p.add_argument("--out", default="stills.jpg" if name == "stills" else "behind.mp4")
        p.add_argument("--scale", type=float, default=0.5 if name == "stills" else 1.0)
        p.add_argument("--font"); p.add_argument("--front", action="store_true", help="비교용: 제목을 사람 앞에")
        if name == "stills":
            p.add_argument("--times", type=float, nargs="+", required=True); p.add_argument("--cols", type=int, default=4)
        else:
            p.add_argument("--from", dest="t_from", type=float); p.add_argument("--to", dest="t_to", type=float)
            p.add_argument("--crf", type=int, default=18)
    a = ap.parse_args()
    {"mask": cmd_mask, "masksheet": cmd_masksheet, "stills": cmd_stills, "compose": cmd_compose}[a.cmd](a)


if __name__ == "__main__":
    main()
