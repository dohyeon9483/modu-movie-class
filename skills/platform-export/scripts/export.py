"""플랫폼별 규격 확인 · 내보내기 · 설명 초안 요청문.

    python export.py specs                                     # 규격 표(어느 값이 공식 확인 · 어느 값이 [확인 필요]인지)
    python export.py check  exports/영상.mp4 --platform all     # 지금 파일이 규격에 맞는지
    python export.py export exports/영상.mp4 --platform youtube_shorts --out exports/영상_shorts.mp4
    python export.py export exports/영상.mp4 --platform all --out-dir exports/올릴파일   # 세 플랫폼 한 번에
    python export.py caption exports/영상.mp4 --platform all --out projects/p/caption_request.md   # 설명 · 해시태그 초안 요청문

규격 값은 같은 폴더 위의 platforms.json 에 있다. 규격은 자주 바뀐다 — 쓰기 전에 platforms.json 의 source 를 열어
지금 값과 같은지 확인하고, 다르면 platforms.json 을 고친다(이 스크립트는 그 파일만 읽는다).
"""
import argparse
import json
import re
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


try:
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")
except Exception:
    pass

HERE = Path(__file__).resolve().parent
SPEC = json.loads((HERE.parent / "platforms.json").read_text(encoding="utf-8"))
PLATFORMS = SPEC["platforms"]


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
    """ffprobe 없이 ffmpeg 출력에서 읽는다."""
    src = Path(src)
    if not src.exists():
        sys.exit(f"파일이 없습니다: {src}")
    err = subprocess.run([ffmpeg(), "-hide_banner", "-i", str(src)], capture_output=True, text=True,
                         encoding="utf-8", errors="replace").stderr
    info = {"file": src.name, "size_mb": round(src.stat().st_size / 1e6, 2)}
    m = re.search(r"Duration: (\d+):(\d+):([\d.]+)", err)
    info["dur"] = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3)) if m else 0.0
    v = re.search(r"Stream #.*?Video: (\w+)(?: \(([^)]*)\))?.*?, (\w+)(?:\(([^)]*)\))?.*?, (\d{2,5})x(\d{2,5})", err)
    if v:
        info.update(vcodec=v.group(1), profile=v.group(2) or "", pix_fmt=v.group(3), color=v.group(4) or "",
                    w=int(v.group(5)), h=int(v.group(6)))
    f = re.search(r"([\d.]+) fps", err)
    info["fps"] = float(f.group(1)) if f else None
    a = re.search(r"Stream #.*?Audio: (\w+).*?, (\d+) Hz, ([\w.]+)", err)
    info["audio"] = {"codec": a.group(1), "rate": int(a.group(2)), "layout": a.group(3)} if a else None
    info["faststart"] = moov_first(src)
    return info


def moov_first(path):
    """mp4 의 moov 상자가 mdat 보다 앞에 있나(Fast Start). 맨 앞 상자들만 훑는다."""
    try:
        with open(path, "rb") as fh:
            pos = 0
            for _ in range(64):
                fh.seek(pos)
                hdr = fh.read(16)
                if len(hdr) < 8:
                    return None
                size = int.from_bytes(hdr[:4], "big")
                kind = hdr[4:8].decode("latin-1")
                if size == 1:
                    size = int.from_bytes(hdr[8:16], "big")
                if kind == "moov":
                    return True
                if kind == "mdat":
                    return False
                if size < 8:
                    return None
                pos += size
    except Exception:
        return None
    return None


def pick(names):
    if names in (None, "all"):
        return list(PLATFORMS)
    out = [n.strip() for n in names.split(",")]
    for n in out:
        if n not in PLATFORMS:
            sys.exit(f"모르는 플랫폼: {n} (있는 것: {', '.join(PLATFORMS)})")
    return out


