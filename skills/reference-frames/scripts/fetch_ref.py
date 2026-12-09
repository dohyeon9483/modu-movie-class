"""레퍼런스 내려받기 — 분석할 쇼츠 · 릴스 한 편을 분석용 폴더(assets/ref-NN/)에 받는다.

    python fetch_ref.py <영상 주소>                          # 다음 빈 번호 폴더(assets/ref-01, ref-02 …)에 받기
    python fetch_ref.py <영상 주소> --ref ref-03             # 폴더 이름을 정해서
    python fetch_ref.py <영상 주소> --no-video               # 영상은 빼고 정보 · 자막만
    python fetch_ref.py <영상 주소> --root D:/shorts-studio  # 작업 폴더가 다른 곳일 때

만드는 것(assets/ref-NN/):
    video.mp4        영상(기본 720p 이하 — 세로 영상은 720×1280, H.264 우선). 분석용 — 내 영상 재료로 쓰지 않는다
    subs.<언어>.vtt  영상에 자막이 있으면(사람이 단 자막 우선, 없으면 자동 자막). 없으면 받아쓰기(talk-cut)로
    info.txt         viral-analysis 의 숫자 칸 틀. 페이지에서 읽히는 값(길이 · 조회 수 · 올린 날 · 본 날 · 좋아요)과
                     유튜브면 같은 채널 최근 쇼츠 10편 조회 수(쇼츠 탭 표시값, 반올림)를 채우고,
                     처음 10초 전환 · 댓글 3개는 ○○ 로 남긴다(직접 보거나 장면 시트로)
    README.txt       «분석할 영상 · 주소 / 분석용 — 재료로 쓰지 않음 · 재배포하지 않음 / 표절 금지(구조만)» + 받은 날

지킬 것:
    - 분석은 해도 되고, 표절은 안 된다. 받은 영상 · 자막은 이 폴더 안에서 분석에만 쓰고, 재배포하지 않는다.
    - 로그인 · 쿠키 · 유료 · 비공개 영상은 받지 않는다(이 스크립트는 쿠키를 쓰지 않는다). 재생목록은 첫 편만.
    - 길이가 3분을 넘으면 멈춘다(쇼츠 · 릴스 분석용). 꼭 필요하면 --long.
필요: yt-dlp(파이썬 모듈 · `python -m pip install yt-dlp`), ffmpeg(영상 · 소리 합치기).
이 스크립트는 아무것도 설치하지 않는다. 없으면 무엇을 설치해야 하는지만 알려 준다.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass

LONG_LIMIT = 180  # 초


def need_ytdlp():
    try:
        import yt_dlp  # noqa: F401
        return yt_dlp
    except ImportError:
        sys.exit("yt-dlp 가 없습니다. Claude 에게 «yt-dlp 를 설치해 줘. 무엇을 설치하는지 먼저 보여 주고 "
                 "내가 허락하면 설치해 줘.»라고 하세요. (설치 명령: python -m pip install yt-dlp)")


class Quiet:
    """yt-dlp 가 스스로 찍는 영어 오류 줄을 숨긴다(오류는 아래에서 한국어로 알린다)."""
    def debug(self, msg): pass
    def info(self, msg): pass
    def warning(self, msg): pass
    def error(self, msg): pass


def probe_duration(path: Path):
    """페이지에 길이가 없을 때(인스타 등) 받은 영상에서 잰다."""
    if not path.exists() or not shutil.which("ffprobe"):
        return None
    try:
        r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                           capture_output=True, text=True, timeout=30)
        return float(r.stdout.strip())
    except Exception:
        return None


def short(e) -> str:
    t = str(e).replace("ERROR: ", "").strip()
    return t[:160] + ("…" if len(t) > 160 else "")


def cannot_get(what: str, e, url: str) -> str:
    t = str(e).lower()
    if "instagram" in url or "instagram" in t:
        why = "인스타그램은 로그인 없이 받을 수 없는 게시물이 많습니다"
    elif "tiktok" in url:
        why = "틱톡이 로그인 · 지역 제한으로 막았을 수 있습니다"
    elif "429" in t or "too many" in t:
        why = "요청이 너무 많다고 막혔습니다(잠시 뒤 다시)"
    elif any(w in t for w in ("unavailable", "private", "sign in", "login")):
        why = "없는 영상이거나 비공개 · 로그인 필요 · 지역 제한 영상입니다"
    else:
        why = "플랫폼이 바뀌었을 수 있습니다(먼저 python -m pip install -U yt-dlp 로 새 판을 받아 다시)"
    return (f"{what}: {why}.\n  자세히: {short(e)}\n"
            "이 스크립트는 로그인 · 쿠키를 쓰지 않습니다. 대신 자막을 붙여 넣고 화면을 직접 캡처(또는 화면 녹화)해서 "
            "분석하세요(viral-analysis).")


def next_ref(assets: Path) -> str:
    used = {int(m.group(1)) for p in assets.glob("ref-*") if (m := re.fullmatch(r"ref-(\d+)", p.name))}
    n = 1
    while n in used:
        n += 1
    return f"ref-{n:02d}"


def num(v) -> str:
    return f"{v:,}" if isinstance(v, int) else "○○"


def ymd(s) -> str:
    return f"{s[:4]}-{s[4:6]}-{s[6:]}" if isinstance(s, str) and len(s) == 8 else "○○"


def main():
    ap = argparse.ArgumentParser(description="레퍼런스 한 편을 assets/ref-NN/ 에 받는다(분석용).")
    ap.add_argument("url", help="영상 주소(유튜브 쇼츠 · 인스타 릴스 · 틱톡 등 공개 영상)")
    ap.add_argument("--root", default=".", help="작업 폴더(기본: 지금 폴더)")
    ap.add_argument("--ref", help="폴더 이름(기본: 다음 빈 번호 ref-NN)")
    ap.add_argument("--max-res", "--max-height", dest="max_res", type=int, default=720,
                    help="화질 상한 — 짧은 변 기준(기본 720: 세로 영상이면 720×1280)")
    ap.add_argument("--subs", default="ko,en", help="받을 자막 언어(기본 ko,en)")
    ap.add_argument("--no-video", action="store_true", help="영상은 받지 않고 정보 · 자막만")
    ap.add_argument("--long", action="store_true", help=f"{LONG_LIMIT}초를 넘는 영상도 받기")
    ap.add_argument("--no-channel", action="store_true", help="같은 채널 최근 쇼츠 조회 수를 읽지 않기")
    a = ap.parse_args()

    yt_dlp = need_ytdlp()
    if not a.no_video and not shutil.which("ffmpeg"):
        sys.exit("ffmpeg 가 없습니다. 영상과 소리를 합치려면 필요합니다. --no-video 로 정보 · 자막만 받을 수는 있습니다.")

    assets = Path(a.root) / "assets"
    assets.mkdir(parents=True, exist_ok=True)
    ref = a.ref or next_ref(assets)
    out = assets / ref
    if (out / "video.mp4").exists():
        sys.exit(f"{out} 에 이미 video.mp4 가 있습니다. 다른 --ref 를 주거나 폴더를 비우세요(덮어쓰지 않습니다).")

    base = {"quiet": True, "no_warnings": True, "noprogress": True, "noplaylist": True, "playlist_items": "1",
            "logger": Quiet()}
    # 1) 먼저 정보만 읽기 — 길이 확인(실패하면 폴더를 만들지 않는다)
    try:
        with yt_dlp.YoutubeDL(base) as y:
            info = y.extract_info(a.url, download=False)
    except Exception as e:
        sys.exit(cannot_get("영상 정보를 읽지 못했습니다", e, a.url))
    if info.get("_type") == "playlist" and info.get("entries"):
        info = next(iter(info["entries"]))
    dur = info.get("duration") or 0
    if dur > LONG_LIMIT and not a.long:
        sys.exit(f"길이가 {int(dur)}초입니다({LONG_LIMIT}초 초과). 쇼츠 · 릴스 분석용 도구라 멈췄습니다. 꼭 받으려면 --long.")

    # 2) 영상 받기
    page = info.get("webpage_url") or a.url
    made_dir = not out.exists()
    out.mkdir(parents=True, exist_ok=True)
    if not a.no_video:
        # res = 짧은 변. 세로 쇼츠도 720 이면 720×1280 을 고른다. 브라우저 · ffmpeg 에서 잘 열리게 H.264 · AAC 우선
        opts = dict(base, outtmpl=str(out / "video.%(ext)s"), format="bv*+ba/b",
                    format_sort=[f"res:{a.max_res}", "vcodec:h264", "acodec:aac", "ext:mp4"],
                    merge_output_format="mp4")
        try:
            with yt_dlp.YoutubeDL(opts) as y:
                y.download([page])
        except Exception as e:
            if made_dir and not any(out.iterdir()):
                out.rmdir()
            sys.exit(cannot_get("영상을 받지 못했습니다", e, a.url))

    # 3) 자막 — 사람이 단 자막(요청 언어) 우선, 없으면 원래 언어 자동 자막 하나만. 막혀도 영상은 남긴다
    langs = [s.strip() for s in a.subs.split(",") if s.strip()]
    manual = [l for l in langs if l in (info.get("subtitles") or {})]
    orig = [k for k in (info.get("automatic_captions") or {}) if k.endswith("-orig")][:1]
    pick, use_auto = (manual, False) if manual else (orig, True)
    sub_note = ""
    if pick:
        sopts = dict(base, skip_download=True, outtmpl=str(out / "subs.%(ext)s"), subtitlesformat="vtt",
                     writesubtitles=not use_auto, writeautomaticsub=use_auto, subtitleslangs=pick)
        try:
            with yt_dlp.YoutubeDL(sopts) as y:
                y.download([page])
            sub_note = "자동 자막(원래 언어)" if use_auto else "사람이 단 자막"
        except Exception as e:
            sub_note = f"받기 실패({short(e)}) — 잠시 뒤 --no-video 로 다시 하거나 받아쓰기로"

    # 4) 같은 채널 최근 쇼츠 10편 조회 수(유튜브만, 쇼츠 탭 표시값)
    recent = []
    ch = info.get("channel_url") or info.get("uploader_url")
    if not a.no_channel and ch and "youtube.com" in ch:
        try:
            with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "extract_flat": True, "playlistend": 10}) as y:
                tab = y.extract_info(ch.rstrip("/") + "/shorts", download=False)
            recent = [e.get("view_count") for e in (tab.get("entries") or []) if e][:10]
        except Exception:
            recent = []
    if recent and all(isinstance(v, int) for v in recent):
        srt = sorted(recent)
        mid = (srt[len(srt) // 2] + srt[(len(srt) - 1) // 2]) / 2
        vc = info.get("view_count")
        ratio = f" → 이 편 ÷ 가운데 값 = {vc / mid:.1f}배" if isinstance(vc, int) and mid else ""
        recent_line = (", ".join(num(v) for v in recent)
                       + f" (쇼츠 탭 표시값 · 반올림 · 가운데 값 {int(mid):,}{ratio})")
    else:
        recent_line = "○○, ○○, ○○, ○○, ○○, ○○, ○○, ○○, ○○, ○○"

    # 5) info.txt · README.txt
    if not dur:
        dur = probe_duration(out / "video.mp4") or 0
    today = date.today().isoformat()
    url = a.url
    info_txt = out / "info.txt"
    if not info_txt.exists():
        info_txt.write_text(
            "(fetch_ref.py 가 영상 페이지 정보로 채운 칸 + ○○ 는 직접 보고 적는 칸)\n\n"
            f"- 영상: {info.get('title') or '○○'} / 채널: {info.get('channel') or info.get('uploader') or '○○'}\n"
            f"- 주소: {url}\n"
            f"- 영상 길이: {round(dur, 1) if dur else '○○'}초\n"
            f"- 조회 수: {num(info.get('view_count'))} / 올린 날: {ymd(info.get('upload_date'))} / 본 날: {today}\n"
            f"- 좋아요: {num(info.get('like_count'))} / 댓글 수: {num(info.get('comment_count'))}\n"
            f"- 같은 채널 최근 쇼츠 10편의 조회 수: {recent_line}\n"
            "- 처음 10초 동안 장면이 바뀐 횟수: ○번 (장면 시트: frames.py video.mp4 --every 0.5 --end 10)\n"
            "- 좋아요가 많은 댓글 3개(내용 요약, 작성자 이름은 적지 않음): ① ○○ ② ○○ ③ ○○\n",
            encoding="utf-8")
    readme = out / "README.txt"
    if not readme.exists():
        readme.write_text(
            f"분석할 영상: {info.get('title') or '○○'} — {url}\n"
            "분석용 — 영상 · 자막 · 캡처는 내 영상의 재료로 쓰지 않고, 재배포하지 않는다.\n"
            f"표절 금지 — 구조 · 장치 · 속도만 가져온다. 받은 날: {today}\n",
            encoding="utf-8")

    files = sorted(p.name for p in out.iterdir() if p.is_file())
    subs = [f for f in files if f.startswith("subs.")]
    print(f"받은 곳: {out}")
    print("파일: " + ", ".join(files))
    if not a.no_video and "video.mp4" not in files:
        print("주의: video.mp4 가 만들어지지 않았습니다. 위 파일 목록을 확인하세요.")
    if subs:
        print(f"자막: {', '.join(subs)} ({sub_note})")
    else:
        print(f"자막: 없음 — {sub_note or '영상에 자막이 없음'}. "
              "받아쓰기가 필요하면 talk-cut 의 transcribe.py 로 video.mp4 를 받아쓰세요.")
    print("다음: 장면 시트 → python <reference-frames>/scripts/frames.py "
          f"\"{out / 'video.mp4'}\" --every 1 --out \"{out}\"")


if __name__ == "__main__":
    main()
