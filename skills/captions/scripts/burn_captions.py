"""하단 자막 넣기 — captions.json 의 자막을 영상 위에. 시안(편집실 HTML) · 정지컷 시트 · 확정 뒤 mp4 세 가지로 쓴다.

    python burn_captions.py projects/p/captions.json --video exports/p.mp4 --stills projects/p/stills.png   # 자막이 바뀔 때마다 정지컷 + 가림 영역
    python burn_captions.py projects/p/captions.json --video exports/p.mp4 --html projects/p/index.html     # 편집실에서 볼 시안
    python burn_captions.py projects/p/captions.json --video raw/연설.mp4 --edl projects/p/edl.json --mode blur --html projects/p/index.html
    python burn_captions.py projects/p/captions.json --video exports/p.mp4 --out exports/p_caption.mp4      # 확정 뒤에만: 자막을 입힌 mp4
    python burn_captions.py ... --style band --size 64 --emph-color "#FFD400" --bottom 440

스타일(--style): outline(흰 글자 + 검은 테두리, 기본) · band(반투명 검은 띠) · color(테두리 없이 그림자) · pop(강조어가 나올 때 살짝 커짐)
크기 · 위치 기본값: 세로 영상이면 글자 64px, 아래 가림 영역(_shared/safezones.json) 위 60px 에 자막 아래 끝.
가로 영상이면 글자 52px, 아래에서 80px. --bottom 은 화면 아래 끝에서 자막 아래 끝까지(px).
글꼴: 기본 Pretendard(인터넷 CDN 에서 받음 — 이용 조건은 배포처에서 확인). 내 글꼴 파일이면 --font-file assets/fonts/글꼴.ttf
(받은 글꼴은 출처 · 이용 조건을 assets/출처.md 에).

정지컷 · mp4 를 만들 때 자막 상자가 가림 영역에 걸리거나 화면 폭을 넘으면 몇 번 자막인지 알려 준다.
--html 시안은 브라우저(편집실)가 영상을 직접 재생한다 — 확인은 시안 · 정지컷으로, mp4 는 «확정» 뒤 한 번.
"""
import argparse
import json
import os
import subprocess
import sys
import time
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
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(SHARED)); sys.path.insert(0, str(HERE))
import ff  # noqa: E402
import safezones  # noqa: E402
import captions_tool as ct  # noqa: E402

TEMPLATE = HERE.parent / "templates" / "caption_page.html"


def video_size(path):
    import av
    with av.open(str(path)) as c:
        s = c.streams.video[0]
        return s.codec_context.width, s.codec_context.height


