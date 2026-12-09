"""Gemini API 로 이미지 · 음성(TTS) · 영상을 만든다. 기본은 «견적만» — 돈이 드는 호출은 --yes 를 줄 때만 한다.

    python gemini_media.py models                                   # models.json 의 모델 · 가격 · 확인 날짜
    python gemini_media.py image --project first-gen --prompt "…" --name scene1
    python gemini_media.py tts   --project first-gen --text "…" --voice Kore --style "차분하게"
    python gemini_media.py video --project first-gen --image projects/first-gen/images/scene1.png --prompt "…" --seconds 4

    위 명령은 견적(모델 · 건수 · 예상 비용 · 가격 확인 날짜)만 보여 주고 끝난다.
    사용자가 승인하면 같은 명령 끝에 --yes 를 붙여 다시 실행한다.

- 모델 이름 · 가격은 코드에 없다. 이 스킬 폴더의 models.json 에서 읽는다(--models 로 다른 파일).
- 키는 환경 변수 GEMINI_API_KEY 에서 읽고, 없으면 작업 폴더의 .env 에서 찾는다. 키 값은 절대 출력하지 않는다.
- 결과는 <작업 폴더>/projects/<프로젝트>/images · voice · clips 에 저장한다(--out 으로 파일 하나를 직접 정할 수 있음).
- 호출할 때마다 <작업 폴더>/cost-log.md 에 한 줄을 더한다(실제 비용 칸은 비워 둠 — AI Studio 사용량 화면에서 직접 적는다).

공식 Python SDK(google-genai)의 Interactions 형식을 쓴다(aistudio.google.com/docs 의 예제, 2026-11 확인).
문서에서 직접 확인하지 못한 부분은 «[확인 필요]» 로 표시했다.
"""
from __future__ import annotations

import argparse
import base64
import datetime as dt
import json
import mimetypes
import os
import sys
from pathlib import Path

# 윈도 콘솔(cp949)에서 -h · 한글 출력이 깨지지 않게
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


HERE = Path(__file__).resolve().parent
DEFAULT_MODELS = HERE.parent / "models.json"
STALE_DAYS = 30          # 가격 확인 날짜가 이보다 오래되면 경고
KO_SYLLABLES_PER_SEC = 7.0   # 낭독 길이 어림(한국어, 보통 속도). --rate 로 바꾼다

_KEY = [""]   # 오류 문구에서 가리기 위해서만 기억한다

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stderr.reconfigure(encoding="utf-8")


# ───────────────────────── 설정 · 공통 ─────────────────────────

def load_models(path: Path) -> dict:
    if not path.exists():
        sys.exit(f"모델 표가 없습니다: {path}\n공식 문서(https://aistudio.google.com/docs/pricing)를 확인해 models.json 을 먼저 만드세요.")
    return json.loads(path.read_text(encoding="utf-8"))


def pick_model(cfg: dict, kind: str, name: str | None) -> tuple[str, dict]:
    sec = cfg.get(kind) or {}
    models = sec.get("models") or {}
    mid = name or sec.get("default")
    if mid not in models:
        known = ", ".join(models) or "(없음)"
        sys.exit(f"models.json 의 {kind} 에 «{mid}» 가 없습니다. 있는 것: {known}\n"
                 "새 모델이면 공식 문서에서 가격을 확인해 models.json 에 먼저 넣으세요.")
    return mid, models[mid]


def stale_warning(cfg: dict) -> str | None:
    try:
        d = dt.date.fromisoformat(cfg.get("checked", ""))
    except ValueError:
        return "models.json 에 확인 날짜(checked)가 없습니다. 공식 문서에서 다시 확인하세요."
    age = (dt.date.today() - d).days
    if age > STALE_DAYS:
        return f"가격을 확인한 지 {age}일 지났습니다. 공식 문서에서 모델 · 가격을 다시 확인하고 models.json 을 고치세요."
    return None


def price_for_today(prices: list[dict], today: dt.date) -> tuple[dict, dict | None]:
    """기간별 가격 목록에서 오늘 값과 (있으면) 다음에 바뀔 값을 고른다."""
    now, nxt = None, None
    for p in prices:
        lo = dt.date.fromisoformat(p["from"]) if "from" in p else dt.date.min
        hi = dt.date.fromisoformat(p["until"]) if "until" in p else dt.date.max
        if lo <= today <= hi:
            now = p
        elif lo > today and (nxt is None or lo < dt.date.fromisoformat(nxt["from"])):
            nxt = p
    if now is None:
        sys.exit("models.json 에 오늘 날짜에 맞는 가격이 없습니다. 공식 문서에서 확인해 고치세요.")
    return now, nxt


