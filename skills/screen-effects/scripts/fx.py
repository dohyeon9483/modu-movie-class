"""화면 효과 렌더러 — 가로(1920x1080) 화면 녹화·촬영본 위에 확대·네모·밑줄·체크·자막 같은 효과를 얹는다.

    python fx.py <spec.json>

spec 한 장이 영상 한 구간의 효과 목록이다. 시간은 초(영상 기준), 좌표는 원본 1920x1080 픽셀.
원본이 1920x1080 이 아니면 먼저 맞춘다: ffmpeg -i 원본.mp4 -vf scale=1920:1080 -c:a copy 원본_1080p.mp4
키 전체는 screen-effects/reference/spec_screen.md, 예시는 screen-effects/examples/screen_demo.json.
- zoom                              : 카메라. box 영역으로 밀어 들어갔다가 t1 에 빠진다
- box/underline/circle/check/spot   : 화면 부위에 붙는 표시(월드 좌표). 확대를 따라 움직인다
- caption/ref                       : 화면에 고정된 강조자막·참고자료 카드
- board                             : 분할 보드. 화면 녹화가 카드로 줄어들고(카메라) 옆에 단계 목록
- hl/hand                           : 형광펜·손글씨 주석(월드 좌표)
- hdr/map/kinetic/recap             : 소주제 머리말·장 지도·핵심 문장·마무리 요약. kinetic/recap 은 뒤 화면을 흐린다
- broll                             : 외부 스톡 영상·이미지를 그 구간에 끼워 넣는다(file, from, kb, pan, credit)
- title/keyword/tags/doc/contrast/odometer/cards/road : 그래픽 카드(overlay.html)
- pip                               : 강사 창(원형·둥근 사각) — 원본 영상을 실시간으로 잘라 넣는다
- reframe                           : 카메라가 화면을 키우며 사람을 한쪽으로 밀고 반대쪽은 보드
- divider                           : 간지(장 구분 카드) — 새 주제가 시작될 때. sfx 로 '슉'
- whip                              : 휩 전환(화면이 휙 밀려나며 장면 전환 + 모션 블러, '슉' 효과음) — t, dur, dir, sfx
- subs                              : 디자인 말자막(영상에 넣음). words.json 에서 큐를 만든다(words, line, replace, keywords, one_line)
                                      style: box(기본) · pill(알약형) · card(밝은 카드형) · flat(이러닝형)
- illust                            : (실험) SVG 일러스트가 외곽선부터 그려지고 색이 찬다(svg_file, x, y, w, full, label)
- badge/crumb/def/nametag/ktext/feature/goals/quiz/summary : 이러닝 효과(theme "elearn")
                                      subs style "flat"(본고딕·직각·반투명), divider·reframe(board_side:"left") 의 이러닝 모양

확대는 OpenCV 서브픽셀 변환, 표시는 overlay.html(SVG/CSS)을 투명 배경으로 찍어 합성한다.
표시는 확대된 좌표에서 다시 그리므로 선 굵기·글자 크기가 확대 배율과 무관하게 일정하다.

spec 최상위 옵션
  src, out          : 경로. 상대경로면 spec 파일 위치 기준
  t0, t1            : 소스에서 이 구간만 렌더 (생략하면 전체)
  mode              : "burn"(기본, mp4) | "alpha"(표시만 투명 ProRes 4444 .mov — 프리미어 V2 용)
  overlay_fps       : 표시를 몇 fps 로 찍을지 (기본 30. 60fps 소스면 한 장을 두 프레임에 쓴다 → 약 2배 빠름)
  scene_guard       : 기본 true. 월드 좌표 표시는 화면 전환·스크롤 시점에서 자동으로 끝낸다.
                      효과마다 "keep": true 면 가드를 받지 않는다
  theme             : 없으면 기본(파랑 강조·Pretendard). "night" = 나이트(차콜 질감·노란 칩·빨간 주석)
                      "elearn" = 이러닝(밝은 바탕·파랑+네이비·G마켓 산스 제목·본고딕 말자막)
  sfx_lib           : true 면 효과마다 어울리는 소리(_shared/sfx.py)를 자동으로 붙인다
"""
import sys
import json, os, subprocess, sys, time
from pathlib import Path
import av, cv2, numpy as np
from playwright.sync_api import sync_playwright

# 윈도 콘솔(cp949)에서 -h · 한글 출력이 깨지지 않게
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))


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

from scenes import cuts as scene_cuts  # noqa: E402
import ff  # noqa: E402

try:
    sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

W, H = 1920, 1080
WORLD = {"box", "underline", "circle", "check", "spot", "hl", "hand"}
BLUR = {"kinetic", "recap", "chart"}   # 뒤 화면을 흐리는 전체 화면 효과


def ease(x):  # easeInOutCubic
    x = min(1.0, max(0.0, x))
    return 4 * x ** 3 if x < .5 else 1 - (-2 * x + 2) ** 3 / 2


