// 커뮤니티 글 쇼츠 데이터 — 이 파일만 바꾸면 화면이 바뀐다.
// ※ 아래 내용은 전부 «틀을 보여 주기 위한 예시»다. 커뮤니티 이름 · 닉네임 · 사연 · 제품 모두 지어낸 것이다.
//
// 칸 설명
//   community : 머리줄의 커뮤니티 이름. 실제로 있는 커뮤니티 · 앱 이름과 겹치거나 비슷하면 안 된다(검색해서 확인)
//   title     : 글 제목(두 줄까지). readTitle: true 면 낭독이 제목부터 읽는다고 보고 시각을 잡는다
//   author · when : 지어낸 닉네임 · 때. 조회 수 · 댓글 수 · 좋아요 수는 칸 자체가 없다(넣지 않는다)
//   lines     : 글 줄. 한 줄이 화면에서 두 줄을 넘지 않게
//     who     : 'me'(내 말) · 'other'(상대 말) · 비우면 서술(검정). 목소리는 하나, 누가 말하는지는 글자 색으로
//     text    : {중괄호} 안은 강조색
//     num     : 번호 팁이면 숫자(줄 앞에 큰 숫자 동그라미)
//     pic     : 그림 칸을 바꾸는 줄에만. { icon: home · chat · question · clock · check · box, label: '그림 설명' }
//               이미지를 넣을 때는 { src: '../../assets/폴더/그림.png' } — 그림 위에 글자를 올리지 않는다
//   timing    : 낭독 시각 파일(window.TIMING). 없거나 줄 수가 모자라면 읽는 시간(1초에 syllablesPerSec 음절)으로
//   ad        : 광고일 때만. label = 맨 위 표시, notice = 맨 아래 고지. 둘 다 처음부터 끝까지 보인다.
//               문구 · 위치 · 크기는 지금 시행 중인 표시 기준을 확인해서 정한다. 광고가 아니면 ad 를 지운다.
window.DATA = {
  community: '예시 게시판',
  title: '[예시] 밤마다 ○○ 때문에 잠 못 자던 썰',
  readTitle: true,
  author: '예시닉네임',
  when: '예시 시각',
  syllablesPerSec: 9,      // 낭독 기준 빠르기(보통보다 조금 빠르게)
  gap: 0.15,               // 줄 사이 쉼(초)
  perPage: 5,              // 한 칸에 쌓을 최대 줄 수 — 차면 비우고 다시 쌓는다
  holdEnd: 1.2,
  timing: 'voice/timing.js',
  ad: { label: '광고', notice: '교육용 가상 제품 · 꾸민 사연입니다' },
  firstPic: { icon: 'home', label: '예시 그림: 이사 온 집' },
  lines: [
    { who: 'me', text: '이사 온 집에서 {예시 문제}가 생겼음' },
    { who: 'me', text: '밤마다 ○○ 소리 때문에 잠을 못 잠', pic: { icon: 'clock', label: '예시 그림: 잠 못 드는 밤' } },
    { who: 'other', text: '“그거 ○○ 해 보면 되지 않아?”', pic: { icon: 'chat', label: '예시 그림: 친구와 대화' } },
    { who: 'me', text: '해 봤는데 그대로였음' },
    { text: '이것저것 다 해 봐도 안 되더라', pic: { icon: 'question', label: '예시 그림: 고민' } },
    { who: 'me', text: '그러다 {예시 제품}을 써 봤는데', pic: { icon: 'box', label: '제품 사진 자리' } },
    { who: 'me', num: 1, text: '탭 두 번으로 ○○ 켜기' },
    { who: 'me', num: 2, text: '자기 전에 ○○ 모드로 바꾸기' },
    { who: 'me', text: '요즘은 아침까지 푹 잠', pic: { icon: 'check', label: '예시 그림: 개운한 아침' } },
  ],
};
