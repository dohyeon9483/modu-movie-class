// 글자 중심 회사 소개 데이터 — 이 파일만 바꾸면 화면이 바뀐다.
// ※ 아래 회사 이름 · 문구 · 숫자 · 색은 전부 «틀을 보여 주기 위한 예시»다. 실제 회사 정보가 아니다.
//    실제 영상은 facts.md(사실 확인표)에 원문 그대로 적힌 문구 · 숫자만 쓰고, 강조색도 공식 홈페이지에서 확인한 값으로 바꾼다.
//
// 칸 설명
//   bpm    : 박자. 120 이면 한 박 0.5초. 장면 길이(beats)는 박 수(정수)라서 장면 경계가 전부 박 위에 놓인다.
//            나중에 bpm 을 바꾸면 모든 시각이 같이 바뀐다(곡을 쓰면 그 곡의 BPM 으로).
//   bg     : 무채색 바탕 두 가지 [어두운 판, 밝은 판]      accent : 강조색 하나(한 화면에 한 군데만 쓰인다)
//   fonts  : 영문 한 벌 · 한글 한 벌 · 본문 한 벌(Google Fonts 이름). 장면마다 바꾸지 않는다
//   click  : 박 확인용 소리(킥 = 박). false 면 끈다
//   scenes : 장면 표. type 마다 쓰는 칸이 다르다
//     words  { words: [...], accent: 강조할 낱말 번호, beats }     한 박에 한 낱말, 판 색이 뒤집힘
//     grow   { text, sub, beats: 4 }                             글자가 박마다 세로로 자람(«자란다»)
//     notbut { a, mid, b, beats: 4 }                             A 에 줄이 그어지고 → B 가 크게(«A 가 아니라 B»)
//     count  { value, prefix, suffix, label, stopBeat: 3, beats } LED 도트 숫자가 올라가다 박에 멈춤(«수가 많다»)
//     stack  { lines: ['... {강조} ...'], beatsPerLine } 줄이 한 글자씩(¼박) 찍히며 쌓이고 지난 줄은 외곽선(«여러 개가 쌓였다»)
//     spread { text, sub, beats: 4 }                             자간이 박마다 벌어짐(«마음껏 · 자유롭게»)
//     end    { name, slogan, url, light, beats }                 이름 · 슬로건 · 주소만 작게, 조용하게
window.DATA = {
  bpm: 120,
  bg: ['#0a0a0d', '#f3efe6'],
  accent: '#2f6bff',
  fonts: { kr: 'Black Han Sans', en: 'Anton', body: 'Noto Sans KR' },
  click: true,
  scenes: [
    { type: 'words', words: ['우리는', '예시', '회사'], accent: 2, beats: 4 },
    { type: 'grow', text: 'GROW', sub: '[예시] «자란다»는 뜻의 문장', beats: 4 },
    { type: 'notbut', a: '예시 A', mid: '가 아니라', b: '예시 B', beats: 4 },
    { type: 'count', value: 1234, suffix: '', label: '[예시] 숫자 뒤에 붙는 설명', stopBeat: 3, beats: 6 },
    { type: 'stack', lines: ['예시 {12}개', '예시 {34}편', '예시 {56}명'] },   // beats 를 비우면 글자 수로 셈(이 예는 9박)
    { type: 'spread', text: '마음껏', sub: '[예시] 자유롭게', beats: 4 },
    { type: 'end', name: '예시 회사', slogan: '[예시] 한 줄 슬로건', url: 'example.com', beats: 5 },
  ],
};