def find_root(arg: str | None) -> Path:
    """작업 폴더: --root, 아니면 지금 폴더. projects 폴더가 없으면 만들지 묻지 않고 안내만 한다."""
    root = Path(arg).expanduser().resolve() if arg else Path.cwd()
    return root


def has_key(root: Path) -> bool:
    return bool(read_key(root))


def read_key(root: Path) -> str | None:
    k = os.environ.get("GEMINI_API_KEY", "").strip()
    if k:
        return k
    env = root / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8", errors="replace").splitlines():
            line = line.strip()
            if line.startswith("GEMINI_API_KEY") and "=" in line:
                v = line.split("=", 1)[1].strip().strip('"').strip("'")
                if v:
                    return v
    return None


def usd(x: float) -> str:
    return f"${x:,.4f}" if x < 1 else f"${x:,.2f}"


def out_paths(root: Path, project: str, sub: str, name: str, ext: str, n: int, out: str | None) -> list[Path]:
    if out:
        if n != 1:
            sys.exit("--out 은 한 건을 만들 때만 씁니다. 여러 건이면 --name 으로 이름 앞부분을 정하세요.")
        return [Path(out).expanduser().resolve() if Path(out).is_absolute() else (root / out).resolve()]
    folder = root / "projects" / project / sub
    if n == 1:
        cands = [folder / f"{name}.{ext}"]
    else:
        cands = [folder / f"{name}_{i:02d}.{ext}" for i in range(1, n + 1)]
    return [unique(p) for p in cands]


def unique(p: Path) -> Path:
    """이미 있는 파일은 덮어쓰지 않는다 — 이름 끝에 _v2, _v3 … 를 붙인다."""
    if not p.exists():
        return p
    k = 2
    while True:
        q = p.with_name(f"{p.stem}_v{k}{p.suffix}")
        if not q.exists():
            return q
        k += 1


def print_estimate(title: str, rows: list[tuple[str, str]], cfg: dict, root: Path, files: list[Path], extra: list[str], yes: bool = False):
    print(f"\n[견적] {title}")
    for k, v in rows:
        print(f"  {k:<10} {v}")
    print(f"  {'저장할 곳':<10} " + (str(files[0]) if len(files) == 1 else f"{files[0]} 외 {len(files) - 1}개"))
    print(f"  {'키':<10} {'있음' if has_key(root) else '없음 — 환경 변수 GEMINI_API_KEY 또는 작업 폴더 .env'}")
    print(f"  {'가격 출처':<10} {cfg.get('sources', {}).get('pricing', '(없음)')} (확인 {cfg.get('checked', '?')})")
    for e in extra:
        print(f"  * {e}")
    w = stale_warning(cfg)
    if w:
        print(f"  ! {w}")
    if yes:
        print("  → --yes: 위 견적대로 호출합니다.\n")
    else:
        print("  → 아직 호출하지 않았습니다. 승인하면 같은 명령 끝에 --yes 를 붙여 다시 실행하세요.\n")


def log_cost(root: Path, project: str, what: str, model: str, count: int, seconds: float | None, est: float, files: list[str]):
    log = root / "cost-log.md"
    if not log.exists():
        log.write_text(
            "# 비용 기록\n\n"
            "실제 비용은 AI Studio 의 Dashboard > Usage(사용량) · Billing(잔액)에서 보고 직접 적는다.\n\n"
            "| 날짜 | 프로젝트 | 무엇 | 모델 | 건수 | 초 | 예상 비용 | 실제 비용 | 파일 |\n"
            "|---|---|---|---|---|---|---|---|---|\n", encoding="utf-8")
    sec = f"{seconds:g}" if seconds else ""
    row = f"| {dt.datetime.now():%Y-%m-%d %H:%M} | {project} | {what} | {model} | {count} | {sec} | {usd(est)} |  | {'<br>'.join(files)} |\n"
    with log.open("a", encoding="utf-8") as f:
        f.write(row)
    print(f"[기록] {log} 에 한 줄을 더했습니다.")


