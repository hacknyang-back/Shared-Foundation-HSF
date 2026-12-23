# 연결 가이드 — JavaScript 제품과 React 제품

바로 쓸 수 있는 두 참조 구현이 이 저장소에 있다. 같은 작은 제품을 두 방식으로 만들었고 **같은 시험**(`tests/test_reference.py`)을 통과한다.

| | 언제 | 열기 |
|---|---|---|
| [examples/reference-js](../examples/reference-js) | 빌드 없는 JavaScript, 서버 템플릿 | `index.html` 을 바로 연다 |
| [examples/reference-react](../examples/reference-react) | React 18.3·19 + 번들러 | `npm ci && npm run build` 뒤 저장소를 `python3 -m http.server` 로 |

들어 있는 것: 화면 6개, 하위 메뉴와 뒤로 가기, 한국어·영어 전환, 밝기 "시스템", 2초마다 읽는 대시보드, 연결 끊기, 변경 뒤 다시 읽어 확인, 메뉴 없이 창 전체 쓰기, 나중에 불러오는 화면.

## 1. 가져오기

```bash
python3 tools/vendor.py /제품/static/hn --fonts subset      # 또는 full(기본), none
```

선택은 잠금 파일에 남고 다음 업데이트가 따른다. 번들러를 쓰면 제품의 소스 폴더 안(예: `src/vendor/hn`)에 둔다. 자세한 절차는 [ADOPTION.md](ADOPTION.md).

## 2. 태그의 자리

```html
<script src="/hn/dist/hn-boot.js" data-hn-prefix="dac"></script>
<link rel="stylesheet" href="/hn/fonts/pretendard-subset/hn-fonts-subset.css">
<link rel="stylesheet" href="/hn/dist/hn-foundation.css">
<link rel="stylesheet" href="/dac.brand.css">
</head>
<body class="hn">
  …
  <script src="/hn/dist/hn-foundation.js" data-hn-auto data-hn-prefix="dac"></script>          <!-- 본문의 끝 -->
  <script src="/dac.js"></script>
</body>
```