# ------------------------------------------------------------------ specs
def cmd_specs(a):
    for key in pick(a.platform):
        p = PLATFORMS[key]
        print(f"\n## {p['name']} ({key})\n")
        print("| 항목 | 값 | 상태 | 확인한 달 | 근거 |")
        print("|---|---|---|---|---|")
        for s in p["specs"]:
            note = f" ({s['note']})" if s.get("note") else ""
            print(f"| {s['item']} | {s['value']}{note} | {s['status']} | {s.get('checked') or '-'} | {s.get('source') or '-'} |")
    print("\n규격은 자주 바뀐다. 올리기 전에 «근거» 주소를 열어 값이 같은지 확인하고, 다르면 platforms.json 을 고친다.")


# ------------------------------------------------------------------ check
def check_one(info, key):
    p = PLATFORMS[key]
    d = SPEC["export_defaults"]
    rows = []

    def row(item, ok, now, want):
        rows.append((item, "맞음" if ok else ("확인 필요" if ok is None else "다름"), now, want))

    w, h = info.get("w"), info.get("h")
    tw, th = (int(x) for x in d["size"].split("x"))
    row("크기", (w, h) == (tw, th), f"{w}x{h}", f"{tw}x{th}(9:16)")
    if w and h:
        row("비율", abs(w / h - 9 / 16) < 0.01, f"{w / h:.3f}", "0.5625(9:16)")
    mx = p.get("max_sec")
    row("길이", (info["dur"] <= mx) if mx else None, f"{info['dur']:.1f}초", f"{mx}초 이하" if mx else "[확인 필요]")
    fps = info.get("fps")
    mn = p.get("min_fps")
    row("프레임", (fps is not None and fps <= d["max_fps"] and (fps >= mn if mn else True)), f"{fps}",
        f"{mn}~{d['max_fps']}" + (" (하한은 [확인 필요])" if mn else "") if mn else f"{d['max_fps']} 이하(찍은 그대로)")
    row("영상 코덱", info.get("vcodec") == "h264", f"{info.get('vcodec')} {info.get('profile', '')}".strip(), "h264 (High)")
    row("화소 형식", info.get("pix_fmt") == "yuv420p", info.get("pix_fmt"), "yuv420p(4:2:0)")
    au = info.get("audio")
    row("소리", bool(au) and au["codec"] == "aac" and au["rate"] == 48000,
        f"{au['codec']} {au['rate']}Hz {au['layout']}" if au else "없음", "aac 48000Hz 스테레오")
    row("Fast Start", info.get("faststart"), {True: "앞", False: "뒤", None: "모름"}[info.get("faststart")], "moov 가 앞")
    return rows


def cmd_check(a):
    info = probe(a.src)
    bad_total = 0
    for key in pick(a.platform):
        rows = check_one(info, key)
        print(f"\n## {PLATFORMS[key]['name']} — {info['file']} ({info['size_mb']}MB)\n")
        print("| 항목 | 판정 | 지금 | 맞출 값 |")
        print("|---|---|---|---|")
        for r in rows:
            print(f"| {r[0]} | {r[1]} | {r[2]} | {r[3]} |")
        bad_total += sum(1 for r in rows if r[1] == "다름")
    print("\n«다름»은 export 로 맞출 수 있다(길이는 자르지 않는다 — 어디를 줄일지는 사람이 정한다). «확인 필요»는 공식 값을 못 찾은 항목.")
    print("가림 영역은 이 명령이 보지 않는다 — stills-sheet 의 --guide 나 qa-gate 로 정지컷에 겹쳐 본다.")
    return bad_total


