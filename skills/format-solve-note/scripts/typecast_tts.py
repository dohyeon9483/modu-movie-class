"""타입캐스트(Typecast) 음성 만들기 — «해결 노트» 대본(data.js)의 제목 · 구절을 한 줄씩 음성으로 만든다.

하위 명령
  voices  목소리 목록 받기. 음성을 만들지 않으므로 무료 5분 · 크레딧을 쓰지 않는다.
          미리듣기 페이지(voices.html)는 타입캐스트가 올려 둔 샘플 소리(preview_url)를 재생만 한다.
      python typecast_tts.py voices                       # 전체
      python typecast_tts.py voices --gender female --age young_adult
  tts     대본을 음성으로. 기본은 «견적만»(몇 줄 · 몇 글자 · 몇 크레딧). --yes 일 때만 실제로 호출한다.
      python typecast_tts.py tts --project projects/solve-001 --voice tc_xxx
      python typecast_tts.py tts --project projects/solve-001 --voice tc_xxx --yes
      python typecast_tts.py tts --project projects/solve-001 --voice tc_xxx --only 3,5 --yes   # 3 · 5번 줄만 다시
  sample  목소리 하나로 짧은 문장 시험(--yes 일 때만 호출)
      python typecast_tts.py sample --voice tc_xxx --text "안녕하세요" --yes

결과: <프로젝트>/voice/00.wav(제목) · 01.wav … (구절 순서). 이어서 format-community-post/scripts/make_timing.py --wavs 로 timing.js.
다시 만든 줄의 예전 파일은 voice/_old/ 에 남긴다. 호출할 때마다 작업 폴더 맨 위 cost-log.md 에 한 줄.

키: 환경 변수 TYPECAST_API_KEY(없으면 윈도우 사용자 설정에서 읽음). 키 값은 어디에도 출력하지 않는다.
필요한 것: 파이썬 3.10+ (추가 설치 없음), node(data.js 읽기).
"""
import argparse
import datetime as dt
import html
import json
import os
import re
import shutil
import subprocess
import sys
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

# 윈도 콘솔(cp949)에서 -h · 한글 출력이 깨지지 않게
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8")
    except Exception:
        pass


try:
    sys.stdout.reconfigure(encoding="utf-8")
except Exception:
    pass

API = "https://api.typecast.ai"
SKILL = Path(__file__).resolve().parent.parent
FREE_CREDITS = 15000          # 무료 플랜 월 제공 크레딧(2026-11-30 문서 기준, 1글자 = 1크레딧)
FREE_SECONDS = 300            # 사용자 확인: 무료 플랜은 생성 음성 5분까지 — 둘 중 먼저 닿는 쪽이 한도
SYL_PER_SEC = 7.0             # 길이 어림: 1초에 7음절(빠르기 1.0 기준)


def est_sec(text, tempo):
    return len(re.findall(r"[가-힣A-Za-z0-9]", text)) / SYL_PER_SEC / max(tempo, 0.5)


# ───────── 키 · 호출 ─────────
def get_key():
    k = os.environ.get("TYPECAST_API_KEY", "").strip()
    if not k and sys.platform == "win32":
        try:
            import winreg
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, "Environment") as h:
                k = str(winreg.QueryValueEx(h, "TYPECAST_API_KEY")[0]).strip()
        except OSError:
            k = ""
    if not k:
        sys.exit("타입캐스트 API 키가 없습니다. TYPECAST_API_KEY 를 저장한 뒤 다시 실행하세요.")
    return k


ERRORS = {401: "키가 맞지 않습니다(AUTH_TOKEN_INVALID). 콘솔에서 키를 다시 확인하세요.",
          402: "크레딧이 부족합니다(CREDIT_INSUFFICIENT). 이번 달 남은 크레딧을 콘솔에서 확인하세요.",
          404: "목소리를 찾지 못했습니다(VOICE_NOT_FOUND). voice_id 를 확인하세요.",
          422: "이 글을 음성으로 만들 수 없습니다(TEXT_NOT_SYNTHESIZABLE 등). 기호 · 빈 줄을 확인하세요.",
          429: "요청이 너무 많습니다(RATE_LIMIT_EXCEEDED). 잠시 뒤 다시 하세요."}