def build_page(caps, W, H, a, layer, video_rel="", edl=None, mode="none", audio_rel=""):
    vertical = H > W
    size = a.size or (64 if vertical else 52)
    if a.bottom is not None:
        bottom = a.bottom
    elif vertical:
        bottom = H - safezones.safe_box(W, H, a.platform)[3] + 60
    else:
        bottom = 80
    x0, _, x1, _ = safezones.safe_box(W, H, a.platform)
    maxw = int((x1 - x0) * .96) if vertical else int(W * .86)
    fontname, fontface = (f"'{a.font}'", "")
    if a.font_file:
        ff_url = Path(a.font_file).resolve().as_uri() if layer else a.font_file_rel
        fontname = "'CaptionFont'"
        fontface = f"@font-face{{font-family:'CaptionFont';src:url('{ff_url}')}}"
    stack = f"{fontname},Pretendard,'Noto Sans KR','Malgun Gothic',sans-serif"
    rep = {"__W__": str(W), "__H__": str(H), "__BOTTOM__": str(int(bottom)), "__MAXW__": str(maxw), "__SIZE__": str(size),
           "__WEIGHT__": str(a.weight), "__EMPH__": a.emph_color, "__STROKE__": str(a.stroke if a.stroke is not None else max(4, size // 8)),
           "__FONT__": stack, "__FONTNAME__": fontname.replace("'", ""), "__FONTFACE__": fontface, "__KIND__": a.style,
           "__BODY__": "" if layer else "page", "__CAPS__": json.dumps([{"s": c["s"], "e": c["e"], "lines": c["lines"], "emph": c.get("emph", "")} for c in caps], ensure_ascii=False),
           "__LAYER__": "true" if layer else "false", "__VIDEO__": video_rel, "__EDL__": json.dumps(edl) if edl else "null",
           "__MODE__": mode, "__AUDIO__": audio_rel}
    html = TEMPLATE.read_text(encoding="utf-8")
    for k, v in rep.items():
        html = html.replace(k, v)
    return html, size, bottom


class Layer:
    """자막 층(투명 HTML)을 찍어 영상 프레임에 합친다. 자막이 바뀔 때만 다시 찍는다."""

    def __init__(self, p, html_path, W, H):
        self.b = p.chromium.launch(args=["--allow-file-access-from-files"])
        self.pg = self.b.new_page(viewport={"width": W, "height": H})
        self.pg.goto(html_path.resolve().as_uri()); self.pg.wait_for_function("window.READY === true", timeout=60000)
        self.key, self.rgba, self.box, self.shots = None, None, None, 0

    def at(self, t):
        key = self.pg.evaluate("t => capState(t)", t)
        if key != self.key:
            self.key = key
            if not key:
                self.rgba = None; self.box = None
            else:
                self.pg.evaluate("t => drawCap(t)", t)
                import cv2
                png = self.pg.screenshot(omit_background=True, type="png")
                img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED)
                ys, xs = np.where(img[:, :, 3] > 8)
                if len(ys):
                    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
                    self.rgba = img[y0:y1, x0:x1]; self.box = (int(x0), int(y0), int(x1 - x0), int(y1 - y0))
                else:
                    self.rgba = None; self.box = None
                self.shots += 1
        return self.rgba, self.box

    def close(self):
        self.b.close()


def blend(frame, rgba, box):
    if rgba is None:
        return frame
    x, y, w, h = box
    reg = frame[y:y + h, x:x + w].astype(np.float32)
    a = rgba[:, :, 3:4].astype(np.float32) / 255
    frame[y:y + h, x:x + w] = (reg * (1 - a) + rgba[:, :, :3].astype(np.float32) * a).astype(np.uint8)
    return frame


def frame_at(video, t):
    import cv2
    png = subprocess.run([ff.ffmpeg(), "-nostdin", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1",
                          "-f", "image2pipe", "-vcodec", "png", "-"], capture_output=True).stdout
    return cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_COLOR) if png else None


def warn_box(no, box, W, H, platform, warns):
    if box is None:
        return
    hit = safezones.hits(box, W, H, platform)
    if hit:
        warns.setdefault(no, set()).add("가림 영역(" + " · ".join(hit) + ")에 걸림")
    if box[0] < 4 or box[0] + box[2] > W - 4:
        warns.setdefault(no, set()).add("화면 폭을 넘음")


