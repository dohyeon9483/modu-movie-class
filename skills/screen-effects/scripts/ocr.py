"""(Windows 전용, 선택) Windows 내장 OCR(한국어)로 프레임에서 글자 위치를 찾는다 — 효과 spec 의 box 좌표를 얻을 때.

    python ocr.py <video> <초> [찾을 문구]
찾을 문구를 주면 그 문구를 덮는 줄의 상자 [x, y, w, h] 를 돌려준다(원본 1920x1080 좌표 — spec 에 그대로 넣는다).
필요한 것: Windows 전용. python -m pip install winrt-runtime winrt-Windows.Media.Ocr winrt-Windows.Graphics.Imaging winrt-Windows.Storage winrt-Windows.Storage.Streams winrt-Windows.Foundation winrt-Windows.Foundation.Collections winrt-Windows.Globalization Windows 설정에 한국어 OCR 언어 팩이 있어야 한다.
맥 · 리눅스에서는 정지컷(stills-sheet)을 보고 좌표를 눈으로 잡거나, Claude 에게 정지컷을 보여 주고 좌표를 물어본다.
"""
import asyncio, subprocess, sys
from pathlib import Path
import numpy as np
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
from winrt.windows.media.ocr import OcrEngine
from winrt.windows.globalization import Language
from winrt.windows.graphics.imaging import SoftwareBitmap, BitmapPixelFormat, BitmapAlphaMode
from winrt.windows.storage.streams import DataWriter


def grab(video, t, scale=2):
    """t 초 프레임을 BGRA 로. 화면 글자가 작아서 2배 키워 인식률을 올린다."""
    w, h = 1920 * scale, 1080 * scale
    raw = subprocess.run([ff.ffmpeg(), "-v", "error", "-ss", str(t), "-i", str(video), "-frames:v", "1",
                          "-vf", f"scale={w}:{h}:flags=lanczos", "-f", "rawvideo", "-pix_fmt", "bgra", "-"],
                         capture_output=True, check=True).stdout
    if len(raw) != w * h * 4:        # 영상 끝을 넘긴 시각 등 — 프레임이 없으면 글자도 없다
        return None, scale
    return np.frombuffer(raw, np.uint8).reshape(h, w, 4), scale


async def _ocr(img):
    h, w = img.shape[:2]
    dw = DataWriter(); dw.write_bytes(img.tobytes())
    bmp = SoftwareBitmap.create_copy_from_buffer(dw.detach_buffer(), BitmapPixelFormat.BGRA8, w, h)
    eng = OcrEngine.try_create_from_language(Language("ko"))
    return await eng.recognize_async(bmp)


def lines(video, t):
    img, s = grab(video, t)
    if img is None:
        return []
    res = asyncio.run(_ocr(img))
    out = []
    for ln in res.lines:
        ws = list(ln.words)
        x0 = min(w.bounding_rect.x for w in ws); y0 = min(w.bounding_rect.y for w in ws)
        x1 = max(w.bounding_rect.x + w.bounding_rect.width for w in ws)
        y1 = max(w.bounding_rect.y + w.bounding_rect.height for w in ws)
        out.append({"text": ln.text, "box": [round(x0 / s), round(y0 / s), round((x1 - x0) / s), round((y1 - y0) / s)],
                    "words": [{"t": w.text, "box": [round(w.bounding_rect.x / s), round(w.bounding_rect.y / s),
                                                    round(w.bounding_rect.width / s), round(w.bounding_rect.height / s)]}
                              for w in ws]})
    return out


def norm(s):
    return "".join(s.split())


def find(video, t, phrase):
    """문구가 들어 있는 줄을 찾고, 그 줄 안에서 문구에 해당하는 낱말들의 상자만 합친다."""
    key = norm(phrase)
    best = None
    for ln in lines(video, t):
        lt = norm(ln["text"])
        if key in lt or lt in key and len(lt) >= len(key) * 0.6:
            ws = ln["words"]
            # 낱말을 이어 붙이며 문구 구간을 찾는다
            for i in range(len(ws)):
                acc = ""
                for j in range(i, len(ws)):
                    acc += norm(ws[j]["t"])
                    if key in acc or (acc in key and j == len(ws) - 1):
                        sel = ws[i:j + 1]
                        x0 = min(w["box"][0] for w in sel); y0 = min(w["box"][1] for w in sel)
                        x1 = max(w["box"][0] + w["box"][2] for w in sel); y1 = max(w["box"][1] + w["box"][3] for w in sel)
                        cand = [x0, y0, x1 - x0, y1 - y0]
                        if best is None or cand[2] < best[2]:
                            best = cand
                        break
                    if not key.startswith(acc) and key not in acc:
                        break
    return best


if __name__ == "__main__":
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    v, t = sys.argv[1], float(sys.argv[2])
    if len(sys.argv) > 3:
        print(find(v, t, sys.argv[3]))
    else:
        for ln in lines(v, t):
            print(ln["box"], ln["text"])
