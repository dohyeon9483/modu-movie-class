"""같은 HTML 틀 하나 + 데이터 파일 여러 개 → 여러 편을 한꺼번에(점검 → 정지컷 → 확인 → 렌더).

    python series_batch.py init    projects/시리즈 --template skills/format-ranking/templates --episodes 3
    python series_batch.py check   projects/시리즈                     # 편마다 데이터 · 사실 확인표 점검표
    python series_batch.py stills  projects/시리즈 --every 1           # 편마다 정지컷 시트(stills-sheet 스킬)
    python series_batch.py approve projects/시리즈 ep01 ep02           # 사람이 정지컷을 보고 «확정»한 편 기록
    python series_batch.py render  projects/시리즈 --scale 0.5         # 확정된 편의 렌더 계획만 보여 줌
    python series_batch.py render  projects/시리즈 --yes               # 실제 렌더(html-render 스킬)

시리즈 폴더 구조
    projects/시리즈/
      index.html  (+ 틀이 쓰는 파일)        ← 틀 하나. 모든 편이 같이 쓴다
      series.json                           ← 설정(아래)
      episodes/ep01/data.js                 ← 편마다 데이터(화면 글자 · 숫자)
      episodes/ep01/facts.md                ← 편마다 사실 확인표(숫자 · 출처 · 시점 · 이용 조건)

series.json
    {"template": "index.html",        틀 파일
     "data_param": "data",            틀이 «index.html?data=파일» 로 데이터를 바꿔 읽으면 그 이름. 못 하면 null → 편마다 틀을 복사
     "data_file": "data.js", "facts_file": "facts.md",
     "check_keys": ["value"],         사실 확인표와 대조할 숫자 칸 이름
     "size": "1080x1920",
     "approved": []}                  확정된 편(approve 명령이 적는다)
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
DEFAULT_CFG = {"template": "index.html", "data_param": "data", "data_file": "data.js", "facts_file": "facts.md",
               "check_keys": ["value"], "size": "1080x1920", "approved": []}
EXAMPLE_MARKS = ["예시", "○○", "example.org"]


# ------------------------------------------------------------------ 공통
def load_cfg(series: Path):
    p = series / "series.json"
    cfg = dict(DEFAULT_CFG)
    if p.exists():
        cfg.update(json.loads(p.read_text(encoding="utf-8")))
    return cfg


def save_cfg(series: Path, cfg):
    (series / "series.json").write_text(json.dumps(cfg, ensure_ascii=False, indent=1), encoding="utf-8")


def episodes(series: Path, only=None):
    root = series / "episodes"
    eps = sorted(p.name for p in root.iterdir() if p.is_dir()) if root.exists() else []
    if only:
        missing = [e for e in only if e not in eps]
        if missing:
            sys.exit(f"없는 편: {', '.join(missing)} (있는 편: {', '.join(eps)})")
        eps = [e for e in eps if e in only]
    return eps


def find_sibling(skill, script):
    """같은 skills 폴더 안의 다른 스킬 스크립트(예: stills-sheet/scripts/stills.py)."""
    for p in HERE.parents:
        cand = p / skill / "scripts" / script
        if cand.exists():
            return cand
    return None


# ------------------------------------------------------------------ 데이터 읽기
def read_data(path: Path):
    """data.js(window.DATA = {...}) 또는 data.json 을 파이썬 값으로. node 가 있으면 node 로 정확히, 없으면 JSON 으로 시도."""
    text = path.read_text(encoding="utf-8")
    if path.suffix == ".json":
        return json.loads(text)
    node = shutil.which("node")
    if node:
        js = ("global.window=globalThis;const fs=require('fs');eval(fs.readFileSync(process.argv[1],'utf8'));"
              "process.stdout.write(JSON.stringify(globalThis.DATA||null))")
        r = subprocess.run([node, "-e", js, str(path)], capture_output=True, text=True, encoding="utf-8")
        if r.returncode == 0 and r.stdout.strip() not in ("", "null"):
            return json.loads(r.stdout)
        raise ValueError("data.js 를 읽지 못함: " + (r.stderr.strip().splitlines() or ["window.DATA 가 없음"])[-1])
    m = re.search(r"=\s*(\{.*\})\s*;?\s*$", re.sub(r"^\s*//.*$", "", text, flags=re.M), re.S)
    if not m:
        raise ValueError("node 가 없어서 data.js 를 읽지 못함(node 를 설치하거나 data.json 으로)")
    return json.loads(m.group(1))


def collect_numbers(obj, keys, path=""):
    out = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            p = f"{path}.{k}" if path else k
            if k in keys and isinstance(v, (int, float)) and not isinstance(v, bool):
                label = obj.get("name") or obj.get("label") or obj.get("rank") or ""
                out.append((p, v, str(label)))
            else:
                out += collect_numbers(v, keys, p)
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            out += collect_numbers(v, keys, f"{path}[{i}]")
    return out


def parse_facts(path: Path):
    """facts.md 의 첫 표(사실)를 줄 목록으로: 머리줄 이름 → 칸 값."""
    rows, header = [], None
    for line in path.read_text(encoding="utf-8").splitlines():
        s = line.strip()
        if not s.startswith("|"):
            if header and rows:
                break          # 첫 표가 끝남
            continue
        cells = [c.strip() for c in s.strip("|").split("|")]
        if header is None:
            header = cells
            continue
        if all(re.fullmatch(r":?-{2,}:?", c) for c in cells if c):
            continue
        rows.append(dict(zip(header, cells)))
    return header or [], rows


def col(row, *names):
    for n in names:
        for k, v in row.items():
            if n in k:
                return v
    return ""


def numbers_in(text):
    return [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*\.?\d*", text or "")]


# ------------------------------------------------------------------ check
def check_episode(series: Path, cfg, ep):
    d = series / "episodes" / ep
    res = {"ep": ep, "problems": [], "notes": [], "numbers": 0, "matched": 0}
    data_p, facts_p = d / cfg["data_file"], d / cfg["facts_file"]
    if not data_p.exists():
        res["problems"].append(f"데이터 파일 없음({cfg['data_file']})")
        return res
    try:
        data = read_data(data_p)
    except Exception as e:
        res["problems"].append(str(e))
        return res
    raw = data_p.read_text(encoding="utf-8")
    body = "\n".join(l for l in raw.splitlines() if not l.strip().startswith("//"))
    marks = [m for m in EXAMPLE_MARKS if m in body]
    if marks:
        res["problems"].append(f"데이터에 예시 표시가 남아 있음({', '.join(marks)})")
    nums = collect_numbers(data, set(cfg["check_keys"]))
    res["numbers"] = len(nums)
    if not facts_p.exists():
        res["problems"].append(f"사실 확인표 없음({cfg['facts_file']})")
        return res
    header, rows = parse_facts(facts_p)
    if not rows:
        res["problems"].append("사실 확인표에 표가 없음")
        return res
    ok_rows = [r for r in rows if "확인됨" in col(r, "확인")]
    res["notes"].append(f"표 {len(rows)}줄 중 확인됨 {len(ok_rows)}줄")
    facts_text = facts_p.read_text(encoding="utf-8")
    marks = [m for m in EXAMPLE_MARKS if m in facts_text]
    if marks:
        res["problems"].append(f"사실 확인표에 예시 표시가 남아 있음({', '.join(marks)})")
    for r in ok_rows:
        miss = [n for n, keys in (("출처", ("출처",)), ("시점", ("시점", "날짜")), ("이용 조건", ("이용 조건", "조건")))
                if col(r, *keys) in ("", "—", "-")]
        if miss:
            res["problems"].append(f"«{col(r, '항목')}» 줄에 {'·'.join(miss)} 칸이 비어 있음")
    allowed = []
    for r in ok_rows:
        allowed += numbers_in(col(r, "값"))
    bad = []
    for p, v, label in nums:
        if any(abs(v - a) < 1e-9 for a in allowed):
            res["matched"] += 1
        else:
            bad.append(f"{label or p}={v:g}")
    if bad:
        res["problems"].append(f"사실 확인표(확인됨 줄)에 없는 숫자 {len(bad)}개: " + ", ".join(bad[:5]) + (" …" if len(bad) > 5 else ""))
    return res


def cmd_check(a):
    series = Path(a.series)
    cfg = load_cfg(series)
    eps = episodes(series, a.only)
    if not eps:
        sys.exit("episodes/ 아래에 편 폴더가 없습니다. init 으로 만들거나 직접 만드세요.")
    results = [check_episode(series, cfg, ep) for ep in eps]
    lines = ["| 편 | 숫자 대조 | 확정 | 상태 | 걸린 것 |", "|---|---|---|---|---|"]
    for r in results:
        state = "통과" if not r["problems"] else "고칠 것 있음"
        lines.append(f"| {r['ep']} | {r['matched']}/{r['numbers']} | {'예' if r['ep'] in cfg['approved'] else '-'} | {state} | "
                     + ("<br>".join(r["problems"]) or " · ".join(r["notes"])) + " |")
    table = "\n".join(lines)
    print(table)
    (series / "series_check.md").write_text("# 시리즈 점검표\n\n" + table + "\n\n숫자 대조: 데이터의 "
                                            + ", ".join(cfg["check_keys"]) + " 칸 숫자가 사실 확인표의 «확인됨» 줄 «값» 칸에 그대로 있는지.\n",
                                            encoding="utf-8")
    print(f"\n저장: {series / 'series_check.md'}")
    bad = [r["ep"] for r in results if r["problems"]]
    if bad:
        print(f"⚠ 고칠 것이 있는 편: {', '.join(bad)} — 이 편들은 정지컷 · 렌더에서 빠진다(--force 로 정지컷만 볼 수 있음).")
    return results


# ------------------------------------------------------------------ init
def cmd_init(a):
    series, tpl = Path(a.series), Path(a.template)
    if not tpl.is_dir():
        sys.exit(f"틀 폴더가 없습니다: {tpl}")
    series.mkdir(parents=True, exist_ok=True)
    cfg = load_cfg(series)
    for f in tpl.iterdir():                       # 틀 복사(이미 있으면 그대로 둔다)
        dst = series / f.name
        if f.is_file() and not dst.exists():
            shutil.copy2(f, dst)
    facts_tpl = next((p / "fact-sheet" / "templates" / "facts.md" for p in HERE.parents
                      if (p / "fact-sheet" / "templates" / "facts.md").exists()), None)   # fact-sheet 스킬의 틀
    for i in range(1, a.episodes + 1):
        d = series / "episodes" / f"ep{i:02d}"
        d.mkdir(parents=True, exist_ok=True)
        if not (d / cfg["data_file"]).exists() and (tpl / cfg["data_file"]).exists():
            shutil.copy2(tpl / cfg["data_file"], d / cfg["data_file"])
        if not (d / cfg["facts_file"]).exists():
            if facts_tpl and facts_tpl.exists():
                shutil.copy2(facts_tpl, d / cfg["facts_file"])
            else:
                (d / cfg["facts_file"]).write_text(
                    "# 사실 확인표 — 예시\n\n| # | 항목 | 값 | 출처 URL | 조사 · 게시 시점 | 이용 조건 | 비고 | 확인 |\n"
                    "|---|---|---|---|---|---|---|---|\n| 1 | 예시 항목 | 예시 값 | https://example.org | ○○ | ○○ | | 확인 못 함 |\n",
                    encoding="utf-8")
    save_cfg(series, cfg)
    print(f"시리즈 폴더 준비: {series} — 편 {a.episodes}개(episodes/ep01~). 편마다 data.js 와 facts.md 를 채우세요(지금은 예시 값).")


# ------------------------------------------------------------------ stills · render
def page_and_query(series: Path, cfg, ep):
    """(장면 파일, 주소 뒤에 붙일 값). data_param 이 없으면 편 폴더에 틀을 복사해서 그 편의 장면 파일을 쓴다."""
    d = series / "episodes" / ep
    if cfg.get("data_param"):
        rel = f"episodes/{ep}/{cfg['data_file']}"
        return series / cfg["template"], f"{cfg['data_param']}={rel}"
    keep = {cfg["data_file"], cfg["facts_file"], "series.json", "series_check.md"}
    for f in series.iterdir():                    # 편마다 틀 복사 — 편의 데이터 · 사실 확인표는 절대 덮어쓰지 않는다
        if f.is_file() and f.name not in keep and f.suffix != ".md":
            shutil.copy2(f, d / f.name)
    return d / cfg["template"], ""


def run_or_show(cmd, dry):
    print(("  (계획) " if dry else "  → ") + " ".join(f'"{c}"' if " " in str(c) else str(c) for c in cmd), flush=True)
    if dry:
        return 0
    return subprocess.run(cmd).returncode


def cmd_stills(a):
    series = Path(a.series)
    cfg = load_cfg(series)
    script = Path(a.stills_script) if a.stills_script else find_sibling("stills-sheet", "stills.py")
    if not script or not script.exists():
        sys.exit("stills-sheet 스킬의 stills.py 를 찾지 못했습니다(--stills-script 로 경로를 주세요).")
    results = cmd_check(argparse.Namespace(series=a.series, only=a.only))
    print()
    for r in results:
        if r["problems"] and not a.force:
            print(f"· {r['ep']}: 건너뜀(점검에서 고칠 것 있음)")
            continue
        page, query = page_and_query(series, cfg, r["ep"])
        out = series / "episodes" / r["ep"] / f"stills_{r['ep']}.png"
        cmd = [sys.executable, str(script), str(page), "--every", str(a.every), "--size", cfg["size"], "--root", str(series),
               "--out", str(out)]
        if query:
            cmd += ["--query", query]
        if a.guide:
            cmd += ["--guide"]
        print(f"· {r['ep']} 정지컷")
        run_or_show(cmd, False)
    print("\n정지컷을 사람이 보고 «확정»한 편만 approve 로 적은 뒤 렌더한다.")


def cmd_approve(a):
    series = Path(a.series)
    cfg = load_cfg(series)
    eps = episodes(series, a.eps)
    if a.remove:
        cfg["approved"] = [e for e in cfg["approved"] if e not in eps]
    else:
        cfg["approved"] += [e for e in eps if e not in cfg["approved"]]
    save_cfg(series, cfg)
    print("확정된 편:", ", ".join(cfg["approved"]) or "없음")


def cmd_render(a):
    series = Path(a.series)
    cfg = load_cfg(series)
    script = Path(a.render_script) if a.render_script else find_sibling("html-render", "render_html.py")
    if not script or not script.exists():
        sys.exit("html-render 스킬의 render_html.py 를 찾지 못했습니다(--render-script 로 경로를 주세요).")
    results = cmd_check(argparse.Namespace(series=a.series, only=a.only))
    todo = [r["ep"] for r in results if not r["problems"] and r["ep"] in cfg["approved"]]
    skip = [r["ep"] for r in results if r["ep"] not in todo]
    print(f"\n렌더할 편: {', '.join(todo) or '없음'}" + (f"  · 빠지는 편: {', '.join(skip)}(점검 통과 + 확정된 편만)" if skip else ""))
    if not a.yes:
        print("계획만 보여 줍니다. 사람이 확인한 뒤 --yes 를 붙여 실행하세요.")
    out_dir = Path(a.out_dir) if a.out_dir else series / "exports"
    for ep in todo:
        page, query = page_and_query(series, cfg, ep)
        out = out_dir / f"{series.name}_{ep}{'_check' if a.scale < 1 else ''}.mp4"
        cmd = [sys.executable, str(script), str(page), "--out", str(out), "--size", cfg["size"], "--root", str(series),
               "--scale", str(a.scale)]
        if query:
            cmd += ["--query", query]
        if a.audio_name and (series / "episodes" / ep / a.audio_name).exists():
            cmd += ["--audio", str(series / "episodes" / ep / a.audio_name)]
        if a.yes:
            out_dir.mkdir(parents=True, exist_ok=True)
        code = run_or_show(cmd, not a.yes)
        if code:
            print(f"⚠ {ep} 렌더 실패(코드 {code}) — 다음 편으로 넘어간다.")


def main():
    ap = argparse.ArgumentParser(description="같은 틀 · 여러 데이터 → 여러 편")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("init"); p.add_argument("series"); p.add_argument("--template", required=True)
    p.add_argument("--episodes", type=int, default=3)
    p = sub.add_parser("check"); p.add_argument("series"); p.add_argument("--only", nargs="*")
    p = sub.add_parser("stills"); p.add_argument("series"); p.add_argument("--only", nargs="*")
    p.add_argument("--every", type=float, default=1.0); p.add_argument("--guide", action="store_true", help="가림 영역 겹쳐 보기")
    p.add_argument("--force", action="store_true", help="점검에서 걸린 편도 정지컷은 찍기"); p.add_argument("--stills-script")
    p = sub.add_parser("approve"); p.add_argument("series"); p.add_argument("eps", nargs="+")
    p.add_argument("--remove", action="store_true", help="확정 취소")
    p = sub.add_parser("render"); p.add_argument("series"); p.add_argument("--only", nargs="*")
    p.add_argument("--scale", type=float, default=1.0); p.add_argument("--yes", action="store_true")
    p.add_argument("--out-dir"); p.add_argument("--audio-name", help="편 폴더 안의 소리 파일 이름(있으면 붙임)")
    p.add_argument("--render-script")
    a = ap.parse_args()
    r = {"init": cmd_init, "check": cmd_check, "stills": cmd_stills, "approve": cmd_approve, "render": cmd_render}[a.cmd](a)
    if a.cmd == "check" and any(x["problems"] for x in r):
        sys.exit(1)


if __name__ == "__main__":
    main()
