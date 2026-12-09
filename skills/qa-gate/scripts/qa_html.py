"""HTML 시안 배치 점검 — render(t) 장면을 처음부터 끝까지 넘기며 글자 겹침 · 화면 밖 · 글 넘침 · 가림 영역 · 그림 잘림 · 글꼴을 잰다.
정지컷을 눈으로 보기 전에 기계가 먼저 좁힌다. 렌더(mp4) 전에 돌린다.

    python qa_html.py projects/p/index.html                     # 0.5초마다, 세로 1080x1920, 가림 영역 common
    python qa_html.py projects/p/index.html --step 0.25 --platform reels
    python qa_html.py 장면.html --size 1920x1080                  # 가로 장면(가림 영역 검사는 안 함)
    python qa_html.py projects/p/index.html --ignore ".deco,.bg-text"   # 일부러 겹친 장식은 빼기

보는 것(보이는 것만 — 불투명도 0.6 넘는 것)
  겹침       서로 다른 글자 줄이 겹친다(한 글이 다른 글을 품은 것은 빼고)
  화면 밖    글자가 화면 가장자리 밖으로 2px 넘게 나간다
  글 넘침    글 상자가 내용보다 좁아 글이 잘린다(scrollWidth > clientWidth, overflow 가 visible 이 아님)
  가림 영역  세로 화면에서 글자가 앱 버튼 · 설명 글 자리(_shared/safezones.json)에 걸린다
  그림 잘림  그림 원본 중 화면에 안 보이는 부분이 1% 넘게 1초 이상(object-fit:cover · 확대 · 칸 밖)
  글꼴       @font-face · CDN 으로 지정한 웹 글꼴을 아직 못 불러왔다(인터넷 · 주소 문제 — □ 로 깨지거나 다른 글꼴로 나옴).
             컴퓨터에 없는 글꼴 이름을 적은 경우는 못 잡는다 — 정지컷으로 본다
같은 문제가 이어진 시각은 한 줄로 묶는다. 결과는 화면 출력 + <장면 폴더>/qa_<이름>.md. 문제가 있으면 종료 코드 1.
장식이라 일부러 겹치거나 잘린 것은 요소에 data-qa="ignore" 또는 aria-hidden="true" 를 붙이거나 --ignore 로 뺀다.
"""
import argparse
import sys
from pathlib import Path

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
sys.path.insert(0, str(SHARED))
import safezones  # noqa: E402