def _c(x):
    return min(1.0, max(0.0, x))


CURVES = {"inout": ease, "linear": _c, "out": lambda x: float(np.sin(_c(x) * np.pi / 2)),
          "in": lambda x: float(1 - np.cos(_c(x) * np.pi / 2))}


def zoom_target(box, margin=1.12, max_s=3.0):
    """box 를 16:9 로 넓혀 화면을 채우는 (s, cx, cy). 화면 밖이 보이지 않게 중심을 안으로 민다."""
    x, y, w, h = box
    cx, cy = x + w / 2, y + h / 2
    s = min(W / (w * margin), H / (h * margin), max_s)
    hw, hh = W / (2 * s), H / (2 * s)
    return s, min(max(cx, hw), W - hw), min(max(cy, hh), H - hh)


def board_geom(b):
    """분할 보드: box(원본 영역)를 card 에 맞춰 넣는 배율과 위치. overlay.html 의 boardGeom() 과 같은 식."""
    cx, cy, cw, ch = b.get("card", (96, 190, 1000, 660))
    x, y, w, h = b["box"]
    sc = min(cw / w, ch / h)
    return sc, cx + cw / 2 - (x + w / 2) * sc, cy + ch / 2 - (y + h / 2) * sc


def board_p(b, t):
    d = b.get("ease", .8)
    return ease((t - b["t0"]) / d) if t < b["t0"] + d else (ease((b["t1"] - t) / d) if t > b["t1"] - d else 1.0)


def camera(t, zooms, dur=.7, boards=(), reframes=()):
    ident = (1.0, W / 2, H / 2)
    for r in reframes:                     # 리프레임: 강사(speaker_x)를 to_x 로, 위쪽은 top 만큼 — 화면 밖으로 밀 수 있다(빈 쪽은 보드가 덮음)
        if r["t0"] <= t <= r["t1"]:
            p = reframe_p(r, t)
            s = 1 + (r.get("scale", 1.3) - 1) * p
            sx = r.get("speaker_x", 960)
            scr = sx + (r.get("to_x", 470) - sx) * p
            return s, sx - (scr - W / 2) / s, (H / 2 - r.get("top", -80) * p) / s
    for b in boards:                       # 보드가 확대보다 먼저. 화면 좌표 = 원본 * s + (ox, oy)
        if b["t0"] <= t <= b["t1"]:
            sc, ox, oy = board_geom(b)
            p = board_p(b, t)
            s = 1 + (sc - 1) * p
            return s, (W / 2 - ox * p) / s, (H / 2 - oy * p) / s
    for z in zooms:
        if not z["t0"] <= t <= z["t1"]:
            continue
        tgt = zoom_target(z["box"], z.get("margin", 1.12), z.get("max", 3.0))
        if z.get("rate"):                   # 속도 기반: 초당 rate 만큼 커지다가 목표 배율에서 멈춤 — 거의 못 느끼게
            s = min(tgt[0], 1 + z["rate"] * (t - z["t0"]))
            a = (s - 1) / (tgt[0] - 1) if tgt[0] != 1 else 1
            return s, ident[1] + (tgt[1] - ident[1]) * a, ident[2] + (tgt[2] - ident[2]) * a
        # 들어갈 때(ease_in)와 나올 때(ease_out)를 따로. 0 이면 한 번에
        #   cut:true            → 둘 다 0 (두 번째 카메라처럼 바로 잘라 들어가고 바로 풀림)
        #   ease_in:2.5, ease_out:0 → 천천히 밀고 들어갔다가 다음 컷에서 한 번에 풀림
        #   ease_in:"full"      → 구간 전체에 걸쳐 들어간다(끝나는 순간 목표 배율)
        #   curve: inout(기본, 처음·끝 부드럽게) · linear(일정한 속도) · out(바로 움직여 점점 느려짐) · in(점점 빨라짐)
        d = z.get("ease", dur)
        di, do = (0, 0) if z.get("cut") else (z.get("ease_in", d), z.get("ease_out", d))
        if di == "full":
            di = z["t1"] - z["t0"] - (do or 0)
        cv = CURVES.get(z.get("curve", "inout"), ease)
        if di > 0 and t < z["t0"] + di:
            k = cv((t - z["t0"]) / di)
        elif do > 0 and t > z["t1"] - do:
            k = cv((z["t1"] - t) / do)
        else:
            k = 1
        s = float(np.exp(np.log(tgt[0]) * k))          # 배율은 로그 공간에서 보간해야 속도가 고르다
        a = (s - 1) / (tgt[0] - 1) if tgt[0] != 1 else k  # 중심은 배율 진행에 맞춰 이동
        return s, ident[1] + (tgt[1] - ident[1]) * a, ident[2] + (tgt[2] - ident[2]) * a
    return ident


