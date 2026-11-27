"""시험용 재료 만들기 — 남의 사진 · 영상 · 음원 없이, 전부 코드로 그린다.

    python make_sample.py                     # → skills/_shared/sample_media/ (효과 갤러리 · 견본 spec 이 이 폴더를 읽는다)
    python make_sample.py --out 시험재료       # 다른 폴더에

내 영상이 아직 없을 때 각 스킬을 시험해 보는 재료다. 만들어진 파일은 저장소에 올리지 않는다(.gitignore).

만드는 것:
  screen.png        가짜 '내보내기 설정' 앱 화면(1920x1080) — 화면 효과 · 효과 부품의 녹화 화면 자리
  screen_demo.mp4   위 화면 10초 + 말소리 비슷한 소리 — screen-effects(fx.py) 시험용
  talk_demo.mp4     사람 자리(실루엣) 가로 영상 14초 + 말소리 비슷한 소리 — talk-cut · captions 시험용
  talk_demo.words.json  talk_demo 의 낱말 시각(손으로 정한 대본 시각 — 실제 영상은 talk-cut 의 transcribe.py 로 만든다)
  photo.jpg · before.jpg · after.jpg · tile1~5.jpg   효과 부품 갤러리용 그림
  boxes.json        screen.png 위 글자 · 버튼의 상자 좌표(spec 에 그대로 쓴다)

글자는 이 컴퓨터의 한글 글꼴로 그린다(Windows 맑은 고딕 · 맥 Apple SD 고딕 Neo · 리눅스 Noto Sans CJK).
"""
import json
import subprocess
import sys
import wave
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ff  # noqa: E402

OUT = Path(__file__).resolve().parent / "sample_media"
SR = 48000
FONTS = {"b": ["C:/Windows/Fonts/malgunbd.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc",
               "/usr/share/fonts/truetype/noto/NotoSansCJK-Bold.ttc"],
         "r": ["C:/Windows/Fonts/malgun.ttf", "/System/Library/Fonts/AppleSDGothicNeo.ttc", "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
               "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc"]}


def font(size, w="r"):
    for f in FONTS[w]:
        try:
            return ImageFont.truetype(f, size)
        except OSError:
            pass
    print("한글 글꼴을 찾지 못해 기본 글꼴로 그립니다(한글이 □ 로 나올 수 있음)")
    return ImageFont.load_default()


def text_box(d, xy, s, f, fill):
    d.text(xy, s, font=f, fill=fill)
    x0, y0, x1, y1 = d.textbbox(xy, s, font=f)
    return [int(x0), int(y0), int(x1 - x0), int(y1 - y0)]


def gradient(w, h, c0, c1, vertical=True):
    t = np.linspace(0, 1, h if vertical else w)[:, None] if vertical else np.linspace(0, 1, w)[None, :]
    a = np.array(c0, float)[None, None, :] * (1 - t[..., None]) + np.array(c1, float)[None, None, :] * t[..., None]
    a = np.broadcast_to(a, (h, w, 3))
    return Image.fromarray(a.astype(np.uint8))