def main():
    ap = argparse.ArgumentParser(description="하단 자막 넣기")
    ap.add_argument("captions"); ap.add_argument("--video", help="자막을 얹을 영상(없으면 captions.json 의 video)")
    ap.add_argument("--out", help="확정 뒤에만: 자막을 입힌 mp4")
    ap.add_argument("--stills", help="자막이 바뀔 때마다 정지컷을 모은 png")
    ap.add_argument("--html", help="편집실에서 볼 시안 html 경로")
    ap.add_argument("--edl", help="(시안) 원본을 talk-cut 의 edl.json 대로 건너뛰며 보여 줄 때")
    ap.add_argument("--mode", choices=["none", "crop", "blur"], default="none", help="(시안 · edl) 원본을 세로 화면에 놓는 법")
    ap.add_argument("--style", choices=["outline", "band", "color", "pop"], default="outline")
    ap.add_argument("--size", type=int, help="글자 크기 px(세로 기본 64 · 가로 52)")
    ap.add_argument("--bottom", type=int, help="화면 아래 끝 → 자막 아래 끝(px)")
    ap.add_argument("--weight", type=int, default=800)
    ap.add_argument("--stroke", type=int, help="테두리 두께 px(기본: 글자 크기의 1/8)")
    ap.add_argument("--emph-color", default="#FFD400", help="강조어 색")
    ap.add_argument("--font", default="Pretendard", help="글꼴 이름(CDN 의 Pretendard 가 기본)")
    ap.add_argument("--font-file", help="내 글꼴 파일(ttf · otf · woff2)")
    ap.add_argument("--platform", default="common", help="가림 영역 값(common · youtube · reels · tiktok)")
    ap.add_argument("--guide", action="store_true", help="(정지컷) 가림 영역을 반투명 빨강으로 겹침 — --stills 면 기본으로 켬")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    cp = Path(a.captions); doc = json.loads(cp.read_text(encoding="utf-8"))
    caps = doc["captions"]
    for c in caps:
        c["lines"] = c.get("lines") or ct.split_lines(c.get("text", ""), doc.get("max_chars", 14), doc.get("lines_max", 2))
    empty = [c["no"] for c in caps if not c["lines"]]
    if empty:
        print(f"⚠ 자막 칸이 빈 줄: {empty} — 화면에는 안 나온다(번역을 채웠는지 확인)")
    video = Path(a.video or doc.get("video") or "")
    if not video.is_file():
        sys.exit("자막을 얹을 영상이 없습니다 — --video 를 주세요.")
    vw, vh = video_size(video)
    if not (a.out or a.stills or a.html):
        sys.exit("무엇을 만들지 정하세요: --stills(정지컷) · --html(시안) · --out(확정 뒤 mp4)")
    a.font_file_rel = ""
    if a.html:
        page = Path(a.html); page.parent.mkdir(parents=True, exist_ok=True)
        edl = json.loads(Path(a.edl).read_text(encoding="utf-8"))["keep"] if a.edl else None
        W, H = ((1080, 1920) if a.mode != "none" else (vw, vh)) if edl else (vw, vh)
        rel = Path(os.path.relpath(video.resolve(), page.parent.resolve())).as_posix()
        audio_rel = rel
        if a.edl:
            pa = Path(a.edl).with_name("preview_audio.m4a")
            audio_rel = Path(os.path.relpath(pa.resolve(), page.parent.resolve())).as_posix() if pa.exists() else ""
        if a.font_file:
            a.font_file_rel = Path(os.path.relpath(Path(a.font_file).resolve(), page.parent.resolve())).as_posix()
        html, size, bottom = build_page(caps, W, H, a, False, rel, edl, a.mode, audio_rel)
        if page.exists():
            i = 1
            while page.with_name(f"{page.stem}_v{i}{page.suffix}").exists():
                i += 1
            page.rename(page.with_name(f"{page.stem}_v{i}{page.suffix}")); print(f"앞 판은 {page.stem}_v{i}{page.suffix} 로 남김")
        page.write_text(html, encoding="utf-8")
        print(f"시안: {page}  (글자 {size}px · 아래에서 {bottom}px · 스타일 {a.style})")
    if not (a.out or a.stills):
        return
    from playwright.sync_api import sync_playwright
    import cv2
    W, H = vw, vh
    lay_html, size, bottom = build_page(caps, W, H, a, True)
    lay = cp.with_name("_caption_layer.html"); lay.write_text(lay_html, encoding="utf-8")
    warns = {}
    t0 = time.time()
    try:
        with sync_playwright() as p:
            L = Layer(p, lay, W, H)
            if a.stills:
                tiles = []
                for c in caps:
                    if not c["lines"]:
                        continue
                    t = min(c["e"] - .02, c["s"] + .35)
                    fr = frame_at(video, t)
                    if fr is None:
                        continue
                    rgba, box = L.at(t); fr = blend(fr, rgba, box); warn_box(c["no"], box, W, H, a.platform, warns)
                    tiles.append((c, t, fr))
                from PIL import Image, ImageDraw, ImageFont
                vertical = H > W; TW = 300 if vertical else 480; TH = TW * H // W; cols = min(6 if vertical else 4, max(1, len(tiles)))
                rows = (len(tiles) + cols - 1) // cols
                sheet = Image.new("RGB", (cols * (TW + 8) + 8, rows * (TH + 40) + 8), (18, 18, 20)); d = ImageDraw.Draw(sheet)
                fnt = None
                for f in ["C:/Windows/Fonts/malgunbd.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc"]:
                    try:
                        fnt = ImageFont.truetype(f, 18); break
                    except OSError:
                        pass
                for i, (c, t, fr) in enumerate(tiles):
                    im = Image.fromarray(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
                    im = safezones.overlay(im, a.platform)          # 정지컷에는 늘 가림 영역을 겹친다
                    X, Y = 8 + (i % cols) * (TW + 8), 8 + (i // cols) * (TH + 40)
                    flag = " ⚠" if c["no"] in warns else ""
                    d.text((X + 2, Y + 8), f"{c['no']}번 {t:.2f}s{flag}", fill=(255, 120, 120) if flag else (225, 225, 225), font=fnt)
                    sheet.paste(im.resize((TW, TH), Image.LANCZOS), (X, Y + 34))
                sp = Path(a.stills); sp.parent.mkdir(parents=True, exist_ok=True); sheet.save(sp)
                print(f"정지컷 {len(tiles)}장 → {sp}  (가림 영역 {a.platform} 겹침 · 글자 {size}px · 아래에서 {bottom}px)")
            if a.out:
                import av
                out = Path(a.out); out.parent.mkdir(parents=True, exist_ok=True)
                cin = av.open(str(video)); vs = cin.streams.video[0]; fps = vs.average_rate or 30
                has_audio = bool(cin.streams.audio)
                cmd = [ff.ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
                       "-i", str(video), "-map", "0:v"] + (["-map", "1:a", "-c:a", "copy"] if has_audio else []) + \
                      [*ff.enc_args(), "-pix_fmt", "yuv420p", "-movflags", "+faststart", "-shortest", str(out)]
                enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
                dur = ff.duration(video); n = 0; last = time.time()
                idx = {round(c["s"], 3): c["no"] for c in caps}
                for fr in cin.decode(vs):
                    t = float(fr.pts * vs.time_base) if fr.pts is not None else n / float(fps)
                    img = fr.to_ndarray(format="bgr24")
                    rgba, box = L.at(t)
                    if box is not None:
                        no = next((c["no"] for c in caps if c["s"] <= t < c["e"]), None)
                        warn_box(no, box, W, H, a.platform, warns)
                    enc.stdin.write(blend(img, rgba, box).tobytes()); n += 1
                    if time.time() - last > 3:
                        last = time.time(); print(f"  {t:5.1f}/{dur:.1f}초", flush=True)
                enc.stdin.close(); enc.wait(); cin.close()
                print(f"완성: {out}  ({dur:.1f}초 · 자막 {sum(1 for c in caps if c['lines'])}개 · 자막 층 촬영 {L.shots}장 · 인코더 {ff.encoder()} · {time.time() - t0:.0f}초)")
            L.close()
    finally:
        lay.unlink(missing_ok=True)
    if warns:
        print("⚠ 위치 점검:")
        for no, ws in sorted(warns.items(), key=lambda x: (x[0] is None, x[0] or 0)):
            print(f"  {no}번: " + " · ".join(sorted(ws)))
    else:
        print("✓ 자막이 가림 영역 · 화면 폭에 걸리는 곳 없음(얼굴 · 입을 가리는지는 정지컷을 눈으로 본다)")


if __name__ == "__main__":
    main()
