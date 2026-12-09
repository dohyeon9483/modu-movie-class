"""가로 영상 → 세로 9:16. 얼굴을 따라 자르는 칸을 부드럽게 옮긴다(얼굴이 없으면 가운데).

    python reframe.py track  원본.mp4 --out track.json            # 1) 얼굴 위치 재기(초당 4장)
    python reframe.py sheet  원본.mp4 track.json --out 점검.jpg    # 2) 원본 위에 자르는 칸을 그려 한 장에(확인용)
    python reframe.py render 원본.mp4 track.json --out 세로.mp4 --scale 0.5 --from 10 --to 25   # 3) 짧게 · 작게 시안
    python reframe.py render 원본.mp4 track.json --out 세로.mp4    # 4) 확정 뒤 1080x1920 완성본
    python reframe.py auto   원본.mp4 --out 세로.mp4               # 1 + 4 한 번에

얼굴 검출기(--detector)
  auto  : haar 가 되면 haar, 아니면 yunet(모델 파일을 --yunet 으로 줬을 때), 둘 다 안 되면 none
  haar  : OpenCV 에 들어 있는 기본 얼굴 검출기(opencv-python 4.x 에 들어 있음. 일부 5.x 빌드에는 없다)
  yunet : OpenCV 의 FaceDetectorYN + YuNet 모델(onnx). 모델은 opencv_zoo 저장소에서 받는다(MIT 라이선스, 받기 전에 확인)
  none  : 검출 없이 가운데(또는 --center-x 값)로 자른다

Windows 에서 겪는 문제와 대처(코드에 반영됨)
  - OpenCV 가 한글 · 띄어쓰기 경로의 검출기 파일(xml · onnx)을 못 연다 → 파일 내용을 메모리로 읽어 넘기고,
    그래도 안 되면 영어 경로 임시 폴더로 복사해서 연다.
  - 영상도 한글 경로면 OpenCV 로 못 여는 경우가 있다 → 영상은 ffmpeg 로 읽는다(경로 문제 없음).
  - 장면 전환(컷)에서는 따라가기를 끊고 새 자리로 바로 옮긴다(이전 얼굴 자리에서 미끄러져 오지 않게).
"""
import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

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