def client_or_exit(root: Path):
    key = read_key(root)
    if not key:
        sys.exit("키가 없습니다. 환경 변수 GEMINI_API_KEY 에 넣거나 작업 폴더의 .env 에 GEMINI_API_KEY=… 로 넣으세요.\n"
                 "(키 값을 대화창에 붙여 넣지 마세요.) 발급: https://aistudio.google.com/apikey")
    try:
        from google import genai
    except ImportError:
        sys.exit("공식 Python SDK 가 없습니다. 설치: python -m pip install -U google-genai")
    _KEY[0] = key
    # 키는 인자로만 넘기고 어디에도 출력하지 않는다.
    # [확인 필요] 음성 예제는 http_options={"api_version": "v1beta"} 를 넘긴다. 이미지 · 영상 예제는 기본값.
    return genai.Client(api_key=key, http_options={"api_version": "v1beta"})


def image_item(path: Path) -> dict:
    if not path.exists():
        sys.exit(f"이미지 파일이 없습니다: {path}")
    mime = mimetypes.guess_type(path.name)[0] or "image/png"
    return {"type": "image", "data": base64.b64encode(path.read_bytes()).decode("ascii"), "mime_type": mime}


def b64_of(obj, attr: str) -> bytes:
    """응답에서 output_image / output_audio / output_video 의 base64 를 꺼낸다."""
    part = getattr(obj, attr, None)
    data = getattr(part, "data", None) if part is not None else None
    if not data:
        uri = getattr(part, "uri", None) if part is not None else None
        hint = f" 파일 주소(uri)로 왔습니다: 공식 문서의 «delivery: uri» 받는 법을 확인하세요. [확인 필요]" if uri else ""
        sys.exit(f"응답에서 {attr} 를 찾지 못했습니다.{hint}")
    return base64.b64decode(data)


def fail(e: Exception) -> None:
    msg = str(e)
    for key in {os.environ.get("GEMINI_API_KEY", ""), _KEY[0]}:
        if key:
            msg = msg.replace(key, "***")   # 오류 문구에 키가 섞여 나와도 가린다
    print(f"[실패] {type(e).__name__}: {msg[:500]}", file=sys.stderr)
    print("  키 · 결제 연결 · 선불 잔액 · 모델 이름 중 무엇이 문제인지 확인한 뒤, 다시 호출하기 전에 사용자에게 물어보세요.", file=sys.stderr)


# ───────────────────────── 명령 ─────────────────────────

def cmd_models(a, cfg):
    print(f"models.json 확인 날짜: {cfg.get('checked')}  출처: {cfg.get('sources', {}).get('pricing')}")
    w = stale_warning(cfg)
    if w:
        print(f"! {w}")
    today = dt.date.today()
    for kind, title in (("image", "이미지"), ("tts", "음성(TTS)"), ("video", "영상")):
        sec = cfg.get(kind, {})
        print(f"\n[{title}] 기본: {sec.get('default')}")
        for mid, m in sec.get("models", {}).items():
            free = "무료 등급 됨" if m.get("free_tier") else "결제 필요"
            if kind == "image":
                p = ", ".join(f"{k} {usd(v)}/장" for k, v in m["usd_per_image"].items())
            elif kind == "tts":
                now, nxt = price_for_today(m["prices"], today)
                per10 = now["usd_per_1m_audio_out"] / 1e6 * sec["audio_tokens_per_second"] * 10
                p = f"10초 약 {usd(per10)}"
                if nxt:
                    p += f" ({nxt['from']} 부터 10초 약 {usd(nxt['usd_per_1m_audio_out'] / 1e6 * sec['audio_tokens_per_second'] * 10)})"
            else:
                p = ", ".join(f"{k} {usd(v)}/초" for k, v in m["usd_per_second"].items())
            mark = " ← 기본" if mid == sec.get("default") else ""
            print(f"  {mid:<30} {free:<10} {p}{mark}")
            if m.get("label"):
                print(f"      {m['label']}")
    for n in cfg.get("notes", []):
        print(f"\n* {n}")


