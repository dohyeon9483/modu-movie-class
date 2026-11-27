// 효과 부품이 함께 쓰는 작은 도구 — fx.js 보다 먼저 불러온다.
// 모든 움직임은 시각 t 하나로 계산한다(같은 t 면 같은 화면). 그래서 정지컷·프레임 단위 렌더가 어긋나지 않는다.
const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
const clamp = (x, a = 0, b = 1) => Math.max(a, Math.min(b, x));
const lin = (t, a, b) => clamp((t - a) / (b - a));                 // a~b 사이 진행도 0~1
const ease = x => 1 - Math.pow(1 - clamp(x), 3);                    // 빠르게 시작해 부드럽게 멈춤
const io = x => { x = clamp(x); return x < .5 ? 4 * x * x * x : 1 - Math.pow(-2 * x + 2, 3) / 2 };   // 처음·끝 부드럽게
const back = x => { x = clamp(x); const c = 1.7; return 1 + (c + 1) * Math.pow(x - 1, 3) + c * Math.pow(x - 1, 2) };   // 살짝 넘쳤다 돌아옴(튕김)
const mix = (a, b, p) => a + (b - a) * p;
const show = (t, a, b, fin = .3, fout = .25) => Math.min(ease(lin(t, a, a + fin)), b == null ? 1 : 1 - lin(t, b - fout, b));