# ------------------------------------------------------------------ ffmpeg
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
    """폭 · 높이 · fps · 길이 · 소리 있음. ffprobe 없이 ffmpeg 출력만 읽는다."""
    r = subprocess.run([ffmpeg(), "-hide_banner", "-i", str(src)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    err = r.stderr
    m = re.search(r"Video:.*?(\d{2,5})x(\d{2,5})", err)
    if not m:
        sys.exit(f"영상을 읽지 못했습니다: {src}")
    w, h = int(m.group(1)), int(m.group(2))
    fm = re.search(r"([\d.]+) fps", err)
    fps = float(fm.group(1)) if fm else 30.0
    dm = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    dur = int(dm.group(1)) * 3600 + int(dm.group(2)) * 60 + float(dm.group(3)) if dm else 0.0
    rot = re.search(r"rotate\s*:\s*(-?\d+)|rotation of (-?[\d.]+)", err)
    if rot:
        ang = abs(int(float(rot.group(1) or rot.group(2))))
        if ang in (90, 270):
            w, h = h, w      # 휴대폰 세로 촬영본: ffmpeg 가 돌려서 내보낸다
    return {"w": w, "h": h, "fps": fps, "dur": dur, "audio": "Audio:" in err}


def read_frames(src, w, h, fps=None, gray=False, t0=None, t1=None, frames=None):
    """ffmpeg 로 프레임을 차례로 읽는다(fps 를 주면 그 빈도로 솎아서)."""
    cmd = [ffmpeg(), "-v", "error"]
    if t0 is not None:
        cmd += ["-ss", f"{t0:.3f}"]
    cmd += ["-i", str(src)]
    if t1 is not None:
        cmd += ["-t", f"{t1 - (t0 or 0):.3f}"]
    vf = [f"fps={fps}"] if fps else []
    vf.append(f"scale={w}:{h}")
    cmd += ["-vf", ",".join(vf)]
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


# ------------------------------------------------------------------ 얼굴 검출기
def _ascii_dir():
    for d in (tempfile.gettempdir(), os.environ.get("PUBLIC", ""), "C:/temp", "/tmp"):
        if d and d.isascii():
            try:
                Path(d).mkdir(parents=True, exist_ok=True)
                return Path(d)
            except Exception:
                continue
    return Path(tempfile.gettempdir())


def make_haar():
    import cv2
    if not hasattr(cv2, "CascadeClassifier"):
        return None, "이 OpenCV 에는 기본 얼굴 검출기(Haar)가 없다(5.x 일부 빌드). `pip install \"opencv-python-headless<5\"` 또는 --detector yunet"
    base = getattr(getattr(cv2, "data", None), "haarcascades", "")
    xml = Path(base) / "haarcascade_frontalface_default.xml" if base else None
    if not xml or not xml.exists():
        return None, "Haar 검출기 파일(haarcascade_frontalface_default.xml)이 없다"
    clf = cv2.CascadeClassifier()
    try:  # 1) 파일 내용을 메모리로 — 경로 문제를 아예 피한다
        fs = cv2.FileStorage(xml.read_text(encoding="utf-8"), cv2.FILE_STORAGE_READ | cv2.FILE_STORAGE_MEMORY)
        ok = clf.read(fs.getFirstTopLevelNode())
    except Exception:
        ok = False
    if not ok or clf.empty():  # 2) 영어 경로 임시 폴더로 복사해서 연다
        tmp = _ascii_dir() / "reframe_haar_face.xml"
        shutil.copy(xml, tmp)
        clf = cv2.CascadeClassifier(str(tmp))
    if clf.empty():
        return None, "Haar 검출기 파일을 열지 못했다"

    def detect(g):
        faces = clf.detectMultiScale(g, 1.1, 6, minSize=(max(24, g.shape[0] // 20),) * 2)
        return [tuple(map(float, f)) for f in faces]
    return detect, "haar"


def make_yunet(model, w, h):
    import cv2
    if not hasattr(cv2, "FaceDetectorYN"):
        return None, "이 OpenCV 에는 FaceDetectorYN 이 없다(4.5.4 이상 필요)"
    if not model or not Path(model).exists():
        return None, "YuNet 모델 파일이 없다(--yunet 경로)"
    det = None
    try:  # 1) 메모리로 넘기기
        buf = np.frombuffer(Path(model).read_bytes(), np.uint8)
        det = cv2.FaceDetectorYN.create("onnx", buf, np.array([], np.uint8), (w, h), 0.7, 0.3, 50)
    except Exception:
        det = None
    if det is None:  # 2) 영어 경로로 복사
        tmp = _ascii_dir() / "reframe_yunet.onnx"
        shutil.copy(model, tmp)
        det = cv2.FaceDetectorYN.create(str(tmp), "", (w, h), 0.7, 0.3, 50)

    def detect(g):
        bgr = cv2.cvtColor(g, cv2.COLOR_GRAY2BGR)
        _, faces = det.detect(bgr)
        return [tuple(map(float, f[:4])) for f in faces] if faces is not None else []
    return detect, "yunet"


def make_detector(kind, yunet_model, w, h):
    notes = []
    try:
        import cv2  # noqa: F401
    except Exception:
        return None, "none", ["OpenCV 가 없다(`pip install \"opencv-python-headless<5\"`) — 가운데로 자른다"]
    order = {"auto": ["haar", "yunet"], "haar": ["haar"], "yunet": ["yunet"], "none": []}[kind]
    for k in order:
        det, msg = make_haar() if k == "haar" else make_yunet(yunet_model, w, h)
        if det:
            return det, k, notes
        notes.append(f"{k}: {msg}")
    if kind != "none":
        notes.append("얼굴 검출기를 못 써서 가운데로 자른다")
    return None, "none", notes


# ------------------------------------------------------------------ 따라가기(부드럽게)
def gauss_smooth(x, sigma):
    """지연 없는 가우스 평활. 끝은 «점 대칭»으로 이어 붙여서 움직이던 방향이 끝에서 꺾이지 않게 한다."""
    n = len(x)
    if n < 3 or sigma <= 0:
        return x.copy()
    pad = int(min(n - 1, max(1, round(3 * sigma))))
    left = 2 * x[0] - x[pad:0:-1]
    right = 2 * x[-1] - x[-2:-pad - 2:-1]
    xp = np.concatenate([left, x, right])
    k = np.arange(-int(3 * sigma) - 1, int(3 * sigma) + 2)
    g = np.exp(-0.5 * (k / sigma) ** 2)
    g /= g.sum()
    y = np.convolve(xp, g, mode="same")
    return y[pad:pad + n]


def smooth_track(ts, raw, cuts, sfps, default, med_sec=1.0, tau=0.8):
    """raw: 시각별 [cx, cy, size] 또는 None. 컷(cuts: 표본 번호) 사이 구간마다 따로
    ① 놓친 곳을 앞뒤 값으로 메우고 ② 1초 중앙값으로 튀는 값을 지우고 ③ 가우스 평활(지연 없음)로 흔들림을 없앤다."""
    out = np.zeros((len(ts), 3))
    bounds = [0] + sorted(c for c in cuts if 0 < c < len(ts)) + [len(ts)]
    for a, b in zip(bounds[:-1], bounds[1:]):
        seg = raw[a:b]
        found = [r for r in seg if r is not None]
        if not found:
            out[a:b] = default
            continue
        filled, last = [], found[0]
        for r in seg:
            last = r if r is not None else last
            filled.append(last)
        arr = np.array(filled, float)
        win = max(1, int(round(med_sec * sfps / 2)))
        med = np.array([np.median(arr[max(0, k - win):k + win + 1], axis=0) for k in range(len(arr))])
        out_seg = np.empty_like(med)
        for c in range(med.shape[1]):
            out_seg[:, c] = gauss_smooth(med[:, c], tau * sfps)
        sm = out_seg
        out[a:b] = sm
    return out


def crop_box(cx, cy, W, H, out_ratio, zoom, headroom):
    """원본(W x H)에서 세로 비율(out_ratio = 폭/높이)로 자를 칸 (x0, y0, cw, ch)."""
    ch = H / zoom
    cw = ch * out_ratio
    if cw > W:                       # 원본이 이미 좁으면(세로 영상) 폭에 맞춘다
        cw = W
        ch = cw / out_ratio
    x0 = float(np.clip(cx - cw / 2, 0, W - cw))
    y0 = float(np.clip(cy - ch * headroom, 0, H - ch)) if ch < H else 0.0
    return x0, y0, cw, ch


# ------------------------------------------------------------------ 명령: track
def cmd_track(a):
    info = probe(a.src)
    W, H = info["w"], info["h"]
    sw = min(960, W)
    sh = int(round(H * sw / W / 2)) * 2
    k = W / sw
    det, used, notes = make_detector(a.detector, a.yunet, sw, sh)
    for n in notes:
        print("·", n)
    t0 = time.time()
    ts, raw, cuts, prev = [], [], [], None
    for i, g in enumerate(read_frames(a.src, sw, sh, fps=a.fps, gray=True)):
        ts.append(i / a.fps)
        if prev is not None:                       # 장면 전환: 밝기 분포가 크게 바뀌면 컷
            h1 = np.histogram(prev, 32, (0, 255))[0] / prev.size
            h2 = np.histogram(g, 32, (0, 255))[0] / g.size
            if np.abs(h1 - h2).sum() > a.cut_threshold:
                cuts.append(i)
        prev = g
        faces = det(g) if det else []
        if faces:
            if raw and raw[-1] is not None and (not cuts or cuts[-1] != i):   # 여러 명이면 앞 얼굴과 가깝고 큰 쪽
                px, py, _ = raw[-1]
                score = lambda f: f[2] * f[3] / (1 + ((f[0] + f[2] / 2) * k - px) ** 2 / (W * 0.15) ** 2)
            else:
                score = lambda f: f[2] * f[3]
            x, y, w, h = max(faces, key=score)
            raw.append([(x + w / 2) * k, (y + h / 2) * k, w * k])
        else:
            raw.append(None)
    if not ts:
        sys.exit("프레임을 하나도 읽지 못했습니다.")
    default = [a.center_x * W if a.center_x is not None else W / 2, H * 0.4, 0]
    sm = smooth_track(ts, raw, cuts, a.fps, default, a.median, a.tau)
    missed = sum(1 for r in raw if r is None)
    res = {"source": Path(a.src).name, "width": W, "height": H, "fps_source": info["fps"], "duration": info["dur"],
           "fps_sample": a.fps, "detector": used, "t": [round(x, 3) for x in ts],
           "cx": [round(v, 1) for v in sm[:, 0]], "cy": [round(v, 1) for v in sm[:, 1]], "size": [round(v, 1) for v in sm[:, 2]],
           "found": [r is not None for r in raw], "cuts_sec": [round(ts[c], 3) for c in cuts],
           "missed": missed, "missed_ratio": round(missed / len(ts), 3), "sec": round(time.time() - t0, 1), "notes": notes}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
    print(f"검출기 {used} · 표본 {len(ts)}장 · 얼굴 못 찾음 {missed}장({res['missed_ratio'] * 100:.0f}%) · 컷 {len(cuts)}곳 · {res['sec']}초")
    if used != "none":
        print(f"얼굴 가로 위치 {sm[:, 0].min():.0f}~{sm[:, 0].max():.0f}px (원본 폭 {W})")
    if missed / len(ts) > 0.3:
        print("⚠ 얼굴을 못 찾은 장면이 많다 — 점검 시트로 자르는 칸이 맞는지 꼭 보자(옆모습 · 작은 얼굴 · 어두운 화면).")
    print("저장:", a.out)
    return res


def load_track(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def center_at(tr, t):
    return float(np.interp(t, tr["t"], tr["cx"])), float(np.interp(t, tr["t"], tr["cy"]))


def jump_safe_center(tr, t):
    """컷이 있는 표본 사이에서는 보간하지 않는다(앞 장면 자리에서 미끄러져 오지 않게). 컷은 두 표본 사이 가운데로 본다."""
    ts = tr["t"]
    cuts = set(tr.get("cuts_sec", []))
    k = int(np.searchsorted(ts, t))
    if cuts and 0 < k < len(ts) and ts[k] in cuts:
        j = k if t >= (ts[k - 1] + ts[k]) / 2 else k - 1
        return float(tr["cx"][j]), float(tr["cy"][j])
    return center_at(tr, t)


# ------------------------------------------------------------------ 명령: sheet
def cmd_sheet(a):
    from PIL import Image, ImageDraw
    tr = load_track(a.track)
    W, H = tr["width"], tr["height"]
    dur = tr["t"][-1]
    n = a.count
    times = [dur * (i + 0.5) / n for i in range(n)]
    tw = 480
    th = int(round(H * tw / W))
    tiles = []
    ratio = a.ratio_w / a.ratio_h
    for t in times:
        fr = next(read_frames(a.src, tw, th, t0=t, t1=t + 0.5, frames=1), None)
        if fr is None:
            continue
        im = Image.fromarray(fr)
        d = ImageDraw.Draw(im)
        cx, cy = jump_safe_center(tr, t)
        x0, y0, cw, ch = crop_box(cx, cy, W, H, ratio, a.zoom, a.headroom)
        s = tw / W
        d.rectangle([x0 * s, y0 * s, (x0 + cw) * s, (y0 + ch) * s], outline=(40, 230, 90), width=3)
        k = int(np.clip(np.searchsorted(tr["t"], t), 0, len(tr["t"]) - 1))
        col = (255, 50, 50) if tr["found"][k] else (255, 200, 0)
        d.ellipse([cx * s - 6, cy * s - 6, cx * s + 6, cy * s + 6], fill=col)
        d.rectangle([0, 0, 120, 22], fill=(0, 0, 0))
        d.text((6, 4), f"{t:6.1f}s {'face' if tr['found'][k] else 'none'}", fill=(255, 255, 255))
        tiles.append(im)
    cols = min(4, len(tiles))
    rows = (len(tiles) + cols - 1) // cols
    sheet = Image.new("RGB", (cols * tw + (cols + 1) * 8, rows * th + (rows + 1) * 8), (24, 24, 24))
    for i, im in enumerate(tiles):
        sheet.paste(im, (8 + (i % cols) * (tw + 8), 8 + (i // cols) * (th + 8)))
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    sheet.save(a.out, quality=90)
    print(f"점검 시트 {len(tiles)}칸 → {a.out}  (초록 = 자르는 칸, 빨강 점 = 찾은 얼굴, 노랑 점 = 못 찾아 메운 자리)")


# ------------------------------------------------------------------ 명령: render
def cmd_render(a, tr=None):
    tr = tr or load_track(a.track)
    info = probe(a.src)
    W, H = info["w"], info["h"]
    ow, oh = (int(v) for v in a.size.lower().split("x"))
    ow, oh = int(round(ow * a.scale / 2)) * 2, int(round(oh * a.scale / 2)) * 2
    ratio = ow / oh
    t0 = a.t_from or 0.0
    t1 = a.t_to if a.t_to else info["dur"]
    fps = info["fps"]
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    try:
        import cv2
        resize = lambda img: cv2.resize(img, (ow, oh), interpolation=cv2.INTER_AREA if img.shape[1] > ow else cv2.INTER_LINEAR)
    except Exception:
        from PIL import Image
        resize = lambda img: np.asarray(Image.fromarray(img).resize((ow, oh), Image.LANCZOS))
    enc = [ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{ow}x{oh}", "-r", f"{fps}", "-i", "-",
           "-ss", f"{t0:.3f}", "-t", f"{t1 - t0:.3f}", "-i", str(a.src),
           "-map", "0:v", "-map", "1:a?", "-c:v", a.encoder, "-pix_fmt", "yuv420p"]
    enc += ["-crf", str(a.crf), "-preset", "veryfast"] if a.encoder == "libx264" else []
    enc += ["-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", str(out)]
    p = subprocess.Popen(enc, stdin=subprocess.PIPE)
    t_start = time.time()
    n = 0
    for i, fr in enumerate(read_frames(a.src, W, H, t0=t0, t1=t1)):
        t = t0 + i / fps
        cx, cy = jump_safe_center(tr, t)
        x0, y0, cw, ch = crop_box(cx, cy, W, H, ratio, a.zoom, a.headroom)
        crop = fr[int(round(y0)):int(round(y0 + ch)), int(round(x0)):int(round(x0 + cw))]
        p.stdin.write(np.ascontiguousarray(resize(crop)).tobytes())
        n += 1
    p.stdin.close()
    p.wait()
    if p.returncode != 0:
        sys.exit("인코딩에 실패했습니다(위 ffmpeg 메시지 참고).")
    print(f"{n}프레임 · {n / fps:.1f}초 · {ow}x{oh} · {time.time() - t_start:.0f}초 걸림 → {out}")


def main():
    ap = argparse.ArgumentParser(description="가로 → 세로, 얼굴 따라 자르기")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common_crop(p):
        p.add_argument("--zoom", type=float, default=1.0, help="1.0 = 높이 전체, 1.3 = 더 가까이(위아래도 따라감)")
        p.add_argument("--headroom", type=float, default=0.4, help="--zoom 을 쓸 때 얼굴을 칸 위에서 몇 할 자리에 둘지")

    p = sub.add_parser("track"); p.add_argument("src"); p.add_argument("--out", default="track.json")
    p.add_argument("--fps", type=float, default=4.0, help="초당 몇 장 보고 얼굴을 찾을지")
    p.add_argument("--detector", choices=["auto", "haar", "yunet", "none"], default="auto")
    p.add_argument("--yunet", help="YuNet 모델(onnx) 경로")
    p.add_argument("--center-x", type=float, help="얼굴이 없을 때 자를 가로 위치(0~1, 기본 0.5)")
    p.add_argument("--median", type=float, default=1.0, help="튀는 값 지우기 창(초)")
    p.add_argument("--tau", type=float, default=0.8, help="흔들림 지우기 정도(초). 클수록 덜 흔들리지만 빠른 움직임은 덜 따라감")
    p.add_argument("--cut-threshold", type=float, default=0.5, help="장면 전환 판단 기준(밝기 분포 차이, 0~2)")

    p = sub.add_parser("sheet"); p.add_argument("src"); p.add_argument("track"); p.add_argument("--out", default="reframe_check.jpg")
    p.add_argument("--count", type=int, default=12); p.add_argument("--ratio-w", type=float, default=9); p.add_argument("--ratio-h", type=float, default=16)
    common_crop(p)

    for name in ("render", "auto"):
        p = sub.add_parser(name); p.add_argument("src")
        if name == "render":
            p.add_argument("track")
        else:
            p.add_argument("--detector", choices=["auto", "haar", "yunet", "none"], default="auto"); p.add_argument("--yunet")
            p.add_argument("--fps", type=float, default=4.0); p.add_argument("--center-x", type=float)
            p.add_argument("--median", type=float, default=1.0); p.add_argument("--tau", type=float, default=0.8)
            p.add_argument("--cut-threshold", type=float, default=0.5)
        p.add_argument("--out", default="vertical.mp4"); p.add_argument("--size", default="1080x1920")
        p.add_argument("--scale", type=float, default=1.0, help="0.5 = 절반 크기 시안")
        p.add_argument("--from", dest="t_from", type=float); p.add_argument("--to", dest="t_to", type=float)
        p.add_argument("--encoder", default="libx264", help="libx264(기본) · h264_nvenc · h264_videotoolbox")
        p.add_argument("--crf", type=int, default=18)
        common_crop(p)
    a = ap.parse_args()
    if a.cmd == "track":
        cmd_track(a)
    elif a.cmd == "sheet":
        cmd_sheet(a)
    elif a.cmd == "render":
        cmd_render(a)
    else:
        a_track = argparse.Namespace(**vars(a)); a_track.out = str(Path(a.out).with_suffix(".track.json"))
        tr = cmd_track(a_track)
        cmd_render(a, tr)


if __name__ == "__main__":
    main()
