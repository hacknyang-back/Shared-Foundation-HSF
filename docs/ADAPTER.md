# 제품 어댑터와 API

공통 틀은 메뉴, API, 권한을 모른다. 제품이 아래 객체 하나로 알려 준다. 모든 글자는 텍스트로만 들어가고 HTML 로 해석되지 않는다.

## `HN.createShell(자리, 어댑터)`

| 항목 | 필수 | 내용 |
|---|---|---|
| `brand` | ✓ | `{ name, family?, href?, mascot? }`. `name` 은 공식 제품명. `mascot: { src, alt, fit? }` 는 제품이 가진 **공식 이미지**. 없으면 무늬 없는 자리만 보인다. `fit: 'contain'` = 정사각형이 아닌 그림을 자르지 않음([BRAND](BRAND.md)) |
| `nav` | ✓ | 구역 `{ id, label, icon, items: [화면…] }` 또는 구역 없는 화면 하나. 섞어도 된다 |
| 화면 | | `{ id, label, href, icon?, permission?, disabled? }`. `disabled: '사유'` 는 보이지만 열리지 않고 사유가 풍선말로 나온다 |
| `can(permission, 화면)` | | `false` 면 메뉴에서 뺀다. **표시용이며 보안 경계가 아니다.** 서버가 매번 검사한다 |
| `routing` | | `'hash'` `'path'` 또는 생략(제품이 `shell.setActive(id)`) |
| `onRoute(화면 또는 null)` | | 주소가 가리키는 메뉴가 바뀔 때. `null` = 메뉴에 없는 주소 |
| `active` | | 처음 화면의 id |
| `navigate(주소)` | | 제품의 라우터. 틀의 링크를 그냥 누르면 여기로 온다. 새 탭으로 열기와 다른 사이트 주소는 브라우저가 한다 |
| `main` | | 이미 있는 본문 요소. 서버가 HTML 을 만드는 경우. **React·Vue 가 그린 요소는 안 된다**([INTEGRATION](INTEGRATION.md#3-나-react)) |
| `target` | | 지금 읽고 바꾸는 대상 `{ name, note?, state?, icon?, onOpen? }`. 모든 화면 상단에 보인다. `state` 가 `warn` `crit` 이면 낱말과 경고 표시가 붙는다 |
| `actions` | | 상단 작업 `[{ label, icon?, primary?, run }]` 또는 DOM 요소 |
| `search` | | `{ label, shortcut?, onOpen }`. 검색 창은 제품이 만든다 |
| `user` | | `{ name, onLogout? }` 또는 제품이 만든 DOM 요소 |
| `status` | | 하단 바의 DOM 요소들. 없으면 하단 바도 없다 |
| `storagePrefix` | | 메뉴 접기·마지막 화면의 저장 키 앞부분 (기본 `hn`) |
| `lookPicker` | | `false` = 화면 모드 버튼을 숨김. `{ system: true }` = 밝기에 "시스템" 도 넣음 |

돌려주는 것: `el` `main` `update(바뀐 항목)` `sync()` `setActive(id)` `setNav(nav)` `setBadge(id, 수)` `setTarget(t)` `setStatus(…요소)` `setUser(u)` `setImmersive(켜기)` `destroy()`.
권한이 바뀌면 `setNav(nav)` 를 다시 부른다. `destroy()` 는 이벤트를 모두 풀고 `main` 을 원래 자리로 돌려놓는다. 같은 자리에 틀을 다시 만들면 앞의 틀은 스스로 끝난다.

- `update({ nav, brand, … })` — 틀을 다시 만들지 않고 바뀐 것만. 본문, 배지, 지금 화면, 포커스가 남는다. `<html lang>` 을 바꾼 뒤에는 바뀐 낱말과 함께, 또는 인자 없이 부른다. `main` `routing` `storagePrefix` `lookPicker` 는 처음 한 번만 읽는다. 넘긴 어댑터 객체에는 쓰지 않는다.
- `sync()` — 주소를 다시 읽는다. `routing: 'path'` 인데 `navigate` 없이 `history.pushState` 를 쓰는 제품이 이동 뒤에 부른다.
- 배지는 숫자면 구역 아이콘에 합계로도 보인다(99 를 넘으면 `99+`). 숫자가 아니면 점.

**제품 테스트에 넣을 것**: `HN.validateAdapter(어댑터)` 가 `[]` 인지. 빠진 이름, 겹친 id, 등록 안 된 아이콘, 위험한 주소를 문장으로 알려 준다.

### 아이콘

`HN.registerIcons({ 이름: ['path 데이터', …] })` — 24×24, 선으로 그리는 path 데이터만. 이미 아이콘 라이브러리가 있으면 `icon: () => 요소` 로 넘긴다.
내장: menu search close sun moon look logout check alert info lock clock refresh home list chart server data shield user terminal settings ticket box.

### React·Vue·서버 템플릿

React 는 [INTEGRATION.md](INTEGRATION.md#3-나-react) 와 `examples/reference-react` 를 그대로 쓴다. 서버 템플릿은 만든 본문을 `main:` 으로 넘긴다.
틀을 직접 그리고 싶다면 `.hn-*` 클래스와 [DESIGN.md](DESIGN.md) 의 규격만 따른다. TypeScript 형은 `dist/hn-foundation.esm.d.ts` 에 있다.

## 모드

첫 그리기 전에 저장된 모드를 적용하는 것은 `dist/hn-boot.js`(1.5 KB)이고, 그 뒤의 변경을 따라가는 것은 `<script … data-hn-auto data-hn-prefix="dac">` 또는 `HN.initLook({ … })` 다. 둘에 같은 값을 준다.
`hn-boot.js` 없이 `hn-foundation.js` 를 `<head>` 에 두는 1.0.0 의 방식도 같다. 결과는 같다. 서버가 본문을 그리는 제품에서만 첫 그리기가 늦다([측정](PERFORMANCE.md#첫-화면)).

| 옵션 | `data-` 속성 | |
|---|---|---|
| `prefix` | `data-hn-prefix` | 키 `<prefix>.design`, `<prefix>.theme`. 여러 제품이 같은 주소(origin)에 있으면 반드시 다르게 |
| `themeKey` `designKey` | `data-hn-theme-key` `data-hn-design-key` | 이미 쓰던 키를 이어 쓸 때 |
| `design` | `data-hn-design` | 고른 적 없는 브라우저의 레이아웃 (기본 ember) |
| `designs` | `data-hn-designs` | 이 제품이 제공하는 디자인. 한 개면 밝기만 고른다 |
| `skins` | `data-hn-skins` | 얹는 디자인의 파일이 있는 주소. 적으면 [아레나와 한 화면](#디자인)이 더해진다 |

`HN.setDesign` `setTheme` `toggleTheme` `getDesign` `getTheme` `HN.getDesigns` `HN.getLayout` `HN.getThemeChoice`. `setTheme('system')` 은 고른 밝기를 잊고 OS 를 따른다. 바뀌면 `window` 에 `hn:design`, `hn:theme` 이벤트. 캔버스 차트는 `hn:theme` 에서 다시 그린다.

### 디자인

기본은 Ember 와 클래식 둘이다. 두 태그에 같은 속성을 적으면 "화면 모드" 에 아레나와 한 화면이 더해진다.

```html
<script src="/static/hn/dist/hn-boot.js" data-hn-prefix="dac" data-hn-skins="/static/hn/dist/skins/{}.css"></script>
…
<script src="/static/hn/dist/hn-foundation.js" data-hn-auto data-hn-prefix="dac" data-hn-skins="/static/hn/dist/skins/{}.css"></script>
```

- `{}` 자리에 `arena` 나 `dense` 가 들어간다. 번들러를 쓰는 제품은 `HN.initLook({ prefix: 'dac', skins: '/static/hn/dist/skins/{}.css' })`. 파일은 번들에 넣지 말고 주소로 둔다.
- 고른 디자인의 파일만 받고, 다른 것을 고르면 지운다. 고르지 않은 사람은 아무것도 받지 않는다. 다음에 열 때는 첫 그리기가 그 파일을 기다리므로 다른 디자인이 비치지 않는다(`blocking="render"` 를 모르는 브라우저에서는 잠깐 바탕 레이아웃이 보일 수 있다).
- 파일을 받지 못하면 쓰던 디자인이 그대로 남고, 화면 모드 창에 까닭이 나온다. 저장된 선택도 바뀌지 않는다. 404 와 끊긴 연결뿐 아니라, 없는 주소에 첫 화면을 돌려주는 서버(SPA)의 답과 5초가 넘게 오지 않는 파일도 받지 못한 것으로 본다. 새 디자인을 골라 둔 사람이 화면을 열 때 그 파일의 답이 없으면 첫 그리기도 5초까지 늦어진다. 그러니 공통 파일과 같은 서버에 둔다.
- 일부만 제공하려면 `designs` 에 이름을 적는다: `data-hn-designs="ember,classic,dense"`.
- **제품의 CSS 가 필요한 곳**: 메뉴, 상단 바, 표, 단추, 지표, 판정은 공통 파일만으로 된다. 제품이 직접 그린 대시보드의 배치는 제품이 `:root[data-skin="arena"]` 로 시작하는 규칙으로 맞춘다. 따로 받게 하려면 주소를 공백으로 나누어 둘 적는다: `data-hn-skins="/static/hn/dist/skins/{}.css /static/skins/{}.css"`. 그때는 두 디자인 모두 제품의 파일이 있어야 한다. 하나라도 없으면 그 디자인은 받지 못한 것으로 본다. 더할 규칙이 없는 디자인은 빈 파일이나 주석뿐인 파일이면 된다.
- `await HN.setDesign('arena')` 는 파일이 도착해 바뀌면 `true`, 받지 못하면 `false`. Ember 와 클래식은 전처럼 부른 순간 바뀐다.
- `HN.getDesign()` 은 고른 디자인(`arena`), `HN.getLayout()` 은 그 아래 레이아웃(`ember`). 레일인지 이름이 보이는 메뉴인지로 갈라야 하면 `getLayout()` 을 쓴다. `HN.SKINS` 가 둘의 짝이다.
- CSS 중첩을 모르는 옛 브라우저(2023년 이전)에서는 색만 바뀌고 배치는 바탕 레이아웃 그대로다.
- `<html data-skin>` 을 이미 다른 뜻으로 쓰던 제품: `arena` 와 `dense` 가 아닌 값은 건드리지 않는다. 다만 새 디자인을 켜면 이 속성을 공통 틀이 쓴다.

## 상태 표현 ([규칙](STABILITY.md))

| | |
|---|---|
| `HN.freshness({ staleAfter, watch, onChange })` | `.ok({ at, now, source })` `.fail(사유)` `.el`. 새 값이 없으면 스스로 "갱신 안 됨" 이 된다. 시각은 **밀리초**, ISO 문자열, `Date`. 읽을 수 없는 시각은 오류로 보인다 |
| `HN.metrics([{ id, label, kind, unit?, href?, thresholds? }])` | `.set(id, { value, judge?, state?, note?, foot? })`. `kind: 'usage'` = 전체를 아는 비율(%), `'value'` = 건수·속도. 74.9 는 74% 로 보인다: 한도를 넘지 않은 값을 넘은 것처럼 올림하지 않는다 |
| `HN.verdict()` | `.set([{ label, state, value?, href? }])` → 한 문장과 점검 목록. 확인하지 못한 항목의 수를 언제나 말한다 |
| `HN.block(종류, { title, detail, action })` | `loading` `empty` `error` `denied` `unsupported` |
| `HN.result({ status, title, reason, observed, undo })` | 변경 결과. `success` 는 `observed`(다시 읽은 값)가 있어야 한다 |
| `HN.usageState` `HN.sustained` `HN.gauge` | HADS 1.0.0 그대로. 75/90 %, CPU 는 최근 15개 표본 평균 |

## 덜 일하기 ([원칙](PERFORMANCE.md))

| | |
|---|---|
| `HN.every(ms, fn)` | 탭이 보일 때만 도는 타이머. 앞 요청이 안 끝났으면 건너뛴다. 돌아왔을 때 **때가 지난 것만**, 0.1초 간격으로 다시 읽는다. `멈춤함수` 를 돌려준다 |
| `HN.createShare()` | `share(key, fn)` 동시에 같은 읽기는 요청 하나. 변경 뒤에는 `share.drop(key)` |
| `HN.latest()` | `run(fn)` → `{ current, value }`. 늦게 온 이전 응답은 `current: false` |
| `HN.scope()` | `on` `every` `timeout` `observe` `add` `signal` `destroy()` |
| `HN.outlet(요소)` | `show((box, scope) => …)`. 앞 화면 정리, 늦은 화면 버리기, 오류 표시 |
| `HN.mark('data')` `HN.startupReport()` | 시작 시점 기록 |

## 낱말과 브랜드

`<html lang>` 이 `ko` 면 한국어, 아니면 영어. `HN.setLabels({ empty: '접수된 요청이 없습니다' })` 로 바꾼다(키 목록: `src/js/hn-labels.js`).

날짜와 숫자도 페이지의 언어를 따른다. 바꾼 낱말은 언어를 구분하지 않으므로, 언어를 바꿀 때 새 언어의 낱말로 `HN.setLabels({ … })` 를 다시 부른 뒤 `shell.update()`. 둘째 인자(`setLabels({}, 'en')`)는 `<html lang>` 과 상관없이 그 언어로 **고정**한다.

브랜드 파일은 `dist/brands/_template.css` 를 복사해 **소유자가 정한 공식 색**만 채운다. 주요 버튼의 색, 마스코트, 예외는 [BRAND.md](BRAND.md). `python3 tools/check_contrast.py 제품.brand.css` 가 대비와 상태 색 침범을 검사한다.