def warp(img, cam):
    s, cx, cy = cam
    if abs(s - 1) < 1e-4:
        return img
    M = np.float32([[s, 0, W / 2 - s * cx], [0, s, H / 2 - s * cy]])
    return cv2.warpAffine(img, M, (W, H), flags=cv2.INTER_CUBIC, borderMode=cv2.BORDER_REPLICATE)


def blur_amount(t, fx):
    """kinetic/recap 이 떠 있는 동안 뒤 화면을 흐리는 정도 0~1."""
    k = 0.0
    for e in fx:
        if e["t0"] <= t <= e["t1"]:
            kin = 1.0 if e.get("snap_in") else ease((t - e["t0"]) / .4)
            kout = 1.0 if e.get("snap_out") else ease((e["t1"] - t) / .35)
            k = max(k, min(kin, kout))
    return k


class Broll:
    """B-roll 소스 하나. 영상은 앞에서부터 차례로 읽고(구간 안에서 시간이 뒤로 가지 않으므로), 이미지는 켄번스로 천천히 민다.
    결과는 화면 크기(1920x1080)를 꽉 채우도록 잘라 맞춘다(cover)."""

    def __init__(self, e, base):
        self.e = e
        p = resolve(e["file"], base)
        self.img = None
        if p.suffix.lower() in (".jpg", ".jpeg", ".png", ".webp"):
            from PIL import Image
            self.img = np.asarray(Image.open(p).convert("RGB"))[:, :, ::-1].copy()
        else:
            self.c = av.open(str(p)); self.s = self.c.streams.video[0]
            off = float(e.get("from", 0))
            if off > 0:
                self.c.seek(int(off / self.s.time_base), stream=self.s)
            self.it = self.c.decode(self.s); self.cur = None; self.cur_t = -1.0; self.off = off

    @staticmethod
    def cover(img, zoom=1.0, ax=.5, ay=.5):
        h, w = img.shape[:2]
        sc = max(W / w, H / h) * zoom
        r = cv2.resize(img, (int(round(w * sc)), int(round(h * sc))), interpolation=cv2.INTER_AREA if sc < 1 else cv2.INTER_CUBIC)
        x0 = int((r.shape[1] - W) * ax); y0 = int((r.shape[0] - H) * ay)
        return r[y0:y0 + H, x0:x0 + W]

    def frame(self, tr):
        e = self.e
        if self.img is not None:                 # 켄번스: 1.0 → 1.0+kb 로 천천히, pan 방향(ax,ay)
            dur = max(e["t1"] - e["t0"], .1)
            kb = e.get("kb", .08); z = 1 + kb * min(1.0, max(0.0, tr / dur))
            return self.cover(self.img, z, *e.get("pan", (.5, .5)))
        target = self.off + tr
        while self.cur_t < target - 1e-3:
            try:
                f = next(self.it)
            except StopIteration:
                break                            # 소스가 짧으면 마지막 프레임에서 멈춘다
            self.cur = f.to_ndarray(format="bgr24"); self.cur_t = float(f.pts * self.s.time_base)
        return self.cover(self.cur) if self.cur is not None else None

    def alpha(self, t):
        e = self.e; fi = e.get("fade_in", .35); fo = e.get("fade_out", .35)
        a = 1.0
        if fi > 0:
            a = min(a, (t - e["t0"]) / fi)
        if fo > 0:
            a = min(a, (e["t1"] - t) / fo)
        return max(0.0, min(1.0, a))


def reframe_p(r, t):
    di, do = r.get("ease_in", 1.2), r.get("ease_out", 0)
    if t < r["t0"] + di:
        return ease((t - r["t0"]) / di)
    if do > 0 and t > r["t1"] - do:
        return ease((r["t1"] - t) / do)
    return 1.0