JS = r"""([ignore, zones]) => {
  const out = [];
  const skip = e => { for (let n = e; n && n.nodeType === 1; n = n.parentElement) {
      if (n.getAttribute('data-qa') === 'ignore' || n.getAttribute('aria-hidden') === 'true') return true;
      if (ignore && n.matches && n.matches(ignore)) return true; } return false };
  const op = e => { let o = 1; for (let n = e; n && n.nodeType === 1; n = n.parentElement) { const s = getComputedStyle(n);
      if (s.display === 'none' || s.visibility === 'hidden') return 0; o *= +s.opacity } return o };
  const W = innerWidth, H = innerHeight;
  // 1. 글자 줄: 텍스트 노드마다 실제 글자 영역(위아래 글꼴 여백 15%씩 뺌)
  const items = [], byEl = new Map();
  const tw = document.createTreeWalker(document.body, NodeFilter.SHOW_TEXT); let tn;
  while ((tn = tw.nextNode())) {
    const txt = tn.textContent.replace(/\s+/g, ' ').trim(); if (!txt) continue;
    const el = tn.parentElement; if (!el || skip(el) || ['SCRIPT', 'STYLE', 'TITLE'].includes(el.tagName)) continue;
    if (op(el) < .6) continue;
    const g = document.createRange(); g.selectNodeContents(tn);
    const rs = [...g.getClientRects()].filter(x => x.width > 1 && x.height > 1); if (!rs.length) continue;
    const r = [Math.min(...rs.map(x => x.left)), Math.min(...rs.map(x => x.top + x.height * .15)),
               Math.max(...rs.map(x => x.right)), Math.max(...rs.map(x => x.bottom - x.height * .15))];
    let it = byEl.get(el);
    if (it) { it.r = [Math.min(it.r[0], r[0]), Math.min(it.r[1], r[1]), Math.max(it.r[2], r[2]), Math.max(it.r[3], r[3])]; it.txt = (it.txt + ' ' + txt).slice(0, 30); }
    else { it = { el, r, txt: txt.slice(0, 30), tag: (el.id ? '#' + el.id : el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\s+/)[0] : '')) }; byEl.set(el, it); items.push(it); }
  }
  const inter = (a, b) => { const w = Math.min(a[2], b[2]) - Math.max(a[0], b[0]), h = Math.min(a[3], b[3]) - Math.max(a[1], b[1]); return w > 0 && h > 0 ? w * h : 0 };
  const area = r => (r[2] - r[0]) * (r[3] - r[1]);
  for (let i = 0; i < items.length; i++) for (let j = i + 1; j < items.length; j++) {
    const A = items[i], B = items[j]; if (A.el.contains(B.el) || B.el.contains(A.el)) continue;
    const s = inter(A.r, B.r); if (s < 60 || s < .03 * Math.min(area(A.r), area(B.r))) continue;
    out.push({ kind: '겹침', a: A.txt, b: B.txt, where: A.tag + ' × ' + B.tag });
  }
  for (const I of items) {
    const r = I.r;
    if (r[0] < -2 || r[1] < -2 || r[2] > W + 2 || r[3] > H + 2) out.push({ kind: '화면 밖', a: I.txt, b: r.map(Math.round).join(','), where: I.tag });
    for (const z of zones) if (inter(r, [z[1], z[2], z[1] + z[3], z[2] + z[4]]) > 40) out.push({ kind: '가림 영역', a: I.txt, b: z[0], where: I.tag });
    const s = getComputedStyle(I.el);
    if (I.el.scrollWidth > I.el.clientWidth + 2 && s.overflowX !== 'visible') out.push({ kind: '글 넘침', a: I.txt, b: `${I.el.scrollWidth}>${I.el.clientWidth}`, where: I.tag });
    const fam = s.fontFamily.split(',')[0].trim().replace(/^["']|["']$/g, '');
    const generic = ['serif', 'sans-serif', 'monospace', 'cursive', 'system-ui', 'fantasy'].includes(fam);
    if (!generic && document.fonts && !document.fonts.check(`${s.fontWeight} 20px "${fam}"`, I.txt.slice(0, 8))) out.push({ kind: '글꼴', a: I.txt, b: fam, where: I.tag });
  }
  // 2. 그림 잘림(object-fit · 확대 · 칸 밖)
  const clip = (a, b) => ({ l: Math.max(a.l, b.left ?? b.l), t: Math.max(a.t, b.top ?? b.t), r: Math.min(a.r, b.right ?? b.r), b: Math.min(a.b, b.bottom ?? b.b) });
  for (const im of document.querySelectorAll('img')) {
    if (skip(im) || !im.naturalWidth || op(im) < .6) continue;
    const r = im.getBoundingClientRect(); if (r.width < 40 || r.height < 40) continue;
    const fit = getComputedStyle(im).objectFit, nr = im.naturalWidth / im.naturalHeight; let cw = r.width, ch = r.height;
    if (fit === 'contain' || fit === 'scale-down') { if (cw / ch > nr) cw = ch * nr; else ch = cw / nr }
    else if (fit === 'cover') { if (cw / ch > nr) ch = cw / nr; else cw = ch * nr }
    const cx = r.left + r.width / 2, cy = r.top + r.height / 2, c = { l: cx - cw / 2, t: cy - ch / 2, r: cx + cw / 2, b: cy + ch / 2 };
    let v = clip(c, { l: 0, t: 0, r: W, b: H }), why = [];
    if (fit === 'cover' && Math.abs(r.width / r.height - nr) / nr > .01) why.push('cover');
    for (let e = im.parentElement; e && e !== document.documentElement; e = e.parentElement) { const s = getComputedStyle(e);
      if (s.overflow !== 'visible' || s.clipPath !== 'none') v = clip(v, e.getBoundingClientRect()); }
    const lost = 1 - Math.max(0, v.r - v.l) * Math.max(0, v.b - v.t) / (cw * ch);
    if (lost > .01) out.push({ kind: '그림 잘림', a: decodeURIComponent((im.src.split('/').pop() || '').split('?')[0]).slice(0, 40), b: `${Math.round(lost * 100)}% 안 보임 ${why.join('·') || '칸 밖'}`, where: 'img' });
  }
  return out }"""


