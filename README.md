# HackNyang Shared Foundation

HackNyang 제품들이 같이 쓰는 화면 틀, 상태 표현, 성능·안정성 기준입니다. LAC v1.2.1 에서 검증된 것을 제품과 무관한 형태로 추출했습니다.
프레임워크, 빌드 도구, 외부 네트워크가 필요 없습니다. CSS 한 개와 JS 한 개를 넣으면 됩니다. React 제품을 위한 연결 코드와 형 선언도 들어 있습니다.

**지금 버전은 1.3.0 입니다.** 고를 수 있는 디자인이 둘에서 넷이 되었습니다: Ember, 클래식에 **아레나**와 **한 화면**을 더했습니다. 새 디자인은 제품이 켜야 보이고, 사용자가 고를 때만 파일을 받습니다. 1.2.0 제품이 아무것도 바꾸지 않고 올리면 화면은 그대로입니다(Ember 의 큰 숫자가 칸을 넘거나 낱말 중간에서 끊기던 경우만 고쳐집니다). 1.0.0 과 1.1.0 에서 올리면 1.2.0 의 **화면 변경**이 함께 들어오므로 [변경 이력](CHANGELOG.md)을 먼저 읽어 주세요([검증 기록](docs/VERIFICATION.md), [확인하지 못한 것과 한계](docs/TO_VERIFY.md)).

## 먼저 보기

`examples/index.html` 을 브라우저로 엽니다. 서버가 필요 없습니다(React 참조 구현만 빌드와 서버가 필요합니다). 오른쪽 위 "화면 모드"에서 디자인과 밝기를 바꿔 볼 수 있습니다. 네 디자인이 모두 보이는 것은 `examples/looks.html` 입니다.

| | 라이트 | 다크 |
|---|---|---|
| **Ember** — 떠 있는 아이콘 레일, 상단 하위 메뉴, 큰 숫자 | ✓ | ✓ |
| **클래식** — 이름이 보이는 사이드바, 관리 작업 중심 | ✓ | ✓ |
| **아레나** — 게임의 전황판처럼. 깎인 모서리, 기울인 굵은 숫자, 칸으로 나뉜 막대 *(켜야 보임)* | ✓ | ✓ |
| **한 화면** — 메뉴와 본문을 스크롤 없이 한꺼번에. 어두운 틀, 촘촘한 칸 *(켜야 보임)* | ✓ | ✓ |

## 제품에 가져오기

```bash
gh release download v1.3.0 -R hacknyang-back/Shared-Foundation-HSF
sha256sum -c hacknyang-shared-foundation-1.3.0.tar.gz.sha256
tar -xzf hacknyang-shared-foundation-1.3.0.tar.gz
python3 hacknyang-shared-foundation-1.3.0/tools/vendor.py /제품/static/hn     # Python 3.10+
```