def call(method, path, key, body=None, query=None):
    url = API + path + ("?" + urllib.parse.urlencode(query) if query else "")
    data = json.dumps(body).encode("utf-8") if body is not None else None
    req = urllib.request.Request(url, data=data, method=method,
                                 headers={"X-API-KEY": key, "Content-Type": "application/json", "User-Agent": "solve-note-tts/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=120) as r:
            return r.read(), r.headers.get("Content-Type", "")
    except urllib.error.HTTPError as e:
        detail = e.read()[:300].decode("utf-8", "replace")
        sys.exit(f"호출 실패 {e.code}: {ERRORS.get(e.code, '')}\n서버 응답: {detail}")
    except urllib.error.URLError as e:
        sys.exit(f"연결 실패: {e.reason} — 인터넷 연결을 확인하세요.")


# ───────── 작업 폴더 · 비용 기록 ─────────
def work_root(start: Path):
    for p in [start, *start.parents]:
        if (p / "projects").is_dir():
            return p
    return Path.cwd()


def log_cost(root: Path, project: str, what: str, model: str, n: int, credits: int, files: str):
    f = root / "cost-log.md"
    if not f.exists():
        f.write_text("# 생성 비용 기록\n\n| 날짜 | 프로젝트 | 무엇 | 모델 | 건수 | 초 | 예상 비용 | 실제 비용 | 파일 |\n|---|---|---|---|---|---|---|---|---|\n", encoding="utf-8")
    with f.open("a", encoding="utf-8") as h:
        h.write(f"| {dt.datetime.now():%Y-%m-%d %H:%M} | {project} | 타입캐스트 {what} | {model} | {n} | | {credits} 크레딧 | (콘솔에서 확인) | {files} |\n")


# ───────── voices ─────────
def cmd_voices(a):
    key = get_key()
    q = {"model": a.model}
    if a.gender: q["gender"] = a.gender
    if a.age: q["age"] = a.age
    if a.use_case: q["use_cases"] = a.use_case
    raw, _ = call("GET", "/v3/voices", key, query=q)
    voices = json.loads(raw)
    if isinstance(voices, dict):
        voices = voices.get("voices") or voices.get("result") or []
    out = Path(a.out).resolve()
    out.mkdir(parents=True, exist_ok=True)
    (out / "voices.json").write_text(json.dumps(voices, ensure_ascii=False, indent=1), encoding="utf-8")

    def emo(v):
        for m in v.get("models") or []:
            if m.get("version") == a.model:
                return ", ".join(m.get("emotions") or [])
        return ""
    def name(v):
        n = v.get("voice_name")
        return (n.get("kor") or n.get("eng")) if isinstance(n, dict) else str(n or "")
    rows = []
    for v in voices:
        rows.append({"id": v.get("voice_id", ""), "name": name(v), "eng": (v.get("voice_name") or {}).get("eng", "") if isinstance(v.get("voice_name"), dict) else "",
                     "gender": v.get("gender", ""), "age": v.get("age", ""), "use": ", ".join(v.get("use_cases") or []),
                     "emo": emo(v), "preview": v.get("preview_url", "")})
    # --star: 표시할 이름(예: 타입캐스트가 인기라고 소개한 목소리)은 맨 위에, 거르기와 상관없이 늘 보이게
    stars = [s.strip() for s in (a.star or "").split(",") if s.strip()]
    for r in rows:
        r["star"] = r["name"] in stars
    rows.sort(key=lambda r: (not r["star"], stars.index(r["name"]) if r["star"] else 0))
    print(f"목소리 {len(rows)}개 (모델 {a.model}" + (f", {a.gender}" if a.gender else "") + (f", {a.age}" if a.age else "") + ")")
    for r in rows[: a.show]:
        print(f"  {r['id']:<28} {r['name']:<10} {r['gender']:<7} {r['age']:<12} 감정: {r['emo']}  용도: {r['use'][:40]}")
    if len(rows) > a.show:
        print(f"  … 나머지 {len(rows) - a.show}개는 voices.html · voices.json 에")

    # 미리듣기 페이지(타입캐스트가 주는 미리듣기 소리를 그대로 재생 — 크레딧 안 씀)
    trs = "\n".join(
        f"<tr data-g='{html.escape(r['gender'])}' data-a='{html.escape(r['age'])}' data-u='{html.escape(r['use'])}' data-s='{1 if r['star'] else 0}'{' style=background:#fff8db' if r['star'] else ''}><td><b>{'⭐ ' if r['star'] else ''}{html.escape(r['name'])}</b><br><small>{html.escape(r['eng'])}</small></td>"
        f"<td>{html.escape(r['gender'])}<br><small>{html.escape(r['age'])}</small></td><td><small>{html.escape(r['use'])}</small></td>"
        f"<td><small>{html.escape(r['emo'])}</small></td><td>{'<audio controls preload=none src=\"' + html.escape(r['preview']) + '\"></audio>' if r['preview'] else '(미리듣기 없음)'}</td>"
        f"<td><code>{html.escape(r['id'])}</code></td></tr>" for r in rows)
    all_uses = sorted({u for v in voices for u in (v.get("use_cases") or [])})
    uses = "".join(f"<option{' selected' if u == 'TikTok/Reels/Shorts' else ''}>{html.escape(u)}</option>" for u in all_uses)
    page = f"""<!doctype html><html lang=ko><head><meta charset=utf-8><title>타입캐스트 목소리 미리듣기</title>
<style>body{{font:15px/1.5 "Malgun Gothic",sans-serif;margin:24px;color:#111}}table{{border-collapse:collapse;width:100%}}td,th{{border-bottom:1px solid #e3e3e3;padding:8px;text-align:left;vertical-align:middle}}
th{{background:#f4f6fa;position:sticky;top:0}}code{{background:#f1f1f1;padding:2px 6px;border-radius:4px}}audio{{height:34px}}.f{{margin:12px 0}}select{{font:inherit;padding:4px}}</style></head><body>
<h2>타입캐스트 목소리 미리듣기 · 모델 {html.escape(a.model)} · {len(rows)}개</h2>
<p>재생해 보고 마음에 드는 목소리의 <b>이름</b>을 Claude 에게 알려 주세요. (미리듣기 재생은 크레딧을 쓰지 않습니다 · 받은 날 {dt.date.today()})</p>
{'<p>⭐ = 타입캐스트 블로그가 인기 캐릭터로 소개한 목소리(맨 위, 거르기와 상관없이 늘 보임). 실제 사용 순위는 공개되지 않아 확인할 수 없습니다.</p>' if stars else ''}
<div class=f>성별 <select id=g><option value="">전체</option><option>female</option><option>male</option></select>
 나이 <select id=ag><option value="">전체</option><option>child</option><option>teenager</option><option selected>young_adult</option><option>middle_age</option><option>elder</option></select>
 용도 <select id=u><option value="">전체</option>{uses}</select> <b id=n></b></div>
<table><tr><th>이름</th><th>성별 · 나이</th><th>용도</th><th>감정</th><th>미리듣기</th><th>voice_id</th></tr>
{trs}</table>
<script>const $=i=>document.getElementById(i);const f=()=>{{const g=$('g').value,a=$('ag').value,u=$('u').value;let n=0;document.querySelectorAll('tr[data-g]').forEach(r=>{{const ok=r.dataset.s==='1'||(!g||r.dataset.g===g)&&(!a||r.dataset.a===a)&&(!u||r.dataset.u.includes(u));r.style.display=ok?'':'none';n+=ok}});$('n').textContent=n+'개'}};
['g','ag','u'].forEach(i=>$(i).onchange=f);f();</script></body></html>"""
    (out / "voices.html").write_text(page, encoding="utf-8")
    print(f"→ {out / 'voices.html'}")


# ───────── 대본 읽기(data.js) ─────────
def read_data(project: Path):
    data_js = project / "data.js"
    if not data_js.exists():
        sys.exit(f"data.js 가 없습니다: {data_js}")
    js = "global.window={};require(process.argv[1]);process.stdout.write(JSON.stringify(window.DATA))"
    try:
        r = subprocess.run(["node", "-e", js, str(data_js)], capture_output=True, text=True, encoding="utf-8", timeout=30)
    except FileNotFoundError:
        sys.exit("node 가 없습니다 — data.js 를 읽으려면 Node.js 가 필요합니다.")
    if r.returncode != 0:
        sys.exit("data.js 를 읽지 못했습니다:\n" + r.stderr[:500])
    return json.loads(r.stdout)


def plain(s):
    return re.sub(r"[{}]", "", str(s or "")).strip()


def lines_of(D):
    items = []
    if D.get("readTitle"):
        items.append({"text": plain(D["title"] if isinstance(D["title"], str) else " ".join(D["title"])), "who": "me", "kind": "제목"})
    for b in D.get("beats", []):
        items.append({"text": plain(b.get("text")), "who": b.get("who") or "me", "kind": b.get("stage") or ""})
    return items


# ───────── tts ─────────
def tts_body(text, voice, a, prev="", nxt="", emotion=None):
    body = {"voice_id": voice, "text": text, "model": a.model, "language": "kor",
            "output": {"audio_tempo": a.tempo, "audio_pitch": a.pitch, "target_lufs": a.lufs, "audio_format": "wav"}}
    if a.trim is not None:
        body["output"]["remove_silence_ms"] = a.trim
    if emotion:
        body["prompt"] = {"emotion_type": "preset", "emotion_preset": emotion, "emotion_intensity": a.intensity}
    else:
        body["prompt"] = {"emotion_type": "smart", "previous_text": prev, "next_text": nxt}
    return body


def cmd_tts(a):
    project = Path(a.project).resolve()
    D = read_data(project)
    items = lines_of(D)
    only = {int(x) for x in a.only.split(",")} if a.only else None
    todo = [i for i in range(len(items)) if only is None or i in only]
    vdir = project / "voice"

    print(f"프로젝트 {project.name} · 모델 {a.model} · 빠르기 {a.tempo}배 · 감정 {'smart(앞뒤 문장으로 말투 자동)' if not a.emotion else a.emotion}")
    print(f"주인공 목소리 {a.voice}" + (f" · 상대 말 목소리 {a.other_voice}" if a.other_voice else ""))
    total = 0; secs = 0.0
    for i, it in enumerate(items):
        mark = "▶" if i in todo else " "
        n = len(it["text"])
        if i in todo: total += n; secs += est_sec(it["text"], a.tempo)
        who = "상대" if it["who"] == "other" else "나"
        print(f" {mark} {i:02d}.wav  {it['kind']:<6} {who:<2} {n:>3}자  {it['text']}")
    print(f"\n만들 줄 {len(todo)}개 · {total}글자 = 약 {total} 크레딧 · 음성 약 {secs:.0f}초")
    print(f"무료 플랜 기준: 5분({FREE_SECONDS}초) 중 약 {secs / FREE_SECONDS:.0%} · 크레딧 {FREE_CREDITS:,} 중 {total / FREE_CREDITS:.1%} (길이는 어림값)")
    if not a.yes:
        print("※ 견적만 냈습니다. 실제로 만들려면 같은 명령 끝에 --yes 를 붙이세요.")
        return
    key = get_key()
    vdir.mkdir(parents=True, exist_ok=True)
    made = []
    for i in todo:
        it = items[i]
        voice = a.other_voice if (it["who"] == "other" and a.other_voice) else a.voice
        emotion = a.other_emotion if (it["who"] == "other" and a.other_emotion) else a.emotion
        prev = items[i - 1]["text"] if i > 0 else ""
        nxt = items[i + 1]["text"] if i + 1 < len(items) else ""
        out = vdir / f"{i:02d}.wav"
        if out.exists():
            old = vdir / "_old"; old.mkdir(exist_ok=True)
            shutil.move(str(out), str(old / f"{i:02d}_{dt.datetime.now():%H%M%S}.wav"))
        raw, ctype = call("POST", "/v1/text-to-speech", key, body=tts_body(it["text"], voice, a, prev, nxt, emotion))
        if not raw[:4] == b"RIFF":
            sys.exit(f"{i:02d}: 음성 대신 다른 응답이 왔습니다({ctype}): {raw[:200]!r}")
        out.write_bytes(raw)
        made.append(out.name)
        print(f"  ✓ {out.name}  ({len(raw) / 1024:.0f} KB)")
    log_cost(work_root(project), project.name, "낭독", a.model, len(made), total, ", ".join(made))
    print(f"\n완료 {len(made)}개 → {vdir}")
    print("다음: make_timing.py --wavs 로 이어 붙이고 timing.js 를 만듭니다.")


def cmd_sample(a):
    n = len(a.text)
    print(f"시험 문장 {n}글자 = 약 {n} 크레딧 · 음성 약 {est_sec(a.text, a.tempo):.0f}초(무료 5분에서 빠짐) · 목소리 {a.voice} · 모델 {a.model}")
    if not a.yes:
        print("※ 견적만 냈습니다. 만들려면 --yes"); return
    raw, ctype = call("POST", "/v1/text-to-speech", get_key(), body=tts_body(a.text, a.voice, a, emotion=a.emotion))
    out = Path(a.out).resolve(); out.parent.mkdir(parents=True, exist_ok=True)
    if out.exists(): out = out.with_name(out.stem + f"_{dt.datetime.now():%H%M%S}" + out.suffix)
    out.write_bytes(raw)
    log_cost(work_root(out.parent), "sample", "시험", a.model, 1, n, out.name)
    print(f"→ {out}")


def main():
    ap = argparse.ArgumentParser(description="타입캐스트 음성 만들기(해결 노트)")
    sub = ap.add_subparsers(dest="cmd", required=True)

    v = sub.add_parser("voices", help="목소리 목록 · 미리듣기 페이지")
    v.add_argument("--model", default="ssfm-v31")
    v.add_argument("--gender", choices=["male", "female"])
    v.add_argument("--age", choices=["child", "teenager", "young_adult", "middle_age", "elder"])
    v.add_argument("--use-case", dest="use_case")
    v.add_argument("--out", default="assets/typecast")
    v.add_argument("--show", type=int, default=30, help="화면에 보여 줄 줄 수")
    v.add_argument("--star", help="맨 위에 ⭐로 올릴 목소리 이름(쉼표로). 예: 한나,세진")
    v.set_defaults(fn=cmd_voices)

    def common(p):
        p.add_argument("--voice", required=True, help="voice_id (tc_ 로 시작)")
        p.add_argument("--model", default="ssfm-v31")
        p.add_argument("--tempo", type=float, default=1.1, help="빠르기 0.5~2 (썰 낭독 1.1~1.2)")
        p.add_argument("--pitch", type=int, default=0, help="음높이 -12~12")
        p.add_argument("--lufs", type=float, default=-14, help="음량 맞춤(쇼츠 -14)")
        p.add_argument("--trim", type=int, default=150, help="앞뒤 침묵 자르기(ms, 0~1000)")
        p.add_argument("--emotion", help="비우면 smart(앞뒤 문장으로 자동)")
        p.add_argument("--intensity", type=float, default=1.0, help="프리셋 감정 세기 0~2")
        p.add_argument("--yes", action="store_true", help="실제로 호출(크레딧 사용)")

    t = sub.add_parser("tts", help="대본(data.js) → 줄마다 wav")
    t.add_argument("--project", required=True)
    t.add_argument("--other-voice", dest="other_voice", help="상대 말(who: other) 목소리")
    t.add_argument("--other-emotion", dest="other_emotion")
    t.add_argument("--only", help="이 번호 줄만(예: 3,5). 0 = 제목")
    common(t); t.set_defaults(fn=cmd_tts)

    s = sub.add_parser("sample", help="짧은 문장 시험")
    s.add_argument("--text", required=True)
    s.add_argument("--out", default="assets/typecast/sample.wav")
    common(s); s.set_defaults(fn=cmd_sample)

    a = ap.parse_args()
    a.fn(a)


if __name__ == "__main__":
    main()