def _eo(x):  # overlay.html easeOut 과 같은 식
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def apply_pips(img, raw, t, pips):
    """강사 창: 원본 프레임(raw)의 crop 영역을 원형·둥근 사각 창에 실시간으로 넣는다. 테두리는 overlay.html 의 pip 이 그린다.
    등장 크기·투명도는 overlay 의 life(.35,.3)·easeOut 과 같은 식이어야 테두리와 맞는다."""
    for e in pips:
        if not e["t0"] <= t <= e["t1"]:
            continue
        o = 0.0 if (t < e["t0"] or t > e["t1"]) else min(1.0, max(0.0, (e["t1"] - t) / .3))
        k = _eo((t - e["t0"]) / .35) * o
        if k <= 0:
            continue
        sc = .9 + .1 * k
        x0, y0, cw, ch = e["crop"]
        if e.get("shape") == "rect":
            w, h = e["w"] * sc, e["h"] * sc
            X, Y = e["x"] + e["w"] / 2 - w / 2, e["y"] + e["h"] / 2 - h / 2
        else:
            w = h = 2 * e["r"] * sc
            X, Y = e["cx"] - w / 2, e["cy"] - h / 2
        W2, H2 = max(2, int(round(w))), max(2, int(round(h)))
        src = raw[max(0, y0):y0 + ch, max(0, x0):x0 + cw]
        s = max(W2 / src.shape[1], H2 / src.shape[0])
        r_ = cv2.resize(src, (max(W2, int(round(src.shape[1] * s))), max(H2, int(round(src.shape[0] * s)))), interpolation=cv2.INTER_AREA)
        ox, oy = (r_.shape[1] - W2) // 2, (r_.shape[0] - H2) // 2
        patch_ = r_[oy:oy + H2, ox:ox + W2].astype(np.float32)
        yy, xx = np.mgrid[0:H2, 0:W2].astype(np.float32) + .5
        if e.get("shape") == "rect":
            rad = 12.0 * sc
            dx = np.maximum(np.abs(xx - W2 / 2) - (W2 / 2 - rad), 0); dy = np.maximum(np.abs(yy - H2 / 2) - (H2 / 2 - rad), 0)
            m = np.clip(rad - np.sqrt(dx * dx + dy * dy) + .5, 0, 1)
        else:
            rr = W2 / 2
            m = np.clip(rr - np.sqrt((xx - rr) ** 2 + (yy - rr) ** 2) + .5, 0, 1)
        a = (m * k)[:, :, None]
        X0, Y0 = int(round(X)), int(round(Y))
        xa, ya = max(0, X0), max(0, Y0); xb, yb = min(W, X0 + W2), min(H, Y0 + H2)
        if xb <= xa or yb <= ya:
            continue
        reg = img[ya:yb, xa:xb].astype(np.float32)
        pp = patch_[ya - Y0:yb - Y0, xa - X0:xb - X0]; aa = a[ya - Y0:yb - Y0, xa - X0:xb - X0]
        img[ya:yb, xa:xb] = (reg * (1 - aa) + pp * aa).astype(np.uint8)
    return img


def blend(base, rgba):
    a = rgba[:, :, 3:4].astype(np.float32) / 255.0
    if not a.any():
        return base
    return (base.astype(np.float32) * (1 - a) + rgba[:, :, :3].astype(np.float32) * a).astype(np.uint8)


def roi(rgba):
    """투명 레이어에서 그려진 부분의 상자만 잘라 둔다 → (y0, x0, rgb, 알파 0~1). 아무것도 없으면 None."""
    ys, xs = np.nonzero(rgba[:, :, 3])
    if not len(ys):
        return None
    y0, y1, x0, x1 = ys.min(), ys.max() + 1, xs.min(), xs.max() + 1
    part = rgba[y0:y1, x0:x1]
    return y0, x0, part[:, :, :3].astype(np.float32), part[:, :, 3:4].astype(np.float32) / 255.0


def blend_roi(base, r):
    """그려진 상자 안만 합성한다. blend() 와 결과가 같고, 화면 전체 부동소수 합성(프레임당 수십 ms)을 피한다."""
    y0, x0, rgb, a = r
    reg = base[y0:y0 + rgb.shape[0], x0:x0 + rgb.shape[1]]
    reg[:] = (reg.astype(np.float32) * (1 - a) + rgb * a).astype(np.uint8)
    return base


def resolve(p, base):
    p = Path(p)
    return p if p.is_absolute() else (base / p).resolve()


def _wrap2(words, L):
    """낱말 목록을 1~2줄로. 한 줄에 들어가면 한 줄, 아니면 아랫줄이 조금 더 긴 쪽으로 균형 있게."""
    txt = " ".join(words)
    if len(txt) <= L + 2 or len(words) < 2:
        return [txt]
    best, bi = 1e9, 1
    for i in range(1, len(words)):
        a, b = " ".join(words[:i]), " ".join(words[i:])
        cost = abs(len(a) - len(b)) + (0 if len(b) >= len(a) else 3) + (0 if words[i - 1][-1:] in ",?!" else 2)
        cost += 100 * max(0, len(a) - L - 2) + 100 * max(0, len(b) - L - 2)
        nxt, prv = words[i], words[i - 1]               # 숫자와 단위("천만 / 원이"), 의존명사 앞에서는 끊지 않는다
        if (len(nxt) <= 3 and nxt[:1] in "원명개건배년달시분초수것줄") or prv[-1:].isdigit() or prv in ("몇", "한", "두", "세", "월"):
            cost += 12
        if cost < best:
            best, bi = cost, i
    return [" ".join(words[:bi]), " ".join(words[bi:])]