def main():
    ap = argparse.ArgumentParser(description="HTML 시안 배치 점검")
    ap.add_argument("page"); ap.add_argument("--step", type=float, default=.5)
    ap.add_argument("--size", default="1080x1920"); ap.add_argument("--platform", default="common")
    ap.add_argument("--ignore", default="", help="빼고 볼 요소(CSS 선택자, 쉼표로 여러 개)")
    ap.add_argument("--query", default=""); ap.add_argument("--root"); ap.add_argument("--out")
    a = ap.parse_args()
    try:
        sys.stdout.reconfigure(encoding="utf-8"); sys.stderr.reconfigure(encoding="utf-8")
    except Exception:
        pass
    from playwright.sync_api import sync_playwright
    from shoot import draw, open_page, serve
    page = Path(a.page).resolve()
    if not page.exists():
        sys.exit(f"파일이 없습니다: {page}")
    W, H = map(int, a.size.lower().split("x"))
    zones = safezones.zones(W, H, a.platform)
    srv, url = serve(page, a.root)
    hits = {}
    try:
        with sync_playwright() as p:
            b, pg, logs = open_page(p, url, W, H, False, a.query)
            dur = pg.evaluate("() => window.DURATION || 0") or 5
            t = 0.0
            while t < dur - 1e-6:
                draw(pg, t)
                for x in pg.evaluate(JS, [a.ignore, zones]):
                    hits.setdefault((x["kind"], x["a"], x["b"], x["where"]), []).append(round(t, 2))
                t += a.step
            b.close()
    finally:
        srv.shutdown()
    rows = []
    for (kind, aa, bb, where), ts in hits.items():
        span = [ts[0], ts[0]]
        for x in ts[1:] + [1e9]:
            if x - span[1] <= a.step * 1.5:
                span[1] = x; continue
            if kind != "그림 잘림" or span[1] - span[0] >= 1 - 1e-6:   # 그림 잘림은 1초 넘게 이어진 것만(들고 나는 움직임 빼기)
                rows.append((span[0], span[1], kind, aa, bb, where))
            span = [x, x]
    rows.sort()
    L = [f"# 배치 점검 — {page.name}", "",
         f"- {dur:.1f}초를 {a.step:g}초마다 · 화면 {W}x{H} · 가림 영역 {a.platform if zones else '없음(가로)'} · 문제 {len(rows)}건", ""]
    if rows:
        L += ["| 시각 | 무엇 | 내용 | 요소 |", "|---|---|---|---|"]
        for s, e, kind, aa, bb, where in rows:
            tt = f"{s:.2f}" if s == e else f"{s:.2f}~{e:.2f}"
            L.append(f"| {tt}초 | {kind} | «{aa}»" + (f" × «{bb}»" if kind == "겹침" else f" ({bb})") + f" | `{where}` |")
        L += ["", "대표 시각을 정지컷으로 확인: stills-sheet 의 stills.py <장면> <시각들> --guide"]
    else:
        L.append("✓ 겹침 · 화면 밖 · 글 넘침 · 가림 영역 · 그림 잘림 · 글꼴 문제 없음 (그래도 정지컷을 눈으로 한 번 본다)")
    for l in logs:
        L.append(f"- 화면 오류: {l}")
    out = Path(a.out) if a.out else page.with_name(f"qa_{page.stem}.md")
    out.write_text("\n".join(L) + "\n", encoding="utf-8")
    print("\n".join(L[:60])); print(f"→ {out}")
    sys.exit(1 if rows else 0)


if __name__ == "__main__":
    main()
