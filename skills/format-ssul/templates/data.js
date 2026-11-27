// 썰 쇼츠 데이터 — 이 파일만 바꾸면 화면이 바뀐다.
// ※ 아래 내용은 전부 «틀을 보여 주기 위한 예시»다. 사실이 아니다. 실제 영상은 facts.md(사실 확인표)에 있는 것만 쓴다.
//
// phrases(구절) 칸
//   step  : 공감 / 왜? / 근거 / 결론 — 화면에는 안 나오고 재생기 아래 줄에만 보인다(대본 점검용)
//   who   : 'me'(나 = 흰 글자) 또는 'helper'(조력자 = 색 말풍선 + 이름표)
//   text  : 자막 한 구절. {중괄호} 안은 강조색. 한 구절에 사실 하나, 8~14자 안팎
//   sec   : 구절 길이(초). 비우면 1초에 syllablesPerSec 음절로 세고 박의 배수로 올림
//   show  : 가운데 증거물. 'same' 이거나 비우면 앞 구절의 물건을 그대로 둔다(같은 물건을 다시 쓰면 이야기가 이어져 보인다)
//           type: doc(문서) · chat(메시지) · calendar(달력) · number(큰 숫자) · tip(번호 팁) · word(큰 낱말, 어두운 판)
//   at    : 증거물에서 일이 일어나는(도착하는) 시각, 구절 안 초. 기본 0.5(= 한 박)
//   stamp : 도장 글자(대본에 있는 말만). stampAt: 찍히는 시각(기본 1.0)
//   chip  : 자막 아래 작은 근거 한 줄(출처 · 줄인 조건). facts.md 에 있는 것만
window.DATA = {
  bpm: 120,                       // 박자. 120 이면 한 박 0.5초 — 구절 길이와 동작 시각이 이 격자 위에 놓인다
  syllablesPerSec: 8.5,           // 낭독 없이 자막만이면 8.5, 읽기 빠듯하면 7 쯤으로
  holdEnd: 1.0,                   // 마지막 구절 뒤에 머무는 시간(초) — 끝이 잘려 보이지 않게
  title: ['[예시] 제목 첫 줄', '○○하면 안 되는 이유'],
  helper: { name: '조력자(예시)', color: '#ffb020', emColor: '#b3001b' },
  colors: { title2: '#ff8a1f', em: '#ffe04a' },   // 비우면 기본값. 강조색은 한두 가지만
  phrases: [
    { step: '공감', who: 'me', text: '{예시 안내문} 그냥 넘기면 안 되는 이유',
      show: { type: 'doc', title: '예시 안내문', lines: ['예시 항목 하나', '예시 항목 둘', '예시 항목 셋'], mark: 1, markType: 'highlight' } },
    { step: '공감', who: 'me', text: '연말에 {예시 명세서} 열었는데',
      show: { type: 'doc', title: '예시 명세서', lines: ['예시 칸 A', '예시 칸 B', '예시 칸 C'], mark: 2, markType: 'circle' } },
    { step: '왜?', who: 'me', text: '예시 수당이 {0원}인 거임',
      show: { type: 'number', label: '예시 수당', value: '0원' } },
    { step: '왜?', who: 'helper', text: '너 {예시 날짜}에 온 안내 봤어?',
      show: { type: 'calendar', title: '예시 달', first: 3, days: 30, marks: [7] }, chip: '근거 칩 자리 — 출처 · 줄인 조건 한 줄(예시)' },
    { step: '왜?', who: 'me', text: '그 안내? {안 읽었지}', show: 'same', stamp: '안 읽었지' },
    { step: '근거', who: 'helper', text: '{첫째}, 안내 오면 ○일 안에 답해',
      show: { type: 'tip', n: 1, text: '○일 안에 답하기' } },
    { step: '근거', who: 'helper', text: '안 그러면 {예시 손해}가 생겨',
      show: { type: 'number', label: '안 그러면', value: '예시 손해' }, chip: '근거 칩 자리 — 예외 조건은 고정 댓글로(예시)' },
    { step: '근거', who: 'helper', text: '{둘째}, 정해진 날은 꼭 지켜',
      show: { type: 'tip', n: 2, text: '정해진 날 지키기' } },
    { step: '근거', who: 'me', text: '듣고 보니 진짜 {아차} 싶었음',
      show: { type: 'word', words: ['아차'] } },
    { step: '결론', who: 'helper', text: '근데 {하나 더} 있어',
      show: { type: 'word', words: ['하나', '더'] } },
    { step: '결론', who: 'helper', text: '{예시 상황}이면 얘기가 달라',
      show: { type: 'chat', name: '예시 상대', time: '예시 시각', msg: '예시 메시지 한 줄' } },
    { step: '결론', who: 'helper', text: '그러니까 {캡처}해 둬. 그게 {증거}야', sec: 2.5, show: 'same', stamp: '증거', stampAt: 1.5 },
  ],
};