def screen():
    im = Image.new("RGB", (1920, 1080), (30, 31, 36)); d = ImageDraw.Draw(im)
    boxes = {}
    d.rectangle([0, 0, 1920, 56], fill=(42, 43, 49))
    for i, c in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        d.ellipse([24 + i * 34, 18, 44 + i * 34, 38], fill=c)
    d.text((140, 14), "내 영상 편집기", font=font(26), fill=(170, 172, 180))
    d.rectangle([0, 56, 320, 1080], fill=(37, 38, 44))
    for i, s in enumerate(["프로젝트", "자막", "효과", "내보내기"]):
        y = 120 + i * 80
        if s == "내보내기":
            d.rounded_rectangle([20, y - 14, 300, y + 50], 12, fill=(52, 90, 200))
        d.text((48, y), s, font=font(32, "b" if s == "내보내기" else "r"), fill=(240, 240, 244))
    boxes["heading"] = text_box(d, (420, 120), "내보내기 설정", font(60, "b"), (245, 245, 248))
    rows = [("해상도", "1080 × 1920"), ("프레임", "30 fps"), ("자막", None), ("배경음악", "-32 LUFS")]
    for i, (k, v) in enumerate(rows):
        y = 290 + i * 110
        d.line([420, y + 80, 1220, y + 80], fill=(55, 56, 64), width=2)
        boxes[f"row{i + 1}_label"] = text_box(d, (420, y), k, font(42), (190, 192, 200))
        if v:
            boxes[f"row{i + 1}_value"] = text_box(d, (820, y), v, font(42, "b"), (245, 245, 248))
        else:
            d.rounded_rectangle([820, y + 2, 930, y + 58], 28, fill=(52, 120, 246)); d.ellipse([876, y + 8, 922, y + 52], fill=(255, 255, 255))
            boxes["toggle"] = [820, y + 2, 110, 56]
    d.rounded_rectangle([1300, 150, 1820, 700], 24, fill=(44, 46, 54))
    pv = gradient(440, 400, (255, 140, 90), (120, 60, 200)).filter(ImageFilter.GaussianBlur(2))
    im.paste(pv, (1340, 190)); d.text((1340, 610), "미리보기", font=font(34), fill=(200, 200, 210))
    boxes["preview"] = [1300, 150, 520, 550]
    d.rounded_rectangle([1380, 820, 1720, 920], 18, fill=(255, 99, 71))
    tb = d.textbbox((0, 0), "내보내기", font=font(44, "b"))
    d.text((1550 - (tb[2] - tb[0]) / 2, 870 - (tb[3] - tb[1]) / 2 - tb[1]), "내보내기", font=font(44, "b"), fill=(255, 255, 255))
    boxes["button"] = [1380, 820, 340, 100]
    boxes["_설명"] = "좌표는 [x, y, w, h], 원본 1920x1080 픽셀. 글꼴에 따라 몇 px 다를 수 있다."
    im.save(OUT / "screen.png")
    (OUT / "boxes.json").write_text(json.dumps(boxes, ensure_ascii=False, indent=1), encoding="utf-8")
    return boxes