def cmd_image(a, cfg, root):
    mid, m = pick_model(cfg, "image", a.model)
    prompts = read_lines(a.prompt, a.prompt_file, "프롬프트")
    if len(prompts) == 1 and a.n > 1:
        prompts = prompts * a.n
    price = m["usd_per_image"].get(a.size)
    if price is None:
        sys.exit(f"{mid} 는 크기 {a.size} 가격이 models.json 에 없습니다. 있는 것: {', '.join(m['usd_per_image'])}")
    n = len(prompts)
    files = out_paths(root, a.project, "images", a.name, "png", n, a.out)
    est = price * n
    refs = [Path(r) for r in a.ref or []]
    extra = []
    if not m.get("free_tier"):
        extra.append("무료 등급에서는 안 됩니다. 결제 연결 · 선불 충전이 된 키에서만 됩니다.")
    if refs:
        extra.append(f"참고 이미지 {len(refs)}장을 함께 보냅니다(입력 비용은 작아 견적에서 뺌). [확인 필요: 모델이 참고 이미지를 몇 장까지 받는지]")
    extra.append("그림 안의 작은 글자는 깨지기 쉽습니다. 글자 · 숫자는 프롬프트에서 빼고 화면에 코드로 얹으세요.")
    print_estimate("이미지 생성", [
        ("모델", f"{mid} ({m.get('label', '')})"),
        ("건수", f"{n}장 · {a.size} · {a.aspect}"),
        ("예상 비용", f"{usd(est)} (장당 {usd(price)})"),
    ], cfg, root, files, extra, a.yes)
    if not a.yes:
        return
    client = client_or_exit(root)
    done = []
    for prompt, out in zip(prompts, files):
        try:
            res = client.interactions.create(
                model=mid,
                input=[{"type": "text", "text": prompt}] + [image_item(r) for r in refs],
                response_format={"type": "image", "aspect_ratio": a.aspect, "image_size": a.size},
            )
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b64_of(res, "output_image"))
            done.append(out)
            print(f"[저장] {out}")
        except Exception as e:  # noqa: BLE001 — 오류를 쉬운 말로 보여 주고 멈춘다
            fail(e)
            break
    log_cost(root, a.project, "이미지", mid, len(done), None, price * len(done), [rel(root, p) for p in done] or ["(실패)"])


def cmd_tts(a, cfg, root):
    mid, m = pick_model(cfg, "tts", a.model)
    lines = read_lines(a.text, a.text_file, "대사")
    secs = [a.seconds if a.seconds else max(1.0, syllables(t) / a.rate) for t in lines]
    total = sum(secs)
    now, nxt = price_for_today(m["prices"], dt.date.today())
    tps = cfg["tts"].get("audio_tokens_per_second", 25)
    audio_cost = total * tps * now["usd_per_1m_audio_out"] / 1e6
    text_cost = sum(len(t) for t in lines) * now["usd_per_1m_text_in"] / 1e6   # 글자 1개 ≈ 토큰 1개로 넉넉히 잡음 [확인 필요]
    est = audio_cost + text_cost
    files = out_paths(root, a.project, "voice", a.name, "wav", len(lines), a.out)
    extra = ["무료 등급에서도 됩니다(요청 수 한도 있음 — AI Studio 의 Rate limits). 무료 등급이면 청구 0원, 위 금액은 유료 등급일 때입니다."
             if m.get("free_tier") else "무료 등급에서는 안 됩니다."]
    extra.append(f"길이는 1초에 {a.rate:g}음절로 어림했습니다. 실제 길이는 목소리 · 말투에 따라 다릅니다.")
    if nxt:
        extra.append(f"{nxt['from']} 부터 가격이 바뀝니다 — 같은 건이면 약 {usd(total * tps * nxt['usd_per_1m_audio_out'] / 1e6)}.")
    print_estimate("음성(TTS) 생성", [
        ("모델", f"{mid} ({m.get('label', '')})"),
        ("목소리", f"{a.voice}" + (f" · 말투: {a.style}" if a.style else "")),
        ("건수", f"{len(lines)}줄 · 모두 약 {total:.1f}초"),
        ("예상 비용", usd(est)),
    ], cfg, root, files, extra, a.yes)
    if not a.yes:
        return
    client = client_or_exit(root)
    done = []
    for text, out in zip(lines, files):
        item = {"type": "text", "text": text}
        if a.style:   # 말투 · 속도는 글자에 섞지 않고 style 에 적는다(문서: text 는 그대로 읽는 원고)
            item["annotations"] = [{"type": "speech_metadata", "style": a.style}]
        try:
            res = client.interactions.create(
                model=mid,
                input=[{"type": "user_input", "content": [item]}],
                response_format={"type": "audio"},                     # 기본: WAV(24kHz 모노 16bit)
                generation_config={"speech_config": [{"voice": a.voice}]},
            )
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b64_of(res, "output_audio"))
            done.append(out)
            print(f"[저장] {out}")
        except Exception as e:  # noqa: BLE001
            fail(e)
            break
    sec_done = sum(s for s, _ in zip(secs, done))
    log_cost(root, a.project, "음성", mid, len(done), round(sec_done, 1),
             sec_done * tps * now["usd_per_1m_audio_out"] / 1e6, [rel(root, p) for p in done] or ["(실패)"])