def load_subs(effects, base):
    """subs 효과: words.json(낱말 시각)에서 말자막 큐를 만든다(talk-cut 의 transcribe.py 가 만드는 형식).
    한 줄 line(22)자, 최대 2줄. 넘치면 낱말 시각으로 쪼갠다(쉼표 뒤 우선). 문장 끝 마침표는 뺀다.
    replace: {"틀린": "맞는"} 은 STT 오인식 교정(근거가 있는 것만, 계획서에 표시된다)."""
    for e in effects:
        if e.get("type") != "subs" or e.get("cues") or not e.get("words"):
            continue
        L = e.get("line", 22); rep = e.get("replace", {})
        d = json.loads(resolve(e["words"], base).read_text(encoding="utf-8"))
        ws = [(w["s"], w["e"], w["w"].strip()) for w in d["words"] if w["w"].strip()]
        segs = d.get("segments") or [{"start": ws[0][0], "end": ws[-1][1]}]
        cues = []
        for sg in segs:
            sw = [w for w in ws if sg["start"] - .05 <= w[0] < sg["end"] - .01]
            # 2줄(2L)에 안 들어가면 k 조각으로 균등하게 — 이상적인 자리 ±8자 안에 문장부호(. , ?)가 있으면 그 뒤에서 자른다
            full = " ".join(x[2] for x in sw)
            per = (L + 2) if e.get("one_line") else (2 * L - 2)      # 한 줄 자막이면 조각 = 한 줄
            k = max(1, -(-len(full) // per))
            ends, acc = [], 0
            for x in sw:
                acc += len(x[2]) + 1; ends.append(acc)
            cuts, last = [], -1
            for j in range(1, k):
                ideal = len(full) * j / k
                cand = [i for i in range(last + 1, len(sw) - 1)]
                if not cand:
                    break
                score = lambda i: abs(ends[i] - ideal) - (8 if sw[i][2][-1:] in ".,?!" else 0)
                i = min(cand, key=score); cuts.append(i); last = i
            chunks, prev = [], 0
            for i in cuts + [len(sw) - 1]:
                chunks.append(sw[prev:i + 1]); prev = i + 1
            chunks = [c for c in chunks if c]
            for ch in chunks:
                words = [x[2] for x in ch]
                txt = " ".join(words)
                for a, b in rep.items():
                    txt = txt.replace(a, b)
                txt = txt[:-1] if txt.endswith(".") else txt
                for kw in e.get("keywords", []):         # 핵심어 강조(스타일마다 노란 글자 / 형광펜) — 큐마다 처음 한 번
                    if kw in txt:
                        txt = txt.replace(kw, f"<mark>{kw}</mark>", 1)
                cues.append({"s": round(ch[0][0], 3), "e": round(ch[-1][1], 3),
                             "lines": [txt] if e.get("one_line") else _wrap2(txt.split(" "), L)})
        for a, b in zip(cues, cues[1:]):                 # 사이가 0.35초 안이면 이어 붙여 깜빡임을 없앤다
            if 0 < b["s"] - a["e"] < .35:
                a["e"] = b["s"]
        off = e.get("offset", 0)                          # spec 의 t0 만큼 당긴다(부분 렌더)
        e["cues"] = [dict(c, s=c["s"] - off, e=c["e"] - off) for c in cues]
        e.setdefault("t0", 0); e.setdefault("t1", 1e9)


def apply_whips(img, t, whips):
    """휩 전환: t 를 가운데로 dur 동안 화면이 dir 쪽으로 휙 밀려나고(가속) 새 장면이 반대쪽에서 밀려 들어온다(감속).
    가운데에서 이동·모션 블러가 가장 커서 장면이 바뀌는 순간이 가려진다. np.roll 이라 빈 곳이 없다."""
    for w in whips:
        d = w.get("dur", .5); a = w["t"] - d / 2
        if not a <= t <= a + d:
            continue
        u = (t - a) / d; sg = -1 if w.get("dir", "left") == "left" else 1
        if u < .5:
            sh = sg * (u / .5) ** 2 * W * .5
        else:
            sh = -sg * (1 - (u - .5) / .5) ** 2 * W * .5
        k = int(w.get("blur", 240) * max(0.0, 1 - abs(u - .5) * 2) ** 1.5) // 2 * 2 + 1
        img = np.roll(img, int(round(sh)), axis=1)
        if k > 2:
            img = cv2.blur(img, (k, 1))
    return img


def whoosh(path, sr=48000, dur=.6, seed=7):
    """'슉' 효과음 — 잡음에 차단 주파수가 올라갔다 내려가는 저역 통과 필터 + 산 모양 볼륨(직접 합성, 외부 소스 아님)."""
    import wave
    rng = np.random.default_rng(seed)
    n = int(sr * dur); x = np.linspace(0, 1, n)
    noise = rng.standard_normal(n)
    fc = 250 + 3800 * np.sin(np.pi * np.clip(x / .9, 0, 1)) ** 2          # 250Hz → 4kHz → 250Hz
    alpha = 1 - np.exp(-2 * np.pi * fc / sr)
    y = np.empty(n); acc = 0.0
    for i in range(n):
        acc += alpha[i] * (noise[i] - acc); y[i] = acc
    env = np.sin(np.pi * np.clip(x, 0, 1)) ** 2 * (1 - .3 * x)
    y = y * env; y = y / (np.abs(y).max() + 1e-9) * .5
    st = np.stack([y * (1 - .35 * x), y * (.65 + .35 * x)], 1)            # 왼→오로 살짝 지나가게
    with wave.open(str(path), "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(sr)
        wf.writeframes((st * 32767).astype("<i2").tobytes())


def mix_sfx(out, times, vol=.3):
    """렌더한 mp4 에 효과음을 times(초) 에 섞는다. 영상은 그대로 복사."""
    if not times:
        return
    tmp = out.with_name(out.stem + "_sfx" + out.suffix); wav = out.with_name("_whoosh.wav")
    whoosh(wav)
    n = len(times)
    fl = f"[1:a]asplit={n}" + "".join(f"[s{i}]" for i in range(n)) + ";" if n > 1 else "[1:a]acopy[s0];"
    for i, tm in enumerate(times):
        ms = max(0, int((tm - .3) * 1000))
        fl += f"[s{i}]adelay={ms}|{ms},volume={vol}[d{i}];"
    fl += "[0:a]" + "".join(f"[d{i}]" for i in range(n)) + f"amix=inputs={n + 1}:normalize=0:duration=first[a]"
    subprocess.run([ff.ffmpeg(), "-v", "error", "-y", "-i", str(out), "-i", str(wav), "-filter_complex", fl,
                    "-map", "0:v", "-map", "[a]", "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", str(tmp)], check=True)
    tmp.replace(out); wav.unlink(missing_ok=True)


def lib_events(marks, spec):
    """효과음 사전(sfx.py) 모드: 효과마다 어울리는 소리를 그 효과가 뜨는 순간(t0)에 붙인다.
    효과의 "sfx": false 면 소리 없음, "sfx": "check" 처럼 이름을 주면 그 소리. spec "sfx_events": [{t, name, gain}] 은 그대로 더한다."""
    from sfx import for_effect
    ev = []
    for e in marks:
        s = e.get("sfx", True)
        if s is False:
            continue
        hit = (s, 0.0, 1.0) if isinstance(s, str) else for_effect(e["type"])
        if hit:
            t = e.get("t", e.get("t0", 0)) + hit[1]
            ev.append((max(0.0, t), hit[0], hit[2]))
            if e["type"] == "zoom" and e.get("t1") and e.get("ease_out", 1):   # 확대가 풀릴 때
                ev.append((e["t1"] - .2, "fall", .6))
    ev += [(x["t"], x["name"], x.get("gain", 1.0)) for x in spec.get("sfx_events", [])]
    return ev


def mix_lib(out, events, vol=.22):
    """사전 소리들을 한 트랙으로 합쳐 mp4 소리에 섞는다(영상은 복사)."""
    if not events:
        return
    import wave
    from sfx import mix, SR
    dur = ff.duration(out)
    trk = mix(np.zeros((int(SR * (dur + 3)), 2), np.float32), events, vol)
    wav = out.with_name("_sfxlib.wav"); tmp = out.with_name(out.stem + "_sfx" + out.suffix)
    with wave.open(str(wav), "wb") as wf:
        wf.setnchannels(2); wf.setsampwidth(2); wf.setframerate(SR); wf.writeframes((np.clip(trk, -1, 1) * 32767).astype("<i2").tobytes())
    subprocess.run([ff.ffmpeg(), "-v", "error", "-y", "-i", str(out), "-i", str(wav), "-filter_complex",
                    "[0:a][1:a]amix=inputs=2:normalize=0:duration=first[a]", "-map", "0:v", "-map", "[a]", "-c:v", "copy",
                    "-c:a", "aac", "-b:a", "192k", str(tmp)], check=True)
    tmp.replace(out); wav.unlink(missing_ok=True)


def load_svgs(effects, base):
    """illust 의 svg_file 을 읽어 svg 문자열로 넣는다(overlay 는 file:// 을 직접 못 읽으므로)."""
    for e in effects:
        if e.get("svg_file") and not e.get("svg"):
            e["svg"] = resolve(e["svg_file"], base).read_text(encoding="utf-8")


def prepare(spec, base, src):
    fx = [dict(e) for e in spec["effects"] if not e.get("skip")]   # 계획서에서 체크 해제한 효과
    for e in fx:                                   # 카드 이미지는 file:// 로 넘긴다
        if e.get("img") and not str(e["img"]).startswith(("http", "file:", "data:")):
            e["img"] = resolve(e["img"], base).as_uri()
    load_svgs(fx, base)
    load_subs(fx, base)
    # 휩 전환 가운데(±0.3초)에서 시작·끝나는 효과는 그 순간으로 맞추고 페이드를 없앤다 — 새 장면이 전환 순간에 이미 다 떠 있어야 한다
    for w in [e for e in fx if e["type"] == "whip"]:
        for e in fx:
            if e is w or e["type"] in ("whip", "subs", "zoom"):
                continue
            if abs(e["t0"] - w["t"]) <= .3:
                e["t0"], e["snap_in"] = w["t"], True
            if abs(e["t1"] - w["t"]) <= .3:
                e["t1"], e["snap_out"] = w["t"], True
    zooms = [e for e in fx if e["type"] == "zoom"]
    marks = [e for e in fx if e["type"] != "zoom"]
    if spec.get("scene_guard", True):
        t_off = spec.get("t0", 0)
        cs = [c - t_off for c in scene_cuts(src)]
        for e in marks:
            if e["type"] in WORLD and not e.get("keep"):
                nxt = [c for c in cs if e["t0"] + .3 < c < e["t1"]]
                if nxt:
                    print(f"  [가드] {e['type']} {e['t0']}~{e['t1']} → 화면 전환 {nxt[0]}s 에서 끝냄")
                    e["t1"] = nxt[0]
        # 가드가 1.5초도 안 남기면 깜빡임으로 보인다(0.5초짜리 네모처럼) → 빼고 알린다.
        # 그 대상이 정말 필요하면 spec 에서 시점을 전환 뒤로 옮기거나, 전환 뒤에도 같은 자리면 "keep": true.
        short = [e for e in marks if e["type"] in WORLD and e["t1"] - e["t0"] < 1.5]
        for e in short:
            print(f"  [가드] {e['type']} {e['t0']}~{e['t1']} → 1.5초 미만이라 뺌. spec 시점·keep 을 검토할 것")
        marks = [e for e in marks if e not in short]
    return zooms, marks


def open_page(p, marks, theme=None):
    b = p.chromium.launch(args=["--allow-file-access-from-files"])
    page = b.new_page(viewport={"width": W, "height": H})
    page.goto((HERE / "overlay.html").resolve().as_uri())
    page.wait_for_load_state("networkidle")
    page.evaluate("document.fonts.ready")
    page.evaluate("t=>setTheme(t)", theme)            # 테마 글꼴까지 받은 뒤에 시작
    page.evaluate("list=>setEffects(list)", marks)
    return b, page


def shot(page):
    png = page.screenshot(omit_background=True, type="png")
    img = cv2.imdecode(np.frombuffer(png, np.uint8), cv2.IMREAD_UNCHANGED)
    if img.shape[2] == 3:      # 화면 전체를 불투명하게 덮으면(장 지도 등) 크롬이 알파 없는 PNG 를 준다
        img = np.dstack([img, np.full(img.shape[:2], 255, np.uint8)])
    return img


def main(spec_path, out_override=None, t_range=None):
    spec_path = Path(spec_path)
    spec = json.loads(spec_path.read_text(encoding="utf-8"))
    base = spec_path.parent
    if t_range:                                   # --from/--to: 그 구간만(확인용)
        spec["t0"], spec["t1"] = t_range
    src = resolve(spec["src"], base)
    out = Path(out_override).resolve() if out_override else resolve(spec["out"], base)
    if not src.exists():
        sys.exit(f"원본이 없습니다: {src} (상대 경로는 spec 파일 위치 기준)")
    out.parent.mkdir(parents=True, exist_ok=True)
    zooms, marks = prepare(spec, base, src)
    boards = [e for e in marks if e["type"] == "board"]
    reframes = [e for e in marks if e["type"] == "reframe"]
    pips = [e for e in marks if e["type"] == "pip"]
    whips = [e for e in marks if e["type"] == "whip"]
    sfx_times = [w["t"] for w in whips if w.get("sfx", True)] + [e["t0"] + .15 for e in marks if e["type"] == "divider" and e.get("sfx", True)]
    blurs = [e for e in marks if e["type"] in BLUR]
    brolls = [Broll(e, base) for e in marks if e["type"] == "broll"]
    t_start, t_end = spec.get("t0", 0), spec.get("t1")
    alpha = spec.get("mode") == "alpha"
    if alpha and (boards or blurs or brolls):
        print("  [알파] board(화면 줄이기)·kinetic/recap(뒤 흐림)은 영상 자체를 바꾸므로 투명 레이어에 담기지 않는다 — 번인으로 렌더할 것")

    cin = av.open(str(src)); vs = cin.streams.video[0]
    if (vs.codec_context.width, vs.codec_context.height) != (W, H):
        sys.exit(f"원본이 {vs.codec_context.width}x{vs.codec_context.height} 입니다. fx.py 는 1920x1080 원본만 받습니다 — "
                 f"먼저 맞추세요: ffmpeg -i 원본.mp4 -vf scale=1920:1080 -c:a copy 원본_1080p.mp4")
    fps = float(vs.average_rate)
    ofps = min(fps, spec.get("overlay_fps", 30))
    if alpha:
        cmd = [ff.ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgra", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
               "-c:v", "prores_ks", "-profile:v", "4444", "-pix_fmt", "yuva444p10le", "-vendor", "apl0", str(out)]
    else:
        cmd = [ff.ffmpeg(), "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "bgr24", "-s", f"{W}x{H}", "-r", str(fps), "-i", "-",
               "-ss", str(t_start), *(["-t", str(t_end - t_start)] if t_end else []), "-i", str(src),
               "-map", "0:v", "-map", "1:a?", *ff.enc_args(), "-pix_fmt", "yuv420p",
               "-c:a", "aac", "-b:a", "192k", "-shortest", str(out)]
    enc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    blank = np.zeros((H, W, 4), np.uint8)

    t0c = time.time(); n = shots = 0; cache_key, cache, cache_roi, cache_dom = None, None, None, None
    with sync_playwright() as p:
        b, page = open_page(p, marks, spec.get("theme"))
        if t_start:
            cin.seek(int(t_start / vs.time_base), stream=vs)
        for fr in cin.decode(vs):
            t = float(fr.pts * vs.time_base)
            if t < t_start - 1e-6:
                continue
            if t_end and t >= t_end:
                break
            tt = t - t_start
            cam = camera(tt, zooms, boards=boards, reframes=reframes)
            rgba = rgn = None
            if any(e["t0"] <= tt <= e["t1"] for e in marks):
                # 같은 표시 프레임(overlay_fps 기준)·같은 카메라면 이전 촬영을 재사용
                key = (round(tt * ofps), round(cam[0], 4), round(cam[1], 1), round(cam[2], 1))
                if key != cache_key:
                    # 표시는 그려지는 0.5초 남짓만 움직이고 그 뒤로는 멈춰 있다 → 그린 결과(DOM)가 직전과
                    # 같으면 다시 찍지 않는다. (촬영 수가 크게 준다. 결과 프레임은 같다)
                    k, dom = page.evaluate(
                        "([t,c])=>{const n=render(t,c);return [n,document.getElementById('stage').innerHTML]}",
                        [key[0] / ofps, {"s": cam[0], "cx": cam[1], "cy": cam[2]}])
                    if dom != cache_dom:
                        cache = shot(page) if k else None
                        cache_roi = roi(cache) if cache is not None else None
                        cache_dom = dom; shots += 1 if k else 0
                    cache_key = key
                rgba, rgn = cache, cache_roi
            if alpha:
                enc.stdin.write((rgba if rgba is not None else blank).tobytes())
            else:
                raw = fr.to_ndarray(format="bgr24")
                pip_on = any(e["t0"] <= tt <= e["t1"] for e in pips)
                img = warp(raw.copy() if pip_on else raw, cam)
                k = blur_amount(tt, blurs) if blurs else 0
                if k > .02:
                    img = cv2.GaussianBlur(img, (0, 0), 10 * k)
                for br in brolls:                   # B-roll 은 원본 화면을 덮고, 표시(출처·패널)는 그 위에
                    if br.e["t0"] <= tt <= br.e["t1"]:
                        f = br.frame(tt - br.e["t0"]); a = br.alpha(tt)
                        if f is not None and a > 0:
                            img = f.copy() if a >= 1 else cv2.addWeighted(f, a, img, 1 - a, 0)
                if rgn is not None:
                    img = blend_roi(img, rgn)
                if pip_on:
                    img = apply_pips(img, raw, tt, pips)
                if whips:
                    img = apply_whips(img, tt, whips)
                enc.stdin.write(img.tobytes())
            n += 1
        b.close()
    enc.stdin.close(); enc.wait()
    if not alpha and spec.get("sfx", True):
        if spec.get("sfx_lib"):   # 효과음 사전: 효과 종류마다 맞는 소리 (_shared/sfx.py 의 EFFECT_SFX)
            mix_lib(out, lib_events(marks, spec), spec.get("sfx_vol", .22))
        else:
            mix_sfx(out, sorted(sfx_times), spec.get("sfx_vol", .3))
    print(f"{out.name}: {n} 프레임 · 표시 촬영 {shots} 장 · {time.time() - t0c:.0f}s")


if __name__ == "__main__":
    import argparse
    ap = argparse.ArgumentParser(description="화면 효과 렌더러(가로 1920x1080)")
    ap.add_argument("spec"); ap.add_argument("--out", help="결과 파일(없으면 spec 의 out)")
    ap.add_argument("--from", dest="t_from", type=float, help="이 초부터만(확인용)")
    ap.add_argument("--to", dest="t_to", type=float, help="이 초까지만(확인용)")
    a = ap.parse_args()
    main(a.spec, a.out, (a.t_from or 0, a.t_to) if (a.t_from is not None or a.t_to is not None) else None)