def scene_photo(w, h, sharp=True, hue=0):
    rng = np.random.default_rng(5 + hue)
    im = gradient(w, h, (20 + hue, 40, 80), (240, 150 - hue, 90)); d = ImageDraw.Draw(im, "RGBA")
    for _ in range(40):                                   # 빛망울
        x, y, r = rng.integers(0, w), rng.integers(0, h), rng.integers(20, max(30, w // 9))
        d.ellipse([x - r, y - r, x + r, y + r], fill=(255, 230, 200, int(rng.integers(20, 70))))
    d.ellipse([w * .3, h * .55, w * .7, h * .95], fill=(30, 25, 40, 230))      # 앞에 놓인 둥근 물건(그릇 같은)
    d.ellipse([w * .36, h * .58, w * .64, h * .7], fill=(250, 200, 120, 255))
    if not sharp:
        im = im.filter(ImageFilter.GaussianBlur(9))
        im = Image.blend(im, Image.new("RGB", im.size, (128, 128, 128)), .35)
    return im


def tiles():
    cols = [((255, 120, 80), (120, 40, 160)), ((40, 180, 160), (20, 60, 120)), ((250, 210, 60), (230, 90, 60)),
            ((90, 120, 255), (30, 20, 80)), ((240, 90, 160), (80, 30, 90))]
    for i, (a, b) in enumerate(cols, 1):
        im = gradient(800, 800, a, b); d = ImageDraw.Draw(im)
        d.text((60, 520), f"결과 {i}", font=font(150, "b"), fill=(255, 255, 255))
        im.save(OUT / f"tile{i}.jpg", quality=90)


def talk_frame():
    im = gradient(1920, 1080, (58, 52, 48), (24, 22, 22)); d = ImageDraw.Draw(im, "RGBA")
    for x in range(0, 1920, 160):                          # 뒤 책장 같은 세로 줄
        d.rectangle([x, 80, x + 120, 700], fill=(80, 64, 50, 90))
    d.ellipse([700, 640, 1220, 1300], fill=(40, 60, 110, 255))   # 어깨
    d.ellipse([835, 260, 1085, 560], fill=(230, 190, 160, 255))  # 얼굴(가운데 x 960, y 410)
    d.text((40, 1010), "시험용 화면 — 사람 자리", font=font(30), fill=(220, 220, 220))
    im.save(OUT / "_talk.png")


SCRIPT = ["쇼츠는 처음 3초가 전부입니다.", "그래서 결론부터 보여 줍니다.", "자막은 한 줄로 짧게,", "지금 말하는 낱말만 강조합니다.",
          "효과음은 작게,", "꼭 필요한 곳에만 넣습니다.", "마지막에는 다음 행동을 알려 줍니다."]


def words_json():
    t = .5; ws = []; segs = []
    for sent in SCRIPT:
        s0 = t
        for w in sent.split():
            d = .18 + .07 * len(w)
            ws.append({"s": round(t, 2), "e": round(t + d, 2), "w": w}); t += d + .06
        segs.append({"start": round(s0, 2), "end": round(t, 2), "text": sent}); t += .45
    (OUT / "talk_demo.words.json").write_text(json.dumps({"clip": "talk_demo", "segments": segs, "words": ws}, ensure_ascii=False, indent=1),
                                               encoding="utf-8")
    return ws, t


def speechy(ws, dur):
    """말소리 '비슷한' 소리 — 낱말마다 음절 수만큼 짧은 모음 소리. 진짜 말은 아니고 소리 크기 · 자막 시각 확인용."""
    n = int(SR * dur); y = np.zeros(n); rng = np.random.default_rng(1)
    for w in ws:
        k = max(1, len(w["w"])); span = (w["e"] - w["s"]) / k
        for j in range(k):
            t0 = w["s"] + j * span; m = int(SR * span * .9); tt = np.arange(m) / SR
            f0 = 140 + 30 * rng.random(); env = np.sin(np.pi * tt / (span * .9)) ** 1.5
            v = sum(np.sin(2 * np.pi * f0 * h * tt) / h for h in range(1, 8))
            v += .3 * np.sin(2 * np.pi * (700 + 300 * rng.random()) * tt) + .15 * np.sin(2 * np.pi * (1200 + 400 * rng.random()) * tt)
            i = int(t0 * SR); y[i:i + m] += (v * env * .12)[:max(0, n - i)]
    y += rng.standard_normal(n) * .002
    return np.stack([y, y], 1)


def write_wav(p, y):
    with wave.open(str(p), "wb") as w:
        w.setnchannels(2); w.setsampwidth(2); w.setframerate(SR); w.writeframes((np.clip(y, -1, 1) * 32767).astype("<i2").tobytes())


def video(png, wav, out, dur):
    subprocess.run([ff.ffmpeg(), "-v", "error", "-y", "-loop", "1", "-framerate", "30", "-t", str(dur), "-i", str(png), "-i", str(wav),
                    "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
                    "-c:a", "aac", "-b:a", "160k", "-shortest", str(out)], check=True)


def main():
    global OUT
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    if "--out" in sys.argv:
        OUT = Path(sys.argv[sys.argv.index("--out") + 1]).resolve()
    OUT.mkdir(parents=True, exist_ok=True)
    boxes = screen()
    scene_photo(1080, 1920).save(OUT / "photo.jpg", quality=90)
    scene_photo(1920, 1080, sharp=False).save(OUT / "before.jpg", quality=90)
    scene_photo(1920, 1080, sharp=True).save(OUT / "after.jpg", quality=90)
    tiles(); talk_frame()
    ws, total = words_json()
    write_wav(OUT / "_talk.wav", speechy(ws, total + 1))
    video(OUT / "_talk.png", OUT / "_talk.wav", OUT / "talk_demo.mp4", round(total + 1, 2))
    # 화면 시연 소리: 앞 대본을 그대로 다시 씀(10초)
    write_wav(OUT / "_screen.wav", speechy([w for w in ws if w["e"] < 10], 10))
    video(OUT / "screen.png", OUT / "_screen.wav", OUT / "screen_demo.mp4", 10)
    for f in ("_talk.png", "_talk.wav", "_screen.wav"):
        (OUT / f).unlink()
    print(f"만들었습니다 → {OUT}")
    print("  화면 상자 좌표:", {k: v for k, v in boxes.items() if not k.startswith('_')})
    print(f"  talk_demo 길이 {total + 1:.1f}초 · 낱말 {len(ws)}개")


if __name__ == "__main__":
    main()
