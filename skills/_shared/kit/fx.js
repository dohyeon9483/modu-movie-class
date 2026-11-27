// 쇼츠 효과 부품 36가지(세로 1080×1920). 쇼츠·릴스에서 자주 보이는 편집 효과를 HTML/CSS 로 다시 만든 것.
// FX[이름] = {html(p, bg) → 마크업, tick(el, u, d, p)} — u = 부품 안 시각(0부터), d = 길이. p 의 at 값도 부품 안 시각.
// 결정적이어야 한다(렌더는 프레임마다 다시 그림) — 무작위는 rnd(i,k) 로만.
const FXK = s => String(s).replace(/\*(.+?)\*/g, '<em>$1</em>').replace(/\n/g, '<br>');
const rnd = (i, k) => { const x = Math.sin(i * 12.9898 + k * 78.233) * 43758.5453; return x - Math.floor(x) };
const pop = (el, u, at, from = 1.5) => { const q = lin(u, at, at + .28); el.style.opacity = q > 0 ? 1 : 0; el.style.transform = `scale(${q > 0 ? from - (from - 1) * back(q) : from})` };
const BGI = bg => bg ? `<div class="bgimg" style="background-image:url(${bg})"></div>` : '';
const FX = {
  // 1 키워드 팝 자막: lines=[{at,text}] — 평소 작게, *핵심어* 만 크게 튀어나옴
  kw_pop: { html: (p, bg) => BGI(bg) + '<div class="scrim" style="background:linear-gradient(rgba(0,0,0,.15) 35%,rgba(0,0,0,.82) 62%,rgba(0,0,0,.82) 75%,rgba(0,0,0,.3))"></div>' + p.lines.map(l => `<div class="cap">${FXK(l.text)}</div>`).join(''),
    tick(el, u, d, p) { el.querySelectorAll('.cap').forEach((c, i) => { const a = p.lines[i].at, b = p.lines[i + 1] ? p.lines[i + 1].at : d;
      c.style.opacity = u >= a && u < b ? 1 : 0; c.querySelectorAll('em').forEach(e => { const q = lin(u, a + .1, a + .4); e.style.transform = `scale(${q > 0 ? .4 + .6 * back(q) : .4})` }) }) } },
  // 2 디자인 자막: top 작은 윗줄 + main 큰 줄(*핵심어*) + 밑줄
  design_cap: { html: (p, bg) => BGI(bg) + '<div class="scrim" style="background:linear-gradient(transparent 45%,rgba(0,0,0,.6))"></div>' + `<div class="box"><div class="top">${FXK(p.top)}</div><div class="main">${FXK(p.main)}<i class="ul"></i></div></div>`,
    tick(el, u) { const t = el.querySelector('.top'), m = el.querySelector('.main'); const a = ease(lin(u, 0, .3)), b = lin(u, .25, .55);
      t.style.opacity = a; t.style.transform = `translateY(${(1 - a) * 20}px)`; m.style.opacity = b > 0 ? 1 : 0; m.style.transform = `scale(${b > 0 ? 1.25 - .25 * back(b) : 1.25})`;
      el.querySelector('.ul').style.width = '100%'; el.querySelector('.ul').style.transform = `scaleX(${io(lin(u, .7, 1.1))})` } },
  // 3 머리 위 제목: small + words(차례로 바뀌는 큰 한 단어)
  giant_head: { html: p => `<div class="sm">${FXK(p.small)}</div>` + p.words.map(w => `<div class="big"${p.size ? ` style="font-size:${p.size}px"` : ''}>${FXK(w)}</div>`).join(''),
    tick(el, u, d, p) { const n = p.words.length, s = d / n; el.querySelectorAll('.big').forEach((b, i) => { if (u < i * s || u >= (i + 1) * s) { b.style.opacity = 0; return } pop(b, u, i * s, 1.35) }) } },
  // 4 키네틱 타이포: words — 한 줄에 하나씩 쾅
  kinetic: { html: p => p.words.map((w, i) => `<div class="w ${i % 2 ? 'a' : ''}" style="top:${560 + i * 170}px">${FXK(w)}</div>`).join(''),
    tick(el, u, d, p) { const s = Math.min(.5, (d - .8) / p.words.length); el.querySelectorAll('.w').forEach((w, i) => pop(w, u, .1 + i * s, 1.8)) } },
  // 5 텍스트 스크램블: text — 왼쪽부터 제자리로
  scramble: { html: p => `<div class="t"></div>`,
    tick(el, u, d, p) { const G = '아가나다라마바사자차카타파하ABCDEFGHJKLMNPQRSTUVWXYZ0123456789#%&*'; const T = [...p.text], k = Math.floor(u * 24);
      el.querySelector('.t').innerHTML = T.map((ch, i) => { const done = u > .2 + i * (1.1 / T.length); return done || ch === ' ' ? ch : `<i>${G[Math.floor(rnd(i, k) * G.length)]}</i>` }).join('') } },
  // 6 매치 컷: word 고정, pairs=[[앞,뒤]…] 가 일정 간격으로 툭툭
  match_cut: { html: p => `<div class="row"><span class="l"></span><b>${FXK(p.word)}</b><span class="r"></span></div>`,
    tick(el, u, d, p) { const i = Math.min(p.pairs.length - 1, Math.floor(u / (d / p.pairs.length))); el.querySelector('.l').textContent = p.pairs[i][0]; el.querySelector('.r').textContent = p.pairs[i][1] } },
  // 7 숫자 카운트업: from,to,unit,label,dec
  count_up: { html: p => `<div class="n"><span></span><small>${p.unit || ''}</small></div><div class="lab">${FXK(p.label)}</div>`,
    tick(el, u, d, p) { const q = ease(lin(u, .15, Math.min(d - .6, 1.6))), v = p.from + (p.to - p.from) * q;
      el.querySelector('.n span').textContent = v.toLocaleString('ko-KR', { maximumFractionDigits: p.dec || 0, minimumFractionDigits: p.dec || 0 });
      const lk = lin(u, Math.min(d - .6, 1.6), Math.min(d - .6, 1.6) + .25); el.querySelector('.n').style.transform = `scale(${1 + .08 * Math.sin(Math.PI * lk)})`;
      el.querySelector('.lab').style.opacity = ease(lin(u, .3, .6)) } },
  // 8 증거 칩: chips=['116.1만',…] 차례로
  stat_chips: { html: p => `<div class="ctr h" style="top:520px">${FXK(p.title || '')}</div><div class="grid">${p.chips.map(c => `<div class="pn"><i>▶</i>${c}</div>`).join('')}</div>`,
    tick(el, u) { el.querySelectorAll('.grid div').forEach((c, i) => pop(c, u, .3 + i * .12, 1.4)) } },
  // 9 큰 숫자: num, unit, label
  big_number: { html: p => `<div class="n">${p.num}<small>${p.unit || ''}</small></div><div class="lab">${FXK(p.label)}</div>`,
    tick(el, u) { pop(el.querySelector('.n'), u, .05, 1.6); const q = ease(lin(u, .4, .7)); const l = el.querySelector('.lab'); l.style.opacity = q; l.style.transform = `translateY(${(1 - q) * 24}px)` } },
  // 10 테이프 메모: text(*형광*), rot
  tape_note: { html: (p, bg) => BGI(bg) + '<div class="scrim" style="background:rgba(0,0,0,.25)"></div>' + `<div class="note"><i class="tape"></i>${FXK(p.text)}</div>`,
    tick(el, u, d, p) { const n = el.querySelector('.note'), q = lin(u, .05, .35); n.style.opacity = q > 0 ? 1 : 0;
      n.style.transform = `rotate(${p.rot ?? -4}deg) scale(${q > 0 ? 1.3 - .3 * back(q) : 1.3})`; n.style.setProperty('--hl', `${100 * io(lin(u, .55, 1.0))}%`) } },
  // 11 도장: small, text
  stamp: { html: (p, bg) => BGI(bg) + '<div class="scrim" style="background:rgba(0,0,0,.35)"></div>' + `<div class="s">${p.small ? `<small>${FXK(p.small)}</small>` : ''}${FXK(p.text)}</div>`,
    tick(el, u) { const s = el.querySelector('.s'), q = lin(u, .1, .32); s.style.opacity = q > 0 ? 1 : 0; s.style.transform = `translateX(-50%) rotate(-6deg) scale(${q > 0 ? 1.9 - .9 * ease(q) : 1.9})` } },
  // 12 사진 스티커: 배경 사진의 여러 곳을 잘라 기울여 붙임 — pos=[[x%,y%,left,top,rot]…]
  photo_stickers: { html: (p, bg) => `<div class="ctr h" style="top:300px">${FXK(p.title || '')}</div>` + p.pos.map(q => `<div class="ph" style="left:${q[2]}px;top:${q[3]}px;background-image:url(${bg});background-size:420%;background-position:${q[0]}% ${q[1]}%"></div>`).join(''),
    tick(el, u, d, p) { el.querySelectorAll('.ph').forEach((ph, i) => { const q = lin(u, .2 + i * .3, .5 + i * .3); ph.style.opacity = q > 0 ? 1 : 0;
      ph.style.transform = `rotate(${p.pos[i][4]}deg) scale(${q > 0 ? .3 + .7 * back(q) : .3})` }) } },
  // 13 토글: rows=[{text,at}]
  toggles: { html: p => `<div class="ctr h" style="top:500px">${FXK(p.title || '')}</div><div class="card pn">${p.rows.map(r => `<div class="r"><span>${FXK(r.text)}</span><span class="sw"><i></i></span></div>`).join('')}</div>`,
    tick(el, u, d, p) { el.querySelectorAll('.r').forEach((r, i) => { const q = io(lin(u, p.rows[i].at, p.rows[i].at + .25)), sw = r.querySelector('.sw');
      sw.style.background = q > .5 ? 'var(--k-acc)' : 'rgba(120,120,128,.32)'; sw.querySelector('i').style.transform = `translateX(${50 * q}px)` }) } },
  // 14 쌓이는 목록: title, items, (지금 항목은 가운데 카드로)
  stack_list: { html: p => `<div class="ttl h">${FXK(p.title)}</div><div class="list">${p.items.map((x, i) => `<div><b>${i + 1}.</b><span>${x}</span></div>`).join('')}</div><div class="cur pn"></div>`,
    tick(el, u, d, p) { const s = (d - .3) / p.items.length, k = Math.min(p.items.length - 1, Math.floor(Math.max(0, u - .3) / s));
      el.querySelectorAll('.list div').forEach((x, i) => { x.style.opacity = i <= k ? 1 : 0; x.classList.toggle('on', i === k) });
      const c = el.querySelector('.cur'); c.textContent = p.items[k]; pop(c, u, .3 + k * s, 1.15) } },
  // 15 사다리: levels(위→아래), answers(아래부터 채움), q
  ladder: { html: p => p.levels.map((l, i) => `<div class="lv" style="top:${820 + i * 120}px">${l}</div>`).join('') + p.answers.map((a, i) => `<div class="ans pn" style="top:${820 + (p.levels.length - 1 - i) * 120}px">${a}</div>`).join('') + `<div class="q pn">${FXK(p.q)}</div>`,
    tick(el, u, d, p) { const n = p.answers.length, s = (d - .4) / n, L = p.levels.length;
      const got = u < .5 ? 0 : Math.min(n, Math.floor((u - .5) / s) + 1);           // 맞힌 개수 — 아래 칸부터 켜진다
      el.querySelectorAll('.lv').forEach((l, i) => l.classList.toggle('on', L - 1 - i === got - 1));
      el.querySelectorAll('.ans').forEach((a, i) => { const q = ease(lin(u, .3 + i * s + .2, .3 + i * s + .45)); a.style.opacity = q; a.style.transform = `translateX(${(1 - q) * -30}px)` }) } },
  // 16 단계 점 + 마스코트: title, labels
  step_dots: { html: p => `<div class="ttl h">${FXK(p.title)}</div><div class="bar"><i></i></div><div class="dots">${p.labels.map(l => `<div class="d"><i></i>${l}</div>`).join('')}</div><div class="m"></div>`,
    tick(el, u, d, p) { const n = p.labels.length, s = (d - .4) / n, f = Math.max(0, u - .2) / s, k = Math.min(n - 1, Math.floor(f));
      el.querySelectorAll('.d').forEach((x, i) => x.classList.toggle('on', i <= k)); el.querySelector('.bar i').style.transform = `scaleX(${Math.min(1, k / (n - 1))})`;
      const x0 = 90 + 48, step = (1080 - 220 - 96) / (n - 1), hop = Math.abs(Math.sin(Math.PI * (f - k))); const m = el.querySelector('.m');
      m.style.left = (x0 + step * Math.min(n - 1, f)) + 'px'; m.style.transform = `translateY(${-60 * hop}px)` } },
  // 17 흐린 배경 + 말풍선: bubbles=[{me,text,at}]
  blur_bubbles: { html: (p, bg) => BGI(bg) + `<div class="stack">${p.bubbles.map(b => `<div class="bub ${b.me ? 'me' : 'ai'}">${FXK(b.text)}</div>`).join('')}</div>`,
    tick(el, u, d, p) { el.querySelectorAll('.bub').forEach((b, i) => { const q = lin(u, p.bubbles[i].at, p.bubbles[i].at + .3); b.style.display = q > 0 ? '' : 'none'; b.style.transform = `scale(${.6 + .4 * back(q)})`; b.style.transformOrigin = p.bubbles[i].me ? '100% 100%' : '0 100%' }) } },
  // 18 흐림 → 선명: title
  focus_pull: { html: (p, bg) => `<div class="frame">${BGI(bg)}</div><div class="ttl h">${FXK(p.title)}</div>`,
    tick(el, u) { const q = io(lin(u, 0, .9)); const g = el.querySelector('.bgimg'); g.style.filter = `blur(${28 * (1 - q)}px)`; g.style.transform = `scale(${1.12 - .12 * q})`;
      el.querySelector('.ttl').style.opacity = ease(lin(u, .7, 1.0)) } },
  // 19 펀치인: at, z, title
  punch_in: { html: (p, bg) => `<div class="frame">${BGI(bg)}</div><div class="ttl h">${FXK(p.title)}</div>`,
    tick(el, u, d, p) { const z = u >= p.at ? (p.z || 1.35) : 1; el.querySelector('.bgimg').style.transform = `scale(${z + .01 * u})`; el.querySelector('.ttl').style.opacity = u >= p.at ? 1 : 0 } },
  // 20 가린 카드: title
  lock_card: { html: p => `<div class="card pn">${[90, 70, 85, 60, 78].map(w => `<div class="ln" style="width:${w}%"></div>`).join('')}<div class="lock">🔒</div></div><div class="ttl h">${FXK(p.title)}</div>`,
    tick(el, u) { pop(el.querySelector('.lock'), u, .4, 1.8); el.querySelector('.ttl').style.opacity = ease(lin(u, .8, 1.1)) } },
  // 21 좌우 비교: left{tag,text}, right{tag,small,main}
  ab_compare: { html: (p, bg) => `<div class="tag" style="left:20px"><span>${p.left.tag}</span></div><div class="tag good" style="left:540px"><span>${p.right.tag}</span></div>
      <div class="half" style="left:20px">${BGI(bg)}<div class="plain">${p.left.text}</div></div><div class="half" style="left:540px">${BGI(bg)}<div class="fancy"><small>${FXK(p.right.small)}</small><b>${FXK(p.right.main)}</b></div></div>`,
    tick(el, u) { const f = el.querySelector('.fancy b'), q = lin(u, .9, 1.15); f.style.transform = `scale(${q > 0 ? 1.3 - .3 * back(q) : 1.3})`; f.style.opacity = q > 0 ? 1 : 0 } },
  // 22 글리치: text — 짧은 터짐 두 번
  glitch: { html: p => ['r', 'c', 'k'].map(k => `<div class="w ${k}">${FXK(p.text)}</div>`).join(''),
    tick(el, u, d) { const on = (u > .2 && u < .55) || (u > d * .6 && u < d * .6 + .25), k = Math.floor(u * 30);
      el.querySelectorAll('.w').forEach((w, i) => { if (!on) { w.style.transform = 'none'; w.style.clipPath = 'none'; w.style.opacity = i < 2 ? 0 : 1; return }
        const y0 = rnd(i, k) * 70, h = 8 + rnd(k, i) * 20; w.style.opacity = 1;
        w.style.transform = `translateX(${(rnd(i + 3, k) - .5) * (i < 2 ? 46 : 24)}px)`; w.style.clipPath = i < 2 ? `inset(${y0}% 0 ${Math.max(0, 100 - y0 - h)}% 0)` : 'none' }) } },
  // 23 점 글자 밀기: text, sub
  pixel_push: { html: p => `<div class="t">${p.text}</div><div class="sub2 sub">${FXK(p.sub || '')}</div>`,
    tick(el, u, d) { const t = el.querySelector('.t'); const w = t.scrollWidth || 1200; t.style.left = (1080 - (1080 + w) * io(lin(u, 0, d))) + 'px'; el.querySelector('.sub2').style.opacity = ease(lin(u, .5, .8)) } },
  // 24 끝 안내 카드: kick, text, typed, btn
  end_card: { html: p => `<div class="card pn"><div class="k">${FXK(p.kick)}</div><div class="t">${FXK(p.text)}</div><div class="inp"><span class="ty"></span><i class="caret"></i><b>${p.btn}</b></div></div>`,
    tick(el, u, d, p) { const q = ease(lin(u, 0, .35)), c = el.querySelector('.card'); c.style.opacity = q; c.style.transform = `translateY(${(1 - q) * 40}px)`;
      const n = Math.floor(clamp((u - .5) / 1.0) * [...p.typed].length); el.querySelector('.ty').textContent = [...p.typed].slice(0, n).join('');
      el.querySelector('.caret').style.opacity = Math.floor(u * 2.5) % 2 ? 0 : 1 } },
};
const FXC = { kw_pop: 'kw', design_cap: 'dc', giant_head: 'gh', kinetic: 'kn', scramble: 'sc', match_cut: 'mc', count_up: 'cu', stat_chips: 'ch', big_number: 'bn', tape_note: 'tn', stamp: 'st', photo_stickers: 'ps', toggles: 'tg', stack_list: 'sl', ladder: 'ld', step_dots: 'sd', blur_bubbles: 'bb', focus_pull: 'fp', punch_in: 'pi', lock_card: 'lk', ab_compare: 'ab', glitch: 'gl', pixel_push: 'px', end_card: 'ec' };