def cmd_video(a, cfg, root):
    mid, m = pick_model(cfg, "video", a.model)
    vs = cfg["video"]
    if not (vs.get("seconds_min", 3) <= a.seconds <= vs.get("seconds_max", 15)):
        sys.exit(f"길이는 {vs.get('seconds_min', 3)}~{vs.get('seconds_max', 15)}초 사이로 정하세요(models.json).")
    if a.aspect not in vs.get("aspects", [a.aspect]):
        sys.exit(f"화면비는 {', '.join(vs['aspects'])} 중에서 고르세요.")
    per = m["usd_per_second"].get(a.resolution)
    if per is None:
        sys.exit(f"{mid} 는 {a.resolution} 가격이 models.json 에 없습니다. 있는 것: {', '.join(m['usd_per_second'])}")
    images = [Path(p) for p in a.image or []]
    prompts = read_lines(a.prompt, a.prompt_file, "영상 프롬프트")
    if images and len(prompts) == 1 and len(images) > 1:
        prompts = prompts * len(images)
    if images and len(prompts) != len(images):
        sys.exit(f"시작 이미지 {len(images)}장과 프롬프트 {len(prompts)}줄의 수가 맞지 않습니다.")
    n = len(prompts)
    names = [Path(p).stem for p in images] if images and not a.out and a.name == "clip" else None
    if names:
        files = [unique(root / "projects" / a.project / "clips" / f"{s}.mp4") for s in names]
    else:
        files = out_paths(root, a.project, "clips", a.name, "mp4", n, a.out)
    total = a.seconds * n
    est = per * total
    extra = ["무료 등급에서는 안 됩니다. 결제 연결 · 선불 충전이 된 키에서만 됩니다." if not m.get("free_tier") else "무료 등급에서도 됩니다."]
    if m.get("audio"):
        extra.append("소리가 함께 만들어집니다. 쓸지 끌지는 편집할 때 정합니다.")
    for p in images:
        if not p.exists():
            extra.append(f"시작 이미지가 없습니다: {p}")
    print_estimate("영상 생성", [
        ("모델", f"{mid} ({m.get('label', '')})"),
        ("건수", f"{n}개 × {a.seconds:g}초 = 모두 {total:g}초 · {a.resolution} · {a.aspect}"),
        ("예상 비용", f"{usd(est)} (1초 {usd(per)})"),
        ("시작 이미지", ", ".join(p.name for p in images) if images else "없음(글자만)"),
    ], cfg, root, files, extra, a.yes)
    if not a.yes:
        return
    client = client_or_exit(root)
    done = []
    for i, (prompt, out) in enumerate(zip(prompts, files)):
        inp = ([image_item(images[i])] if images else []) + [{"type": "text", "text": prompt}]
        try:
            res = client.interactions.create(
                model=mid,
                input=inp,
                response_format={"type": "video", "aspect_ratio": a.aspect,
                                 "duration": f"{a.seconds:g}s", "resolution": a.resolution},
            )
            # [확인 필요] 4MB 가 넘는 영상은 문서가 delivery: "uri" 를 권한다 — 그때는 output_video.uri 로 오고
            # 파일 상태가 ACTIVE 가 될 때까지 기다렸다 받아야 한다. 이 스크립트는 기본(inline)만 처리한다.
            out.parent.mkdir(parents=True, exist_ok=True)
            out.write_bytes(b64_of(res, "output_video"))
            done.append(out)
            print(f"[저장] {out}")
        except Exception as e:  # noqa: BLE001
            fail(e)
            break
    log_cost(root, a.project, "영상", mid, len(done), a.seconds * len(done), per * a.seconds * len(done),
             [rel(root, p) for p in done] or ["(실패)"])


# ───────────────────────── 도움 함수 ─────────────────────────

def read_lines(one: str | None, file: str | None, what: str) -> list[str]:
    if file:
        p = Path(file)
        if not p.exists():
            sys.exit(f"{what} 파일이 없습니다: {p}")
        lines = [x.strip() for x in p.read_text(encoding="utf-8").splitlines() if x.strip() and not x.strip().startswith("#")]
    elif one:
        lines = [one.strip()]
    else:
        flag = "--text / --text-file" if what == "대사" else "--prompt / --prompt-file"
        sys.exit(f"{what}가 없습니다. {flag}(파일은 한 줄에 하나)로 주세요.")
    if not lines:
        sys.exit(f"{what} 파일이 비어 있습니다.")
    return lines