# ------------------------------------------------------------------ export
def build_cmd(src, out, info, key, a):
    d = dict(SPEC["export_defaults"])
    d.update(PLATFORMS[key].get("export", {}))
    tw, th = (int(x) for x in d["size"].split("x"))
    fps = info.get("fps") or 30
    vf = [f"scale={tw}:{th}:force_original_aspect_ratio=decrease:flags=lanczos",
          f"pad={tw}:{th}:(ow-iw)/2:(oh-ih)/2:color=black", "setsar=1"]
    if fps > d["max_fps"]:
        vf.append(f"fps={d['max_fps']}")
    if a.fps:                                   # 프레임 수는 찍은 그대로가 기본(유튜브 권장). 꼭 바꿔야 할 때만 --fps
        vf.append(f"fps={a.fps}")
    cmd = [ffmpeg(), "-v", "error", "-y", "-i", str(src)]
    if not info.get("audio"):   # 소리가 없으면 무음을 붙인다(소리 없는 파일을 거부하는 곳이 있어서)
        cmd += ["-f", "lavfi", "-i", f"anullsrc=channel_layout=stereo:sample_rate={d['sample_rate']}", "-shortest"]
    cmd += ["-map", "0:v:0", "-map", "0:a:0" if info.get("audio") else "1:a:0",
            "-vf", ",".join(vf), "-c:v", d["vcodec"], "-profile:v", d["profile"], "-pix_fmt", d["pix_fmt"],
            "-crf", str(d["crf"]), "-maxrate", d["maxrate"], "-bufsize", d["bufsize"], "-preset", a.preset,
            "-bf", "2", "-g", str(int(round(min(a.fps or fps, d['max_fps']) / 2))),       # 유튜브 권장: B프레임 2 · GOP 프레임 수의 절반
            "-color_primaries", d["color"], "-color_trc", d["color"], "-colorspace", d["color"],
            "-c:a", d["acodec"], "-ar", str(d["sample_rate"]), "-ac", str(d["channels"]), "-b:a", d["abitrate"]]
    if d.get("faststart"):
        cmd += ["-movflags", "+faststart"]
    cmd += [str(out)]
    return cmd


def cmd_export(a):
    info = probe(a.src)
    keys = pick(a.platform)
    out_dir = Path(a.out_dir) if a.out_dir else Path(a.src).parent
    if info.get("w") and info.get("h") and abs(info["w"] / info["h"] - 9 / 16) > 0.02 and not a.pad:
        sys.exit(f"원본이 {info['w']}x{info['h']}(9:16 아님)라 세로 틀에 넣으면 검은 띠가 생깁니다. 세로로 자르려면 reframe-vertical 을 먼저, "
                 "띠를 두고 그대로 넣으려면 --pad 를 붙이세요.")
    for key in keys:
        mn = PLATFORMS[key].get("min_fps")
        if mn and (info.get("fps") or 0) < mn and not a.fps:
            print(f"⚠ {PLATFORMS[key]['name']}: 프레임 {info.get('fps')} 가 안내된 하한 {mn}([확인 필요]) 아래. 바꾸려면 --fps {mn}.")
        mx = PLATFORMS[key].get("max_sec")
        if mx and info["dur"] > mx:
            print(f"⚠ {PLATFORMS[key]['name']}: 길이 {info['dur']:.1f}초가 {mx}초를 넘는다. 자르지 않고 건너뛴다 — 어디를 줄일지 정해서 다시.")
            continue
        out = Path(a.out) if (a.out and len(keys) == 1) else out_dir / f"{Path(a.src).stem}_{key}.mp4"
        out.parent.mkdir(parents=True, exist_ok=True)
        if out.resolve() == Path(a.src).resolve():
            sys.exit("원본과 같은 파일에 덮어쓸 수 없습니다. --out 을 다르게 주세요.")
        print(f"\n{PLATFORMS[key]['name']} → {out}")
        r = subprocess.run(build_cmd(a.src, out, info, key, a))
        if r.returncode:
            print("⚠ 내보내기 실패")
            continue
        rows = check_one(probe(out), key)
        bad = [r for r in rows if r[1] == "다름"]
        print("점검:", "모두 맞음" if not bad else "다름 — " + ", ".join(f"{r[0]}({r[2]})" for r in bad),
              "· 확인 필요: " + ", ".join(r[0] for r in rows if r[1] == "확인 필요") if any(r[1] == "확인 필요" for r in rows) else "")
    print("\n올리기 전에: 규격 근거 주소 다시 열어 보기 · 앱 미리보기에서 가림 영역 · 표지 확인 · 설명 · 해시태그는 caption 요청문으로.")