- `hn-boot.js`(1.5 KB)는 저장된 레이아웃과 밝기를 첫 그리기 **전에** `<html>` 에 적는다. 이것 하나만 그리기를 막으면 된다. 두 태그의 `data-hn-*` 는 **같아야 한다.**
- React 처럼 번들에 공통 코드가 들어 있으면 `hn-foundation.js` 줄을 넣지 않는다. 같은 코드를 두 번 받게 된다. 대신 앱의 첫 줄에서 `HN.initLook({ prefix: 'dac' })`.
- 아레나와 한 화면도 고르게 하려면 두 태그에(번들이면 `initLook` 에도) `data-hn-skins` 를 더한다([디자인](ADAPTER.md#디자인)).
- **본문을 스크립트가 그리는 제품(SPA)에는 `defer` 를 쓰지 않는다.** 첫 그리기가 오히려 늦어진다. 서버가 본문을 그려 보내는 제품은 `<head>` 의 `defer` 가 조금 더 빠르다. 숫자는 [측정](PERFORMANCE.md#첫-화면).
- 서버가 그린 본문은 틀보다 먼저 보이므로, 틀이 붙을 때 자리가 조금 움직인다.
- 1.0.0 의 방식(`hn-foundation.js` 하나를 `data-hn-auto` 로 `<head>` 에)도 그대로 동작한다. SPA 라면 바꿔도 빨라지지 않는다.

## 3-가. JavaScript

`examples/reference-js/app.js` 가 전체다. 뼈대는 셋이다.

1. **화면 하나 = 함수 하나** `(box, scope)`. 타이머와 이벤트는 `scope` 로 시작한다. 떠나면 저절로 끝난다. **응답을 기다린 뒤에 시작하는 것도 `scope.every`** 로 한다. 그사이 화면을 떠났다면 `scope` 는 아무것도 시작하지 않지만, `HN.every` 는 떠난 화면의 타이머를 새로 만든다.
2. `HN.outlet(shell.main).show(화면)` 이 앞 화면을 정리하고, 늦게 도착한 화면을 버리고, 오류를 화면에 보인다.
3. 언어를 바꾸면 `<html lang>` 을 고치고 `shell.update({ brand, nav, actions, … })`. 틀을 부수고 다시 만들지 않는다: 본문, 배지, 포커스가 남는다.

서버가 본문을 만드는 제품은 `main: document.querySelector('main')`, `routing: 'path'` 만 주면 된다([예제 B](../examples/product-b.html)).

## 3-나. React

`examples/reference-react/src/hn-react.tsx` 한 파일을 제품에 복사하고 `import` 경로를 고친다. 의존성은 React 뿐이다.

| | |
|---|---|
| `<HnShell nav brand active navigate lang …>` | 공통 틀. 화면은 `children`. 상단·하단·계정 자리는 `actions` `status` `account` 에 JSX |
| `useLook()` | `{ design, theme, choice, setDesign, setTheme }`. 캔버스 차트는 `theme` 이 바뀔 때 다시 그린다 |
| `useEvery(ms, fn)` | 화면이 있는 동안만, 탭이 보일 때만 |
| `useParts(make, end, deps)` + `<HnElement el>` | `metrics` `verdict` `freshness` `block` `result` 를 React 화면 안에 |

**반드시 지킬 한 가지: React 가 그린 요소를 공통 틀에 넘기지 않는다.** `createShell` 은 요소를 옮긴다. `<main ref>` 를 `main:` 으로 넘기면 React 는 자기가 만든 자리에 없는 요소를 지우려다 `removeChild` 오류로 화면 전체를 잃는다. 1.0.0 의 문서가 그렇게 하라고 적었던 것은 잘못이었다.
그래서 방향을 뒤집는다: 틀은 공통 패키지가 만들고, React 는 그 안의 `shell.main` 에 `createPortal` 로 그린다.

- `useEffect` 가 아니라 `useLayoutEffect` 에서 만들고 없앤다. 첫 그리기 전에 틀이 있고, React 가 자기 요소를 지우기 전에 틀이 먼저 내려온다.
- `nav` `brand` `target` `search` `can` 은 모듈 상수나 `useMemo` 로. 렌더마다 새 객체를 줘도 화면과 입력은 남지만, 렌더마다 틀을 다시 살펴보는 일이 생긴다.
- 라우터는 제품의 것을 쓴다. `active` 에 지금 화면의 id, `navigate` 에 라우터의 이동 함수. 새 탭으로 열기(Ctrl·⌘·가운데 단추)는 브라우저가 한다.
- StrictMode 의 이중 실행, 언마운트·재마운트 25회 뒤 남은 노드와 리스너를 시험한다(개발 빌드 포함).
- 서버 렌더링: `import` 는 안전하고 `HnShell` 은 브라우저에서만 틀을 만든다. **서버 렌더링된 제품에서 시험하지는 않았다.**

Vue 등도 같은 원칙이다(Teleport 로 `shell.main` 에). 시험하지 않았다.

## 4. 흔한 실수

| 증상 | 원인 | 고칠 곳 |
|---|---|---|
| 새로고침 때 밝은 화면이 번쩍 | `hn-boot.js` 가 없거나 거기에 `defer` 가 붙음, 두 태그의 `data-hn-*` 가 다름 | 제품 |
| 화면 모드에 아레나와 한 화면이 없음, 또는 새로 고치면 Ember 로 돌아감 | `data-hn-skins` 가 없음, 또는 두 태그 중 하나에만 있음 | 제품 |
| 아레나를 골라도 "불러오지 못했습니다" | 주소가 틀림(`{}` 를 이름으로 바꿔 열어 본다), CSP 의 `style-src` 에 그 주소가 없음 | 제품 |
| 탭으로 돌아오면 요청이 몰림 | 1.0.0 의 `every` 는 모든 타이머가 동시에 다시 읽음 → 1.1.0 은 때가 된 것만 0.1초 간격. **한 타이머가 요청 여러 개를 보내는 것은 제품의 몫**: `createShare`, 합친 API | 둘 다 |
| 언어를 바꿨는데 틀은 그대로 | `<html lang>` 을 바꾼 뒤 `shell.update()` 를 부르지 않음 | 제품 |
| 언제나 "갱신 안 됨" | `at`, `now` 에 초를 넘김(밀리초여야 함) 또는 서버와 브라우저 시각을 섞음 | 제품 |
| 언제나 "확인하지 못했습니다" | `result({ status: 'success' })` 에 다시 읽은 값 `observed` 가 없음 | 제품. 의도된 동작 |
| 화면을 오갈수록 느려짐 | `scope` 밖에서 시작한 타이머·리스너 | 제품. `audit_page.py` 가 찾는다 |
| 드롭다운이 휴대폰에서 잘림 | 제품이 상단 바에 `overflow` 를 줌 | 제품. 1.1.0 의 상단 바는 넘치면 줄을 바꾼다 |

## 약속하는 것과 약속하지 않는 것

버전을 올려도 그대로인 것(바꾸면 MAJOR): `HN.*` 이름, 문서에 나온 `.hn-*` 클래스와 `--hn-*` 토큰, `data-design` `data-theme`, 저장 키, `hn:design` `hn:theme` 이벤트, 틀 안의 `data-id`(메뉴) `data-rail`(구역) `data-count`(배지) `data-look`(화면 모드).

약속하지 않는 것: 요소의 순서와 중첩, 문서에 없는 클래스, 틀 안의 요소 개수. 제품 시험에서 틀을 찾을 때는 위의 `data-*` 를 쓴다.
