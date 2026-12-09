"""미니어처 쇼츠 이어 붙이기 — 생성한 클립을 장면표(scenes.json) 순서로 잇고, 자막 · 라벨 · 큰 숫자를 코드로 얹는다.

움직임은 만들지 않는다. 그림과 움직임은 생성 API 로 만든 클립이 맡고, 이 스크립트는 이어 붙이기 · 글자 얹기 · 소리 섞기만 한다.
클립이 아직 없는 장면은 «자리표시 색 화면»으로 채워서, 생성하기 전에도 길이 · 자막 · 라벨 자리를 미리 볼 수 있다.

    python assemble.py scenes.json                         # 있는 클립으로 이어 붙이기(없는 장면은 자리표시)
    python assemble.py scenes.json --count                 # 아직 만들 것 세기(이미지 · 클립 · 모두 몇 초) — 견적 전에
    python assemble.py scenes.json --only 1,3              # 몇 장면만(먼저 뽑은 장면 확인용)
    python assemble.py scenes.json --preview               # 절반 크기 · 빠른 설정으로 시험
    python assemble.py scenes.json --out ../../exports/my_miniature.mp4
    python assemble.py scenes.json --clip-audio off        # 클립에 함께 만들어진 소리: keep(그대로) · low(작게) · off(끄기)
    python assemble.py scenes.json --font C:/Windows/Fonts/malgunbd.ttf

장면 길이: voice(낭독 파일)가 있으면 그 길이, 없으면 대사 글자 수(띄어쓰기 빼고) ÷ chars_per_second(기본 1초 7글자),
          scene 에 "seconds" 를 적으면 그 값. 클립은 앞에서부터 그 길이만큼 쓰고, 클립이 짧으면 마지막 화면을 늘린다.
필요한 것: ffmpeg · ffprobe(PATH 에), 파이썬 Pillow(pip install pillow).
"""
from __future__ import annotations

import argparse
import colorsys
import json
import shutil
import subprocess
import sys
from pathlib import Path

# 윈도 콘솔(cp949)에서 -h · 한글 출력이 깨지지 않게
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


try:  # Windows 콘솔에서 한글이 깨지지 않게
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

try:
    from PIL import Image, ImageDraw, ImageFont
except ImportError:
    sys.exit("Pillow 가 없습니다. Claude 에게 «pillow 설치해 줘»라고 하거나 `pip install pillow` 를 실행하세요.")

FONT_CANDIDATES = [
    "C:/Windows/Fonts/malgunbd.ttf", "C:/Windows/Fonts/malgun.ttf",
    "/System/Library/Fonts/AppleSDGothicNeo.ttc", "/Library/Fonts/AppleGothic.ttf",
    "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc", "/usr/share/fonts/noto-cjk/NotoSansCJK-Bold.ttc",
    "/usr/share/fonts/truetype/nanum/NanumGothicBold.ttf",
]


# ---------------------------------------------------------------- 도우미
def need(tool: str) -> str:
    p = shutil.which(tool)
    if not p:
        sys.exit(f"{tool} 를 찾지 못했습니다. Claude 에게 «ffmpeg 설치해 줘»라고 하세요(ffprobe 는 ffmpeg 에 들어 있습니다).")
    return p


def run(cmd: list[str]) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if r.returncode != 0:
        print("\n".join(r.stderr.strip().splitlines()[-15:]), file=sys.stderr)
        sys.exit(f"ffmpeg 가 실패했습니다(위 메시지). 명령: {' '.join(cmd[:6])} …")


def probe(path: Path) -> dict:
    r = subprocess.run([need("ffprobe"), "-v", "error", "-show_entries", "format=duration:stream=codec_type",
                        "-of", "json", str(path)], capture_output=True, text=True, encoding="utf-8", errors="replace")
    try:
        d = json.loads(r.stdout or "{}")
    except json.JSONDecodeError:
        d = {}
    kinds = {s.get("codec_type") for s in d.get("streams", [])}
    return {"duration": float(d.get("format", {}).get("duration", 0) or 0), "audio": "audio" in kinds, "video": "video" in kinds}


