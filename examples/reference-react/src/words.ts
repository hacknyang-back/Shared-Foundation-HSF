export type Lang = 'ko' | 'en';
const ko = {
  product: '예제 React', overview: '개요', dashboard: '대시보드', states: '상태 표현', work: '작업 공간', nodes: '노드', jobs: '작업', tools: '도구', console: '콘솔', settings: '설정',
  search: '검색 또는 이동…', action: '새 작업', account: '담당자', logout: '로그아웃', note: '모든 숫자는 지어낸 예제 값입니다.', cpu: 'CPU', memory: '메모리', disk: '디스크', free: '전체 40 GB 중 7.6 GB 남음', average: '30초 평균',
  cut: '연결 끊기', join: '연결 복구', restart: '수집기 다시 시작', sure: '수집기를 다시 시작할까요? 기록이 몇 초 멈춥니다.', restarted: '수집기 다시 시작', observed: '다시 읽은 상태: ', clock: '화면 시계', name: '이름', state: '상태', value: '값', normal: '정상', total: '12개 · 예제 데이터',
  full: '창 전체로', leave: '메뉴로 돌아가기', memo: '메모', brightness: '밝기', layout: '배치', light: '라이트', dark: '다크', system: '시스템', missing: '없는 화면입니다', last: '마지막 작업',
};
export type Words = typeof ko;
const en: Words = {
  product: 'React example', overview: 'Overview', dashboard: 'Dashboard', states: 'States', work: 'Workspace', nodes: 'Nodes', jobs: 'Jobs', tools: 'Tools', console: 'Console', settings: 'Settings',
  search: 'Search or go to…', action: 'New job', account: 'Operator', logout: 'Sign out', note: 'All numbers are invented sample values.', cpu: 'CPU', memory: 'Memory', disk: 'Disk', free: '7.6 GB of 40 GB left', average: '30 s average',
  cut: 'Break connection', join: 'Restore connection', restart: 'Restart collector', sure: 'Restart the collector? Recording pauses for a few seconds.', restarted: 'Restart collector', observed: 'State read afterwards: ', clock: 'Clock', name: 'Name', state: 'State', value: 'Value', normal: 'Normal', total: '12 items · sample data',
  full: 'Whole window', leave: 'Back to the menu', memo: 'Memo', brightness: 'Brightness', layout: 'Layout', light: 'Light', dark: 'Dark', system: 'System', missing: 'There is no such page', last: 'Last job',
};
export const WORDS: Record<Lang, Words> = { ko, en };