# ------------------------------------------------------------------ caption
CAPTION_TMPL = """# 설명 · 해시태그 초안 요청문 — {file}

아래를 채워 Claude 에게 보낸다. ○○ 칸은 사람이 채운다. 초안은 사람이 고쳐서 올린다.

> 이 영상의 {names}용 설명 · 해시태그 초안을 플랫폼별로 써 줘.
> - 영상 내용(대본 · 자막 파일): ○○(예: projects/○○/captions.json)
> - 보는 사람: ○○ / 영상에서 말하는 것 한 줄: ○○
> - 첫 줄(더보기 전에 보이는 곳)에는 영상의 질문 · 결론 중 하나를 그대로. 영상에 없는 말 · 숫자는 넣지 마.
> - 출처 표기: ○○(사실 확인표 facts.md 의 «화면 · 설명란에 넣을 출처 표기»를 그대로)
> - 광고 · 협찬이면: «광고» 표시와 가상 고지 문구 ○○ — 설명 첫 줄 근처에.
> - 해시태그: 내용과 직접 관련 있는 것만 ○개 안팎. 관련 없는 인기 해시태그는 넣지 마.
> - 글자 수 · 해시태그 수 제한은 각 플랫폼 공식 도움말에서 지금 값을 확인하고, 확인 못 한 것은 [확인 필요]로 표시해.
> - 결과는 플랫폼별 표(제목 · 설명 · 해시태그 · 글자 수)로.

## 플랫폼별 메모
{memo}
## 올리기 전 확인

- [ ] 설명의 숫자 · 인용이 사실 확인표에 있는가
- [ ] 음악 · 사진 · 영상 출처 표기를 넣었는가(이용 조건이 요구하면)
- [ ] 광고 · 협찬 표시(해당할 때)
- [ ] 해시태그가 내용과 관련 있는가
"""


def cmd_caption(a):
    keys = pick(a.platform)
    memo = ""
    for k in keys:
        p = PLATFORMS[k]
        lim = [s for s in p["specs"] if "해시태그" in s["item"] or "글자" in s["item"] or "캡션" in s["item"]]
        memo += f"\n- **{p['name']}**: " + ("; ".join(f"{s['item']} {s['value']} {s['status']}" for s in lim) or "-") + "\n"
    text = CAPTION_TMPL.format(file=Path(a.src).name, names=" · ".join(PLATFORMS[k]["name"] for k in keys), memo=memo)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(f"요청문 → {out}")


def main():
    ap = argparse.ArgumentParser(description="플랫폼별 내보내기")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("specs"); p.add_argument("--platform", default="all")
    p = sub.add_parser("check"); p.add_argument("src"); p.add_argument("--platform", default="all")
    p = sub.add_parser("export"); p.add_argument("src"); p.add_argument("--platform", default="all")
    p.add_argument("--out"); p.add_argument("--out-dir"); p.add_argument("--preset", default="medium")
    p.add_argument("--pad", action="store_true", help="9:16 이 아닌 원본을 검은 띠를 두고 넣기")
    p.add_argument("--fps", type=float, help="프레임 수를 바꿀 때만(기본: 찍은 그대로)")
    p = sub.add_parser("caption"); p.add_argument("src"); p.add_argument("--platform", default="all")
    p.add_argument("--out", default="caption_request.md")
    a = ap.parse_args()
    {"specs": cmd_specs, "check": cmd_check, "export": cmd_export, "caption": cmd_caption}[a.cmd](a)


if __name__ == "__main__":
    main()
