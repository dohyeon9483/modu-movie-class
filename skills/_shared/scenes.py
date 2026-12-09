"""화면 전환·스크롤 시점과 특정 픽셀의 상태 변화를 찾는다.

    python scenes.py <video>                     # 화면이 크게 바뀌는 시점 목록
    python scenes.py <video> --pixel 1142,433    # 그 픽셀 색이 바뀌는 시점 (토글 켜짐/꺼짐 등)

이 파일은 공용 도구다 — screen-effects(fx.py 자동 가드) · stills-sheet(컷마다 한 장)가 같이 쓴다.

화면에 붙는 표시(box·underline·circle·check·spot)는 **화면이 바뀌는 순간 끝나야 한다.**
스크롤 중에 동그라미가 제자리에 남으면 엉뚱한 것을 가리킨다.
fx.py 가 같은 함수로 자동 가드를 건다. 여기서는 효과를 짤 때 시점을 눈으로 확인하는 데 쓴다.
"""
import sys
import argparse
import av
import numpy as np

# 윈도 콘솔(cp949)에서 -h · 한글 출력이 깨지지 않게
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass



def cuts(video, thresh=6.0, step=6, roi=None):
    """프레임 차이 평균이 thresh 를 넘는 시점(초). roi = (y0, y1, x0, x1) — 없으면 위아래 9% · 좌우 3% 를 뺀다
    (가로 화면 녹화의 탭 표시줄 · 작업 표시줄, 세로 영상의 앱 UI 자리)."""
    c = av.open(str(video)); s = c.streams.video[0]
    if roi is None:
        w, h = s.codec_context.width, s.codec_context.height
        roi = (int(h * .09), int(h * .91), int(w * .03), int(w * .97))
    y0, y1, x0, x1 = roi
    prev, out = None, []
    for i, fr in enumerate(c.decode(s)):
        if i % step:
            continue
        t = float(fr.pts * s.time_base)
        a = fr.to_ndarray(format="gray")[y0:y1:4, x0:x1:4].astype(np.int16)
        if prev is not None and np.abs(a - prev).mean() > thresh:
            out.append(round(t, 2))
        prev = a
    c.close()
    return out


def pixel_track(video, x, y):
    """(x, y) 픽셀이 '파란 계열(켜진 토글)'인지의 변화 시점."""
    c = av.open(str(video)); s = c.streams.video[0]
    prev, out = None, []
    for fr in c.decode(s):
        t = float(fr.pts * s.time_base)
        r, g, b = fr.to_ndarray(format="rgb24")[y, x].tolist()
        on = b > 180 and r < 120
        if on != prev:
            out.append((round(t, 2), "ON" if on else "off", (r, g, b)))
            prev = on
    c.close()
    return out


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("video")
    ap.add_argument("--pixel")
    ap.add_argument("--thresh", type=float, default=6.0)
    a = ap.parse_args()
    if a.pixel:
        x, y = map(int, a.pixel.split(","))
        for row in pixel_track(a.video, x, y):
            print(*row)
    else:
        print(cuts(a.video, a.thresh))