`vendor.py` 는 `dist/`, `fonts/`, 라이선스를 복사하고 버전, 원본 커밋, 해시를 `hn-foundation.lock.json` 에 적습니다. 제품의 기존 파일은 덮어쓰지 않습니다.
복사한 파일은 고치지 말고, 바꿀 것은 제품의 CSS 에 씁니다. `--check` 로 손댄 파일을 찾고, `--dry-run` 으로 업데이트를 미리 봅니다. 글꼴은 `--fonts full|subset|none` 으로 고릅니다([업데이트 절차](docs/ADOPTION.md#버전-올리기)).

## 제품에서 연결하기

새로 시작한다면 참조 구현을 복사하는 것이 가장 빠릅니다: [JavaScript](examples/reference-js) · [React](examples/reference-react) · [연결 가이드](docs/INTEGRATION.md). 아래는 가장 짧은 모양입니다.

```html
<head>
  <script src="/static/hn/dist/hn-boot.js" data-hn-prefix="제품약칭"></script>                    <!-- 첫 그리기 전에 저장된 모드만 적용 -->
  <link rel="stylesheet" href="/static/hn/dist/hn-fonts.css">
  <link rel="stylesheet" href="/static/hn/dist/hn-foundation.css">
  <link rel="stylesheet" href="/static/제품.brand.css">      <!-- dist/brands/_template.css 를 복사해 공식 색 5개만 -->
  <link rel="stylesheet" href="/static/제품.css">
</head>
<body class="hn">
  <div id="app"></div>
  <script src="/static/hn/dist/hn-foundation.js" data-hn-auto data-hn-prefix="제품약칭"></script>
  <script src="/static/app.js"></script>
</body>
```

```js
const shell = HN.createShell(document.getElementById('app'), {
  brand: { family: 'HackNyang', name: '제품명', mascot: { src: '/static/mascot.png', alt: '마스코트 이름' } },
  nav: [
    { id: 'overview', label: '개요', icon: 'home', items: [
      { id: 'dashboard', label: '대시보드', icon: 'chart', href: '#/dashboard' },
      { id: 'events', label: '이벤트', icon: 'list', href: '#/events', permission: 'events.read' } ] },
    { id: 'settings', label: '설정', icon: 'settings', href: '#/settings' },
  ],
  can: p => session.permissions.includes(p),      // 메뉴 표시용. 권한 검사는 서버가 한다
  routing: 'hash', storagePrefix: '제품약칭',
  onRoute: item => view.show(pages[item?.id] ?? pages.dashboard),
});
const view = HN.outlet(shell.main);
```

네 디자인을 모두 보이려면 **두 스크립트 태그에** `data-hn-skins="/static/hn/dist/skins/{}.css"` 를 똑같이 적습니다([디자인](docs/ADAPTER.md#디자인)). 적지 않으면 Ember 와 클래식 둘입니다.

1.0.0 처럼 `hn-foundation.js` 하나를 `<head>` 에 막는 방식으로 두어도 그대로 동작합니다. 번들러를 쓰는 제품은 `dist/hn-foundation.esm.js` 를 import 합니다. 서버가 HTML 을 만드는 제품은 `main:` 에 기존 본문을 넘깁니다([예제 B](examples/product-b.html)).
터미널처럼 틀이 방해되는 제품은 `dist/hn-tokens.css` 나 `dist/tokens.json` 만 씁니다([예제 C](examples/terminal.html)).

## 문서

| | |
|---|---|
| [docs/ADOPTION.md](docs/ADOPTION.md) | **도입 절차**: 단계 고르기, 제품 유형별 주의점, Orbit 설정 이전, 점검표 |
| [docs/INTEGRATION.md](docs/INTEGRATION.md) | **연결 가이드**: JavaScript 와 React, 흔한 실수, 약속하는 것 |
| [docs/BRAND.md](docs/BRAND.md) | 브랜드 색, 버튼, 마스코트, 컴포넌트의 예외 정책 |
| [docs/ADAPTER.md](docs/ADAPTER.md) | 제품이 넘기는 것(브랜드·메뉴·권한·지표)과 `HN.*` 전체 목록 |
| [docs/DESIGN.md](docs/DESIGN.md) | 디자인 넷의 규격, 반응형, 키보드·접근성 |
| [docs/PERFORMANCE.md](docs/PERFORMANCE.md) | 덜 일하기 원칙과 측정 방법 |
| [docs/STABILITY.md](docs/STABILITY.md) | 정직한 상태 표시와 안전한 변경 |
| [docs/VERIFICATION.md](docs/VERIFICATION.md) · [docs/TO_VERIFY.md](docs/TO_VERIFY.md) | 무엇을 어떻게 확인했나 · 확인하지 못한 것과 알려진 한계 |
| [docs/ROADMAP.md](docs/ROADMAP.md) · [docs/HISTORY.md](docs/HISTORY.md) · [HSF-RESULT.md](HSF-RESULT.md) | 다음에 할 일 · 버전마다 한 일과 배운 것 · 1.1.0 작업 결과와 제품군이 다시 쓸 교훈 |
| [PROVENANCE.md](PROVENANCE.md) · [CHANGELOG.md](CHANGELOG.md) | 원본 출처 · 변경 이력 |

## 폴더

```
src/       원본 (css, js 모듈)          tools/     build · vendor · check_contrast · audit_page · measure · release
dist/      제품이 쓰는 파일 (생성물)     tests/     정적·설치·브라우저·참조 구현 시험, HADS 1.0.0 호환 시험 자료
fonts/     Pretendard, JetBrains Mono   examples/  참조 구현 2개와 바로 열리는 예제 4개 (가상의 제품)
```

## 고치고 검증하기

```bash
python3 tools/build.py                        # src/ 를 고친 뒤 dist/ 생성
python3 -m unittest tests.test_static tests.test_vendor      # Python 만 있으면 됨
pip install -r requirements-dev.txt && playwright install chromium firefox
(cd examples/reference-react && npm ci && npm run check && npm run build && npm run build:dev)      # 없으면 React 시험은 건너뜀
pytest -n 3 tests                             # 정적 + 실제 브라우저
```

라이선스: Apache-2.0. 글꼴은 SIL OFL 1.1 ([NOTICE](NOTICE)).
