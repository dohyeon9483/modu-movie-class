// 박에 «도착»하는 움직임 도우미 — render(t) 방식 HTML 장면에 붙여 쓴다.
// 사용: <script src="beat_motion.js"></script> 를 넣고, beats.json 의 값으로 BeatGrid 를 만든다.
//
//   const G = BeatGrid({ beat_sec: 0.5, first_beat: 0.0 });   // beats.json 의 beat_sec · first_beat
//   window.render = (t) => {
//     const p = G.arrive(t, G.at(8), G.beats(1));   // 8번째 박에 도착, 움직임은 한 박
//     const pop = G.settle(t, G.at(8));             // 도착한 순간 살짝 튐(0 → 0.08 → 0)
//     box.style.transform = `translateX(${(1 - p) * 600}px) scale(${1 + pop})`;
//   };
//
// 지킬 것
//  - 시작이 아니라 도착을 박에 맞춘다(눈은 움직임이 끝나는 순간을 박으로 느낀다).
//  - 움직이는 시간 · 간격은 박의 배수(1 · 1/2 · 1/4 박)로. 1.1초 · 0.75초처럼 격자에서 벗어난 값은 뒤로 갈수록 어긋난다.
//  - 음악이 없는 구간에도 격자는 이어진다. 반 박마다 무언가가 박에 떨어지게.
//  - 모든 함수는 t 만 보고 값을 낸다(앞 프레임에 기대지 않음) → 정지컷과 렌더가 같은 화면.
(function (root) {
  function clamp01(x) { return x < 0 ? 0 : x > 1 ? 1 : x; }

  function BeatGrid(b) {
    const P = b.beat_sec, T0 = b.first_beat || 0, BAR = b.beats_per_bar || 4;
    return {
      P, T0, BAR,
      at(n) { return T0 + n * P; },                 // n번째 박의 시각(0 = 첫 박). 0.5 는 반 박 뒤
      beats(k) { return k * P; },                   // k박의 길이(초)
      index(t) { return (t - T0) / P; },            // t 가 몇 번째 박인가(소수)
      snap(t, div) {                                // 가장 가까운 1/div 박 격자로
        const d = P / (div || 1);
        return T0 + Math.round((t - T0) / d) * d;
      },
      // 0 → 1. 박 직전에 빨라지며(가속) 도착 시각 at 에 정확히 1.
      arrive(t, at, dur, power) {
        const u = clamp01((t - (at - dur)) / dur);
        return Math.pow(u, power || 3);
      },
      // 박에 큰 상태로 나타나 줄어드는 동작(쿵 내려앉기): at 에 1 → dur 동안 0.
      land(t, at, dur) {
        if (t < at) return 0;
        const u = clamp01((t - at) / (dur || P / 2));
        return Math.pow(1 - u, 3);
      },
      // 도착 뒤 살짝 튐: 0 → amp → 0 (len 초). 크기 · 위치에 더한다.
      settle(t, at, amp, len) {
        const L = len || Math.min(0.25, P / 2), A = amp == null ? 0.08 : amp;
        const u = (t - at) / L;
        if (u <= 0 || u >= 1) return 0;
        return A * Math.sin(u * Math.PI) * (1 - u);
      },
      // 박마다 짧게 뛰는 값(배경의 약한 맥박용) — 박 위에서 1, 반 박 동안 0 으로.
      pulse(t, every) {
        const d = P * (every || 1);
        const ph = ((t - T0) % d + d) % d;
        return Math.max(0, 1 - ph / (d / 2));
      },
    };
  }
  root.BeatGrid = BeatGrid;
})(typeof window !== "undefined" ? window : globalThis);
