"""레퍼런스 장면 시트 — 내 컴퓨터의 영상 파일에서 장면을 뽑아, 시각을 적은 한 장짜리 시트로 모은다(분석용).

    python frames.py <영상 파일>                                  # 1초마다 한 장 → <영상 이름>_frames/sheet_01.jpg
    python frames.py <영상> --every 0.5 --start 0 --end 20         # 0.5초 간격, 0~20초만
    python frames.py <영상> --scene 0.3                            # 장면이 바뀌는 순간마다(0~1, 작을수록 많이 잡음)
    python frames.py <영상> --out assets/ref-01 --cols 8 --per-sheet 48 --keep

만드는 것(--out 폴더, 기본 «<영상 이름>_frames»):
    sheet_01.jpg, sheet_02.jpg …   칸마다 번호 · 시각(분:초.0). 머리줄에 파일 이름 · 방식 · 장 수 · 길이, 바닥줄에 «분석용 · 재배포 금지»
    frames.md                       번호 · 시각 · (장면 바뀜 방식이면) 바뀐 정도 목록 — 분석표의 근거로 «#07 0:12.5» 처럼 쓴다
    frames/                         --keep 일 때만 낱장(f07_0012.5s.jpg) 보관

볼 권리가 있는 영상(내가 찍은 것, 이용 허락을 받은 것, 이용 조건이 확인된 공개 영상)에만 쓴다.
시트는 분석용이다. 내 영상 · 게시물의 재료로 쓰거나 다른 곳에 올리지 않는다.
필요: ffmpeg(ffprobe 가 없어도 된다), Pillow.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")

FONT_CANDIDATES = [
    "C:/Windows/Fonts/malgunbd.ttf", "C:/Windows/Fonts/malgun.ttf",                 # Windows
    "/System/Library/Fonts/AppleSDGothicNeo.ttc", "/Library/Fonts/AppleGothic.ttf",  # Mac
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",                           # 리눅스
    "/usr/share/fonts/noto-cjk/NotoSansCJK-Regular.ttc",
]
FONT_PATH = next((f for f in FONT_CANDIDATES if Path(f).exists()), None)


def font(size: int):
    if FONT_PATH:
        return ImageFont.truetype(FONT_PATH, size)
    try:
        return ImageFont.load_default(size)   # Pillow 10.1 이상
    except TypeError:
        return ImageFont.load_default()


def need(tool: str) -> str:
    p = shutil.which(tool)
    if not p:
        sys.exit(f"{tool} 를 찾지 못했습니다. Claude 에게 «ffmpeg 를 설치해 줘(무엇을 설치하는지 먼저 알려 줘)»라고 하세요.")
    return p


def duration(video: Path) -> float:
    """영상 길이(초). ffprobe 가 있으면 쓰고, 없으면 ffmpeg 출력에서 읽는다."""
    if shutil.which("ffprobe"):
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        try:
            return float(r.stdout.strip())
        except ValueError:
            pass
    r = subprocess.run([need("ffmpeg"), "-hide_banner", "-i", str(video)], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", r.stderr)
    if not m:
        sys.exit(f"영상 길이를 읽지 못했습니다. 영상 파일이 맞는지 확인하세요: {video}")
    h, mi, s = m.groups()
    return int(h) * 3600 + int(mi) * 60 + float(s)


def grab(video: Path, t: float, out: Path, width: int) -> bool:
    """t 초의 화면 한 장. 앞에 -ss 를 둬서 빨리 찾는다."""
    r = subprocess.run([need("ffmpeg"), "-nostdin", "-v", "error", "-y", "-ss", f"{t:.3f}", "-i", str(video),
                        "-frames:v", "1", "-vf", f"scale={width}:-2", "-q:v", "3", str(out)],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    return r.returncode == 0 and out.exists() and out.stat().st_size > 0


def scene_times(video: Path, thresh: float, start: float, end: float) -> list[tuple[float, float | None]]:
    """장면이 바뀌는 시각들(ffmpeg select=scene). 첫 화면(start)은 항상 넣는다."""
    # trim 은 원래 시각(pts)을 그대로 두므로 찍힌 pts_time 이 곧 영상 속 시각이다.
    vf = f"trim=start={start:.3f}:end={end:.3f},select='gt(scene\\,{thresh})',metadata=print:file=-"
    args = [need("ffmpeg"), "-nostdin", "-hide_banner", "-v", "error", "-i", str(video), "-an", "-vf", vf, "-f", "null", "-"]
    r = subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace")
    out, cur = [(start, None)], None
    for line in (r.stdout + "\n" + r.stderr).splitlines():
        m = re.search(r"pts_time:([\d.]+)", line)
        if m:
            cur = float(m.group(1))
            continue
        m = re.search(r"lavfi\.scene_score=([\d.]+)", line)
        if m and cur is not None:
            if cur - out[-1][0] >= 0.2:   # 0.2초 안에 붙은 전환은 하나로
                out.append((round(cur, 2), float(m.group(1))))
            cur = None
    return out


def fmt(t: float) -> str:
    m, s = divmod(t, 60)
    return f"{int(m)}:{s:04.1f}"


def make_sheets(items, video: Path, out_dir: Path, mode: str, dur: float, cols: int, per: int, cell_w: int) -> list[Path]:
    first = Image.open(items[0]["img"])
    cw, ch = cell_w, round(first.height * cell_w / first.width)
    pad, label_h, head_h, foot_h = 8, 26, 64, 34
    sheets = []
    pages = [items[i:i + per] for i in range(0, len(items), per)]
    for pi, page in enumerate(pages, 1):
        rows = (len(page) + cols - 1) // cols
        W = pad + cols * (cw + pad)
        H = head_h + rows * (ch + label_h + pad) + foot_h
        im = Image.new("RGB", (W, H), (22, 22, 26))
        d = ImageDraw.Draw(im)
        d.text((pad + 2, 10), f"{video.name}", fill=(255, 255, 255), font=font(20))
        d.text((pad + 2, 38), f"{mode} · {len(items)}장 중 {page[0]['n']}~{page[-1]['n']} · 영상 길이 {fmt(dur)} · 시트 {pi}/{len(pages)}",
               fill=(180, 180, 190), font=font(15))
        for k, it in enumerate(page):
            r, c = divmod(k, cols)
            x = pad + c * (cw + pad)
            y = head_h + r * (ch + label_h + pad)
            tile = Image.open(it["img"]).convert("RGB")
            if tile.size != (cw, ch):
                tile = tile.resize((cw, ch))
            im.paste(tile, (x, y))
            lab = f"#{it['n']:02d}  {fmt(it['t'])}"
            if it.get("score") is not None:
                lab += f"  (바뀜 {it['score']:.2f})"
            d.text((x + 2, y + ch + 4), lab, fill=(255, 220, 90), font=font(15))
        d.text((pad + 2, H - foot_h + 8), "분석용 — 볼 권리가 있는 영상에서 뽑은 장면. 내 영상의 재료로 쓰거나 다른 곳에 올리지 않는다.",
               fill=(255, 130, 120), font=font(14))
        p = out_dir / f"sheet_{pi:02d}.jpg"
        im.save(p, quality=88)
        sheets.append(p)
    return sheets


def main():
    ap = argparse.ArgumentParser(description="영상 → 시각을 적은 장면 시트(분석용)")
    ap.add_argument("video", help="내 컴퓨터의 영상 파일")
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--every", type=float, help="몇 초마다 한 장(기본 1.0)")
    g.add_argument("--scene", type=float, help="장면 바뀜 기준 0~1(예: 0.3). 작을수록 많이 잡는다")
    ap.add_argument("--start", type=float, default=0.0, help="시작 초")
    ap.add_argument("--end", type=float, help="끝 초(기본: 영상 끝)")
    ap.add_argument("--out", help="결과 폴더(기본: 지금 폴더의 «<영상 이름>_frames»)")
    ap.add_argument("--cols", type=int, help="한 줄 칸 수(기본: 세로 영상 8, 가로 영상 5)")
    ap.add_argument("--per-sheet", type=int, default=40, help="시트 한 장에 넣을 칸 수(기본 40)")
    ap.add_argument("--width", type=int, help="칸 하나 너비 px(기본: 세로 180, 가로 320)")
    ap.add_argument("--max", type=int, default=200, help="최대 장 수(넘으면 간격을 넓히라고 안내하고 멈춤)")
    ap.add_argument("--keep", action="store_true", help="낱장 이미지도 frames/ 에 남긴다")
    a = ap.parse_args()

    video = Path(a.video).expanduser().resolve()
    if not video.exists():
        sys.exit(f"영상 파일이 없습니다: {video}")
    need("ffmpeg")
    dur = duration(video)
    end = min(a.end, dur) if a.end else dur
    start = max(0.0, a.start)
    if start >= end:
        sys.exit(f"시작({start}초)이 끝({end:.1f}초)보다 늦습니다.")

    if a.scene is not None:
        if not 0 < a.scene < 1:
            sys.exit("--scene 은 0 과 1 사이 값으로(예: 0.3).")
        times = scene_times(video, a.scene, start, end)
        mode = f"장면 바뀜(기준 {a.scene:g})"
    else:
        step = a.every or 1.0
        if step <= 0:
            sys.exit("--every 는 0 보다 큰 초로.")
        n = max(1, int((end - start - 0.04) / step) + 1)   # 끝 시각(마지막 화면이 없는 자리)은 빼고
        times = [(round(start + i * step, 3), None) for i in range(n)]
        mode = f"{step:g}초 간격"
    times = [(min(t, max(0.0, end - 0.05)), s) for t, s in times]   # 끝을 넘으면 화면이 없다
    if len(times) > a.max:
        sys.exit(f"{len(times)}장이 됩니다(최대 {a.max}). --every 를 늘리거나 --start/--end 로 구간을 줄이세요(또는 --max).")

    out_dir = Path(a.out).expanduser().resolve() if a.out else Path.cwd() / f"{video.stem}_frames"
    out_dir.mkdir(parents=True, exist_ok=True)
    keep_dir = out_dir / "frames"
    tmp = Path(tempfile.mkdtemp(prefix="refframes_"))

    # 세로 · 가로에 맞춰 칸 크기 · 칸 수
    probe = tmp / "probe.jpg"
    if not grab(video, times[0][0], probe, 320):
        sys.exit("첫 장면을 뽑지 못했습니다. 영상 파일이 열리는지 확인하세요.")
    pw, ph = Image.open(probe).size
    portrait = ph > pw
    cell_w = a.width or (180 if portrait else 320)
    cols = a.cols or (8 if portrait else 5)

    items = []
    for i, (t, score) in enumerate(times, 1):
        img = tmp / f"f{i:03d}.jpg"
        if grab(video, t, img, cell_w):
            items.append({"n": i, "t": t, "score": score, "img": img})
        else:
            print(f"  (건너뜀) {fmt(t)} 화면을 뽑지 못했습니다.")
    if not items:
        sys.exit("뽑은 장면이 없습니다.")

    sheets = make_sheets(items, video, out_dir, mode, dur, cols, a.per_sheet, cell_w)

    lines = [f"# 장면 목록 — {video.name}", "",
             f"- 방식: {mode} · 구간 {fmt(start)}~{fmt(end)} · {len(items)}장",
             "- 분석용. 볼 권리가 있는 영상에서 뽑았다. 내 영상의 재료로 쓰거나 다른 곳에 올리지 않는다.", "",
             "| 번호 | 시각 | 바뀐 정도 | 시트 |", "|---|---|---|---|"]
    for k, it in enumerate(items):
        score = "" if it["score"] is None else f"{it['score']:.2f}"
        lines.append(f"| #{it['n']:02d} | {fmt(it['t'])} | {score} | {sheets[k // a.per_sheet].name} |")
    (out_dir / "frames.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    if a.keep:
        keep_dir.mkdir(exist_ok=True)
        for it in items:
            shutil.copy2(it["img"], keep_dir / f"f{it['n']:02d}_{it['t']:06.1f}s.jpg")
    shutil.rmtree(tmp, ignore_errors=True)

    print(f"[장면 시트] {mode} · {len(items)}장 · 시트 {len(sheets)}장")
    for s in sheets:
        print(f"  {s}")
    print(f"  {out_dir / 'frames.md'}")
    if a.keep:
        print(f"  {keep_dir} (낱장)")


if __name__ == "__main__":
    main()