def pick_font(user: str | None) -> str:
    for f in ([user] if user else []) + FONT_CANDIDATES:
        if f and Path(f).exists():
            return f
    sys.exit("한글 글꼴을 찾지 못했습니다. --font 로 글꼴 파일(.ttf/.otf/.ttc) 경로를 주세요.")


def placeholder_color(n: int) -> str:
    r, g, b = colorsys.hls_to_rgb((n * 0.13) % 1, 0.32, 0.35)
    return f"0x{int(r * 255):02x}{int(g * 255):02x}{int(b * 255):02x}"


def chunks(line: str, per: int) -> list[str]:
    """대사를 per 어절씩 나눈다(자막 2~4어절)."""
    w = line.split()
    return [" ".join(w[i:i + per]) for i in range(0, len(w), per)] or [""]


# ---------------------------------------------------------------- 글자 그림(PNG)
class Painter:
    def __init__(self, font_path: str, W: int, H: int):
        self.fp, self.W, self.H = font_path, W, H
        self.k = W / 1080  # 1080 기준 크기를 맞춰 줄임

    def font(self, size: int):
        return ImageFont.truetype(self.fp, max(8, int(size * self.k)))

    def blank(self):
        return Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))

    def text_center(self, im, txt, y, size, fill=(255, 255, 255, 255), stroke=6, box=False, max_w=None):
        d, f = ImageDraw.Draw(im), self.font(size)
        max_w = max_w or int(self.W * 0.86)
        lines, cur = [], ""
        for word in txt.split():          # 폭을 넘으면 어절 단위로 줄바꿈
            t = (cur + " " + word).strip()
            if d.textlength(t, font=f) > max_w and cur:
                lines.append(cur); cur = word
            else:
                cur = t
        lines.append(cur)
        lh = int(size * self.k * 1.3)
        top = int(y * self.k) - lh * len(lines) // 2
        for i, ln in enumerate(lines):
            w = d.textlength(ln, font=f)
            x, yy = (self.W - w) / 2, top + i * lh
            if box:
                pad = int(18 * self.k)
                d.rounded_rectangle([x - pad, yy - pad // 2, x + w + pad, yy + lh - pad // 4], radius=int(16 * self.k), fill=(12, 14, 18, 170))
            d.text((x, yy), ln, font=f, fill=fill, stroke_width=int(stroke * self.k), stroke_fill=(0, 0, 0, 230))

    def save(self, im, path: Path) -> Path:
        im.save(path)
        return path


# ---------------------------------------------------------------- 메인
def main() -> None:
    ap = argparse.ArgumentParser(description="미니어처 쇼츠 이어 붙이기(클립 + 자막 · 라벨 → mp4)")
    ap.add_argument("scenes", help="scenes.json 경로")
    ap.add_argument("--out", help="결과 mp4(기본: scenes.json 옆 <project>_assembled.mp4)")
    ap.add_argument("--only", help="이 장면 번호만(예: 1,3,5)")
    ap.add_argument("--count", action="store_true", help="만들 것만 세고 끝냄(ffmpeg 안 씀)")
    ap.add_argument("--preview", action="store_true", help="절반 크기 · 빠른 설정")
    ap.add_argument("--clip-audio", choices=["keep", "low", "off"], help="클립에 함께 만들어진 소리(기본: scenes.json 의 clip_audio)")
    ap.add_argument("--font", help="자막 글꼴 파일")
    ap.add_argument("--keep", action="store_true", help="중간 파일을 지우지 않음")
    a = ap.parse_args()

    sj = Path(a.scenes).resolve()
    base = sj.parent
    cfg = json.loads(sj.read_text(encoding="utf-8"))
    scenes = cfg["scenes"]
    if a.only:
        want = {int(x) for x in a.only.replace(" ", "").split(",") if x}
        scenes = [s for s in scenes if s["n"] in want]
        if not scenes:
            sys.exit(f"--only {a.only} 에 맞는 장면이 없습니다.")
    rel = lambda p: (base / p) if p else None  # noqa: E731

    # ---- 세기(견적 전) ----
    if a.count:
        no_img = [s for s in scenes if not (rel(s.get("image")) and rel(s.get("image")).exists())]
        no_clip = [s for s in scenes if not (rel(s.get("clip")) and rel(s.get("clip")).exists())]
        secs = sum(float(s.get("clip_seconds", 4)) for s in no_clip)
        ref = rel(cfg.get("style", {}).get("reference_image", ""))
        print(f"장면 {len(scenes)}개")
        print(f"  이미지가 없는 장면 {len(no_img)}개: {[s['n'] for s in no_img]}")
        print(f"  클립이 없는 장면   {len(no_clip)}개: {[s['n'] for s in no_clip]}  — 만들 영상 모두 {secs:g}초")
        print(f"  화풍 기준 이미지: {'있음' if ref and ref.exists() else '없음 — 먼저 몇 장면(pilot)을 뽑아 하나를 고른다'}")
        print(f"  먼저 뽑을 장면(pilot): {cfg.get('pilot', [])}")
        print("가격은 이 스크립트가 정하지 않습니다. 모델 · 단가는 공식 문서에서 확인해 견적을 먼저 보여 주고 승인받으세요.")
        return

    ffmpeg = need("ffmpeg"); need("ffprobe")
    W, H = cfg.get("size", [1080, 1920])
    fps = int(cfg.get("fps", 30))
    if a.preview:
        W, H = W // 2 // 2 * 2, H // 2 // 2 * 2
    cps = float(cfg.get("chars_per_second", 7))
    per = int(cfg.get("words_per_caption", 3))
    mode = a.clip_audio or cfg.get("clip_audio", "low")
    vol = {"keep": 1.0, "low": 0.25, "off": 0.0}[mode]
    painter = Painter(pick_font(a.font or cfg.get("font")), W, H)

    out = Path(a.out).resolve() if a.out else base / f"{cfg.get('project', 'miniature')}_assembled.mp4"
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.parent / f"_assemble_tmp_{out.stem}"
    tmp.mkdir(exist_ok=True)
    enc = ["-c:v", "libx264", "-preset", "ultrafast" if a.preview else "veryfast", "-crf", "23" if a.preview else "19",
           "-pix_fmt", "yuv420p", "-r", str(fps), "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-ac", "2"]

    segs, table = [], []
    for s in scenes:
        n = s["n"]
        clip, voice = rel(s.get("clip")), rel(s.get("voice"))
        has_clip = bool(clip and clip.exists())
        has_voice = bool(voice and voice.exists())
        info = probe(clip) if has_clip else {"duration": 0, "audio": False}
        line = s.get("line", "")
        if s.get("seconds"):
            dur = float(s["seconds"])
        elif has_voice:
            dur = probe(voice)["duration"] + 0.15
        else:
            dur = max(1.5, len(line.replace(" ", "")) / cps)
        dur = round(dur, 3)

        # 글자 그림: 장면 전체(라벨 · 큰 숫자 · 자리표시 안내) + 자막 조각들
        full = painter.blank()
        if not has_clip:
            painter.text_center(full, f"자리표시 · 장면 {n} · 클립 없음", 960, 46, fill=(255, 255, 255, 150), stroke=0)
        if s.get("label"):
            painter.text_center(full, s["label"], 300, 50, box=True, stroke=0)
        if s.get("big"):
            painter.text_center(full, s["big"], 640, 150, stroke=8)
        full_png = painter.save(full, tmp / f"s{n:03d}_full.png")
        caps, t0 = [], 0.0
        parts = chunks(line, per) if line else []
        total = sum(max(1, len(p.replace(" ", ""))) for p in parts) or 1
        for i, p in enumerate(parts):
            d = dur * max(1, len(p.replace(" ", ""))) / total
            im = painter.blank()
            painter.text_center(im, p, 1380, 64, stroke=7)          # 화면 아래쪽(플랫폼 가림 영역 위)
            caps.append((painter.save(im, tmp / f"s{n:03d}_cap{i}.png"), t0, t0 + d))
            t0 += d

        # ffmpeg 입력
        cmd = [ffmpeg, "-y", "-v", "error"]
        if has_clip:
            cmd += ["-i", str(clip)]
        else:
            cmd += ["-f", "lavfi", "-t", str(dur), "-i", f"color=c={placeholder_color(n)}:s={W}x{H}:r={fps}"]
        cmd += ["-loop", "1", "-t", str(dur), "-i", str(full_png)]
        for png, _, _ in caps:
            cmd += ["-loop", "1", "-t", str(dur), "-i", str(png)]
        idx = 2 + len(caps)
        voice_idx = None
        if has_voice:
            cmd += ["-i", str(voice)]; voice_idx = idx; idx += 1
        cmd += ["-f", "lavfi", "-t", str(dur), "-i", "anullsrc=r=48000:cl=stereo"]; silent_idx = idx

        f = [f"[0:v]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},setsar=1,fps={fps},"
             f"tpad=stop_mode=clone:stop_duration={dur},trim=duration={dur},setpts=PTS-STARTPTS[v0]",
             "[v0][1:v]overlay=0:0[v1]"]
        last = "v1"
        for i, (_, a0, a1) in enumerate(caps):
            f.append(f"[{last}][{2 + i}:v]overlay=0:0:enable='between(t,{a0:.3f},{a1:.3f})'[c{i}]")
            last = f"c{i}"
        aud = [f"[{silent_idx}:a]anull[as]"]
        mix = ["[as]"]
        if has_clip and info["audio"] and vol > 0:
            aud.append(f"[0:a]volume={vol},apad,atrim=duration={dur},asetpts=PTS-STARTPTS[ac]"); mix.append("[ac]")
        if voice_idx is not None:
            aud.append(f"[{voice_idx}:a]apad,atrim=duration={dur},asetpts=PTS-STARTPTS[av]"); mix.append("[av]")
        aud.append(f"{''.join(mix)}amix=inputs={len(mix)}:normalize=0:duration=first[aout]")
        seg = tmp / f"seg_{n:03d}.mp4"
        cmd += ["-filter_complex", ";".join(f + aud), "-map", f"[{last}]", "-map", "[aout]", "-t", str(dur), *enc, str(seg)]
        run(cmd)
        segs.append(seg)
        table.append((n, dur, "클립" if has_clip else "자리표시", "낭독" if has_voice else "-",
                      ("작게" if vol < 1 else "그대로") if (has_clip and info["audio"] and vol > 0) else "-", len(caps)))
        print(f"  장면 {n:>3}  {dur:5.2f}초  {'클립' if has_clip else '자리표시'}")

    lst = tmp / "list.txt"
    lst.write_text("".join(f"file '{p.as_posix()}'\n" for p in segs), encoding="utf-8")
    run([ffmpeg, "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst), "-c", "copy", "-movflags", "+faststart", str(out)])
    if not a.keep:
        shutil.rmtree(tmp, ignore_errors=True)

    total = sum(r[1] for r in table)
    print("\n| 장면 | 길이(초) | 화면 | 낭독 | 클립 소리 | 자막 조각 |\n|---|---|---|---|---|---|")
    for r in table:
        print(f"| {r[0]} | {r[1]:.2f} | {r[2]} | {r[3]} | {r[4]} | {r[5]} |")
    print(f"\n모두 {total:.2f}초 → {out}")
    missing = [r[0] for r in table if r[2] == "자리표시"]
    if missing:
        print(f"클립이 없어 자리표시로 채운 장면: {missing}")


if __name__ == "__main__":
    main()