def syllables(text: str) -> int:
    """한글 음절 + 영문 · 숫자 덩어리를 대강 센다(낭독 길이 어림용)."""
    ko = sum(1 for ch in text if "가" <= ch <= "힣")
    other = sum(len(w) for w in "".join(ch if ch.isascii() and ch.isalnum() else " " for ch in text).split())
    return max(1, ko + round(other * 0.6))


def rel(root: Path, p: Path) -> str:
    try:
        return p.relative_to(root).as_posix()
    except ValueError:
        return str(p)


def main():
    ap = argparse.ArgumentParser(description="Gemini 이미지 · 음성 · 영상 생성(기본은 견적만, --yes 일 때만 호출)")
    ap.add_argument("--models", default=str(DEFAULT_MODELS), help="모델 · 가격 표(기본: 스킬 폴더의 models.json)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def common(p):
        p.add_argument("--project", required=True, help="projects/ 아래 프로젝트 이름")
        p.add_argument("--root", help="작업 폴더(기본: 지금 폴더). cost-log.md 와 projects/ 가 여기 있다")
        p.add_argument("--model", help="models.json 에 있는 모델 이름(기본: 그 항목의 default)")
        p.add_argument("--out", help="파일 하나를 이 경로로 저장(작업 폴더 기준 상대 경로 가능)")
        p.add_argument("--yes", action="store_true", help="사용자가 견적을 승인했을 때만. 실제로 호출한다(돈이 든다)")

    sub.add_parser("models", help="models.json 의 모델 · 가격 · 확인 날짜 보기")

    p = sub.add_parser("image", help="이미지 생성")
    common(p)
    p.add_argument("--prompt"); p.add_argument("--prompt-file", help="한 줄에 프롬프트 하나(# 로 시작하는 줄은 건너뜀)")
    p.add_argument("--n", type=int, default=1, help="프롬프트 하나로 몇 장(기본 1)")
    p.add_argument("--size", default="1K", help="1K · 2K · 4K (대문자 K)")
    p.add_argument("--aspect", default="9:16")
    p.add_argument("--ref", action="append", help="참고 이미지(여러 번 쓸 수 있음)")
    p.add_argument("--name", default="image", help="저장 이름(확장자 빼고)")

    p = sub.add_parser("tts", help="음성(낭독) 생성")
    common(p)
    p.add_argument("--text"); p.add_argument("--text-file", help="한 줄에 대사 하나 → 줄마다 wav 하나")
    p.add_argument("--voice", default="Kore", help="목소리 이름(공식 문서의 목록에서 고른다)")
    p.add_argument("--style", default="", help="말투 · 속도를 말로(예: 차분하고 조금 천천히)")
    p.add_argument("--rate", type=float, default=KO_SYLLABLES_PER_SEC, help="견적용: 1초에 몇 음절로 어림할지")
    p.add_argument("--seconds", type=float, help="견적용: 한 줄 길이를 직접 정할 때(초)")
    p.add_argument("--name", default="voice")

    p = sub.add_parser("video", help="영상 생성(이미지 → 영상 또는 글자 → 영상)")
    common(p)
    p.add_argument("--image", action="append", help="시작 이미지(여러 장이면 장마다 클립 하나)")
    p.add_argument("--prompt"); p.add_argument("--prompt-file", help="한 줄에 하나 — 시작 이미지 순서와 맞춘다")
    p.add_argument("--seconds", type=float, default=4)
    p.add_argument("--resolution", default="720p")
    p.add_argument("--aspect", default="9:16")
    p.add_argument("--name", default="clip", help="저장 이름(기본: 시작 이미지 이름을 따름)")

    a = ap.parse_args()
    cfg = load_models(Path(a.models))
    if a.cmd == "models":
        return cmd_models(a, cfg)
    root = find_root(a.root)
    if not (root / "projects").exists():
        print(f"(알림) {root} 에 projects 폴더가 없습니다. 작업 폴더가 맞는지 확인하세요 — 저장할 때 새로 만듭니다.")
    {"image": cmd_image, "tts": cmd_tts, "video": cmd_video}[a.cmd](a, cfg, root)


if __name__ == "__main__":
    main()