// ── 25~36: 화면 녹화·도식·비교용 부품
// 화면 띠(BAND) = 16:9 녹화 화면을 1000×562 카드로(화면 위쪽 y400 자리). 좌표는 원본 화면 픽셀(1920×1080) → BS = 1000/1920.
const BS = 1000 / 1920;
const BAND = (img, inner = '') => `<div class="band"><div class="bgimg" style="background-image:url(${img});background-size:100% 100%"></div>${inner}</div>`;
Object.assign(FX, {
  // 25 다시 그리기: 녹화 화면은 그대로, 같은 내용을 화면 아래 판에 한국어로
  redraw: { html: (p, bg, I) => BAND(I[p.img] || bg) + `<div class="rdl">${p.cap || '녹화 화면'}</div><div class="rd pn"><div class="k">${FXK(p.kick || '다시 그림')}</div><div class="t">${FXK(p.title)}</div><div class="r"></div>${p.rows.map(r => `<div class="row"><b>${r.k}</b><span>${FXK(r.v)}</span></div>`).join('')}</div>`,
    tick(el, u, d, p) {   // 녹화 화면은 줄이지 않는다 — 화면은 제자리, 다시 그린 판이 화면 아래에 붙는다
      el.querySelector('.rdl').style.opacity = 0;
      const rd = el.querySelector('.rd'), q = ease(lin(u, .6, 1.0)); rd.style.opacity = q; rd.style.transform = `translateY(${(1 - q) * 60}px)`;
      el.querySelector('.r').style.transform = `scaleX(${ease(lin(u, .9, 1.3))})`;
      el.querySelectorAll('.row').forEach((w, i) => { const r = p.rows[i], e = ease(lin(u, r.at, r.at + .3)); w.style.opacity = e; w.style.transform = `translateX(${(1 - e) * -30}px)`;
        w.classList.toggle('on', !!r.on && u >= r.on[0] && u < r.on[1]) }) } },
  // 26 명령·프롬프트 타자: 입력창에 한 글자씩 → 보내기 → AI 한 줄
  prompt_type: { html: p => `<div class="ctr h" style="top:420px">${FXK(p.title || '')}</div><div class="pt pn"><div class="in"><span class="ty"></span><i class="caret"></i></div><b class="go">↑</b></div><div class="ai pn"><i></i>${FXK(p.reply || '')}</div>`,
    tick(el, u, d, p) { const T = [...p.text], te = Math.min(d - 1.2, .3 + T.length * .07), n = Math.floor(clamp((u - .3) / (te - .3)) * T.length);
      el.querySelector('.ty').textContent = T.slice(0, n).join(''); el.querySelector('.caret').style.opacity = u < te && Math.floor(u * 3) % 2 ? 0 : 1;
      const g = el.querySelector('.go'); g.style.transform = `scale(${1 + .25 * Math.sin(Math.PI * lin(u, te, te + .25))})`; g.classList.toggle('on', u >= te);
      const a = el.querySelector('.ai'), q = ease(lin(u, te + .35, te + .7)); a.style.opacity = q; a.style.transform = `translateY(${(1 - q) * 30}px)` } },
  // 27 클릭 물결: x,y(원본 픽셀), at, label
  click: { html: (p, bg, I) => BAND(I[p.img] || bg, `<i class="cur" style="left:${p.x * BS}px;top:${p.y * BS}px"></i><i class="rp" style="left:${p.x * BS}px;top:${p.y * BS}px"></i><i class="rp" style="left:${p.x * BS}px;top:${p.y * BS}px"></i>`) + `<div class="clab"><span class="chip0">${FXK(p.label)}</span></div>`,
    tick(el, u, d, p) { el.querySelectorAll('.rp').forEach((r, i) => { const q = lin(u, p.at + i * .15, p.at + i * .15 + .6); r.style.opacity = q > 0 && q < 1 ? 1 - q : 0; r.style.transform = `translate(-50%,-50%) scale(${.3 + 2.2 * q})` });
      el.querySelector('.cur').style.transform = `scale(${u >= p.at && u < p.at + .15 ? .85 : 1})`; const c = el.querySelector('.clab'), e = ease(lin(u, p.at + .2, p.at + .5)); c.style.opacity = e; c.style.transform = `translateY(${(1 - e) * 20}px)` } },
  // 28 화면 표시: marks=[{kind:'ul'|'hl'|'ci'|'no', x,y,w,h, at, n}]
  marks: { html: (p, bg, I) => BAND(I[p.img] || bg, `<svg class="mk" viewBox="0 0 1000 562.5">${p.marks.filter(m => m.kind !== 'no').map(m => m.kind === 'ci' ? `<ellipse cx="${(m.x + m.w / 2) * BS}" cy="${(m.y + m.h / 2) * BS}" rx="${m.w * BS / 2 + 14}" ry="${m.h * BS / 2 + 12}" pathLength="1"/>` : m.kind === 'ul' ? `<path d="M${m.x * BS} ${(m.y + m.h) * BS + 6} L${(m.x + m.w) * BS} ${(m.y + m.h) * BS + 4}" pathLength="1"/>` : `<rect class="hl" x="${m.x * BS}" y="${m.y * BS}" width="${m.w * BS}" height="${m.h * BS}"/>`).join('')}</svg>${p.marks.filter(m => m.kind === 'no').map(m => `<b class="no" style="left:${m.x * BS}px;top:${m.y * BS}px">${m.n}</b>`).join('')}`) + `<div class="ctr h" style="top:1050px">${FXK(p.title || '')}</div>`,
    tick(el, u, d, p) { const ms = p.marks.filter(m => m.kind !== 'no'); el.querySelectorAll('.mk>*').forEach((e, i) => { const q = io(lin(u, ms[i].at, ms[i].at + .45));
        if (e.classList.contains('hl')) e.style.transform = `scaleX(${q})`; else e.style.strokeDashoffset = 1 - q });
      const ns = p.marks.filter(m => m.kind === 'no'); el.querySelectorAll('.no').forEach((e, i) => pop(e, u, ns[i].at, 1.8)) } },
  // 29 단축키 칩: keys=['Ctrl','S'], label
  keys: { html: p => `<div class="kc">${p.keys.map((k, i) => (i ? '<span class="pl">+</span>' : '') + `<kbd>${k}</kbd>`).join('')}</div><div class="ctr sub" style="top:1060px">${FXK(p.label || '')}</div>`,
    tick(el, u) { el.querySelectorAll('kbd').forEach((k, i) => { const a = .2 + i * .25, q = lin(u, a, a + .25); k.style.opacity = q > 0 ? 1 : 0; k.style.transform = `translateY(${q > 0 && q < .5 ? 10 : 0}px) scale(${q > 0 ? 1.4 - .4 * back(q) : 1.4})` }) } },
  // 30 전후 비교 와이프 + 결론 도장: before/after 사진 이름, 이름표 lt/rt, 도장
  wipe: { html: (p, bg, I) => `<div class="band"><div class="bgimg" style="background-image:url(${I[p.before]});background-size:100% 100%"></div><div class="bgimg aft" style="background-image:url(${I[p.after]});background-size:100% 100%"></div><i class="hd"></i></div><div class="wl l"><b>${p.lt}</b></div><div class="wl r"><b>${p.rt}</b></div><div class="s2">${p.small ? `<small>${FXK(p.small)}</small>` : ''}${FXK(p.stamp)}</div>`,
    tick(el, u, d) { const x = 1 - io(lin(u, .5, 1.4)) * .5 - io(lin(u, 1.6, 2.2)) * .5 + io(lin(u, 2.3, 2.7)) * .5; el.querySelector('.aft').style.clipPath = `inset(0 0 0 ${x * 100}%)`; el.querySelector('.hd').style.left = (x * 1000) + 'px';
      const s = el.querySelector('.s2'), q = lin(u, d - 1.0, d - .75); s.style.opacity = q > 0 ? 1 : 0; s.style.transform = `translateX(-50%) rotate(-6deg) scale(${q > 0 ? 1.8 - .8 * ease(q) : 1.8})` } },
  // 31 문장 바꾸기: a(틀린 말) 취소선 → b
  swap: { html: p => `<div class="ctr sub" style="top:560px">${FXK(p.kick || '')}</div><div class="sa"><span>${FXK(p.a)}</span><i></i></div><div class="sbb">${FXK(p.b)}</div>`,
    tick(el, u, d, p) { const st = p.st ?? .9, bt = p.bt ?? 1.5;   // st = 취소선 시각, bt = 바뀐 문장 시각(부품 안 시각 — 말에 맞출 때)
      el.querySelector('.sa').style.opacity = ease(lin(u, .1, .4)); el.querySelector('.sa i').style.transform = `scaleX(${io(lin(u, st, st + .4))})`;
      const b = el.querySelector('.sbb'), q = lin(u, bt, bt + .3); b.style.opacity = q > 0 ? 1 : 0; b.style.transform = `scale(${q > 0 ? 1.4 - .4 * back(q) : 1.4})` } },
  // 32 ✕ 판서 · 손글씨 화살표: x=[x,y,w,h](✕ 자리), arrow=[x0,y0,dx,dy], note
  scribble: { html: (p, bg, I) => BAND(I[p.img] || bg, `<svg class="sx" viewBox="0 0 1000 562.5"><path class="x1" d="M${p.x[0] * BS} ${p.x[1] * BS} l${p.x[2] * BS} ${p.x[3] * BS}" pathLength="1"/><path class="x2" d="M${(p.x[0] + p.x[2]) * BS} ${p.x[1] * BS} l${-p.x[2] * BS} ${p.x[3] * BS}" pathLength="1"/><path class="ar" d="M${p.arrow[0] * BS} ${p.arrow[1] * BS} q 60 -90 ${p.arrow[2] * BS} ${p.arrow[3] * BS}" pathLength="1"/></svg>`) + `<div class="hn">${FXK(p.note)}</div>`,
    tick(el, u) { [['.x1', .3], ['.x2', .55], ['.ar', 1.3]].forEach(([s, a]) => el.querySelector(s).style.strokeDashoffset = 1 - io(lin(u, a, a + .35)));
      const n = el.querySelector('.hn'), q = ease(lin(u, 1.5, 1.8)); n.style.opacity = q; n.style.transform = `rotate(-4deg) translateY(${(1 - q) * 20}px)` } },
  // 33 확인 문제: q, opts, ans(번호) — 생각할 시간 막대가 줄고 정답만 남음
  quiz: { html: p => `<div class="qq pn">${FXK(p.q)}</div><div class="tb"><i></i></div>${p.opts.map((o, i) => `<div class="qo pn" style="top:${880 + i * 130}px"><b>${i + 1}</b>${FXK(o)}</div>`).join('')}`,
    tick(el, u, d, p) { const te = d - 1.0; el.querySelector('.tb i').style.transform = `scaleX(${1 - lin(u, .5, te)})`;
      el.querySelectorAll('.qo').forEach((o, i) => { const q = ease(lin(u, .2 + i * .12, .45 + i * .12)); o.style.opacity = u >= te && i !== p.ans - 1 ? .35 : q; o.classList.toggle('ok', u >= te && i === p.ans - 1) }) } },
  // 34 막대 그래프 + 출처 줄: bars=[{name,v}], unit, src(출처 또는 "예시"), best('max'|'min' — 강조할 막대)
  bars: { html: p => `<div class="ctr h" style="top:420px">${FXK(p.title)}</div><div class="bc">${p.bars.map(b => `<div class="bw"><span class="bn2">${b.name}</span><div class="bt"><i></i></div><span class="bv">0</span></div>`).join('')}</div><div class="src2">${p.src}</div>`,
    tick(el, u, d, p) { const mx = Math.max(...p.bars.map(b => b.v)), best = p.best === 'min' ? Math.min(...p.bars.map(b => b.v)) : mx; el.querySelectorAll('.bw').forEach((w, i) => { const q = ease(lin(u, .3 + i * .25, .9 + i * .25)), b = p.bars[i];
      w.querySelector('.bt i').style.width = (q * 100 * b.v / mx) + '%'; w.querySelector('.bv').textContent = Math.round(b.v * q) + (p.unit || ''); w.classList.toggle('top', b.v === best && q >= 1) }) } },   // best:'min' 이면 작은 값이 좋은 것(걸린 시간 등)
  // 35 스케치노트 도식: nodes=[{t,at}] 위→아래 흐름, 손그림 상자 + 화살표
  sketch: { html: p => `<div class="ctr h" style="top:400px">${FXK(p.title)}</div><svg class="sk" viewBox="0 0 1000 900">${p.nodes.map((n, i) => `<path class="bx" d="M290 ${40 + i * 280} q-6 -4 430 -6 q8 4 8 170 q-4 6 -432 4 q-8 -4 -6 -168" pathLength="1"/>${i ? `<path class="aw" d="M505 ${-62 + i * 280} q8 40 -2 92 m-22 -26 l22 26 l20 -28" pathLength="1"/>` : ''}`).join('')}</svg>${p.nodes.map((n, i) => `<div class="skt" style="top:${655 + i * 280}px">${FXK(n.t)}</div>`).join('')}`,
    tick(el, u, d, p) { el.querySelectorAll('.bx').forEach((b, i) => b.style.strokeDashoffset = 1 - io(lin(u, p.nodes[i].at, p.nodes[i].at + .5)));
      el.querySelectorAll('.aw').forEach((a, i) => a.style.strokeDashoffset = 1 - io(lin(u, p.nodes[i + 1].at - .3, p.nodes[i + 1].at)));
      el.querySelectorAll('.skt').forEach((t, i) => t.style.opacity = ease(lin(u, p.nodes[i].at + .3, p.nodes[i].at + .6))) } },
  // 36 결과 갤러리: tiles=[이미지 이름…], title
  bento: { html: (p, bg, I) => `<div class="ctr h" style="top:330px">${FXK(p.title)}</div><div class="bg3">${p.tiles.map((k, i) => `<div class="tl t${i}" style="background-image:url(${I[k] || bg})"></div>`).join('')}</div>`,
    tick(el, u) { el.querySelectorAll('.tl').forEach((t, i) => pop(t, u, .2 + i * .15, .7)) } },
});
Object.assign(FXC, { redraw: 'rw', prompt_type: 'pt', click: 'ck', marks: 'mk', keys: 'ky', wipe: 'wp', swap: 'sw', scribble: 'sx', quiz: 'qz', bars: 'br', sketch: 'sk', bento: 'bt' });
function fxMount(root, list, bg, imgs) { root.innerHTML = list.map(it => `<div class="fx fx-${FXC[it.fx]}">${FX[it.fx].html(it.p, bg, imgs || {})}</div>`).join('') }
function fxTick(root, list, t) { root.querySelectorAll(':scope>.fx').forEach((el, i) => { const it = list[i], on = t >= it.a && t < it.b; el.style.opacity = on ? 1 : 0; if (on) FX[it.fx].tick(el, t - it.a, it.b - it.a, it.p) }) }
