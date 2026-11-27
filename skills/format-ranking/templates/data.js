// 랭킹 쇼츠 데이터 — 화면에 나오는 글자 · 숫자는 전부 여기에. 이 파일만 바꾸면 다른 편이 된다.
// ※ 아래 항목 · 숫자 · 출처는 전부 «틀을 보여 주기 위한 예시»다. 사실이 아니다.
//    실제 영상은 facts.md(사실 확인표)에서 원문과 대조한 값만 옮긴다(반올림 · 단위 바꾸기 하지 않음).
//
// 칸 설명
//   title    : 위에 고정할 제목         subtitle : 제목 아래 한 줄(조사 시점 · 값의 뜻, 예: «2025년 조사 기준»)
//   question : 0초에 띄울 질문          ending   : 끝에 남길 한 줄(보는 사람에게 묻기)
//   unit     : 단위(값 뒤에 붙음. 앞에 붙이려면 unitBefore: true)     decimals : 소수 자리(비우면 값에서 셈)
//   source   : 출처 한 줄 — 자료를 낸 곳 · 자료 이름 · 조사 시점 · 이용 조건. 처음부터 끝까지 화면 아래에
//   items    : rank(순위) · name(자료 표기 그대로) · value(숫자) · short(선택: 이름이 너무 길 때만 쓸 줄인 이름) · note(선택: 자료에 있는 사실 한 줄)
//   beats    : 박 수(선택). question 4 · normal 2(아래 순위 간격) · top3 3 · first 4(1위 앞 뜸 포함) · end 6
//   ad       : 순위 뒤에 홍보를 붙일 때만(test_data.js 참고). 넣지 않으면 순위 영상으로 끝난다.
window.DATA = {
  bpm: 120,
  title: '[예시] ○○ TOP 10',
  subtitle: '예시 시점 기준 · 예시 값의 뜻',
  question: '[예시] ○○ 1위는 무엇일까요?',
  ending: '여러분 예상은 몇 위였나요?',
  unit: '개',
  source: '출처: (예시) 자료를 낸 곳, 「자료 이름」(조사 시점) · 이용 조건 — 실제 자료로 바꿀 것',
  items: [
    { rank: 1, name: '예시 항목 A', value: 50 },
    { rank: 2, name: '예시 항목 B', value: 30, note: '예시: 자료에 있는 사실 한 줄만' },
    { rank: 3, name: '예시 항목 C', value: 28 },
    { rank: 4, name: '예시 항목 D', value: 20 },
    { rank: 5, name: '예시 항목 E', value: 15 },
    { rank: 6, name: '예시 항목 F', value: 12 },
    { rank: 7, name: '예시 항목 G', value: 10 },
    { rank: 8, name: '예시 항목 H', value: 8 },
    { rank: 9, name: '예시 항목 I', value: 6 },
    { rank: 10, name: '예시 항목 J', value: 3 },
  ],
};
