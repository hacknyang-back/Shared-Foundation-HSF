# 작업 재개 기록

중단되면 이 파일부터 읽는다. 지금 버전은 1.3.0 이고, 버전마다 한 일은 [docs/HISTORY.md](docs/HISTORY.md) 에 있다. 아래의 "진행" 은 1.1.0 작업의 기록이다. 결과와 교훈은 [HSF-RESULT.md](HSF-RESULT.md).

- 브랜치 `improvement/hkc-20261222`, 기준 `v1.0.0` = `a1387bb` (당시 main 과 같음). 결과는 1.1.0.
- 2026-12-23 소유자가 main 병합, 태그 `v1.1.0`, GitHub 릴리스를 승인했다. **이 작업은 끝났다.**
- 제품 저장소는 읽기만 한다. 통합 시험은 저장소 밖의 복사본으로 한다.

## 진행

- [x] 분석, 기준 시험(1.0.0 은 95개 통과), 결함 재현과 반증
- [x] 구현(실패하는 시험 먼저), 참조 구현 2종, 형 선언
- [x] 회귀 시험 237개, 고장 주입 28곳, 실제 제품 복사본 시험(FAC 30개, DFC 빌드), React 18.3
- [x] 독립 검토 2건(25가지 지적)과 마지막 검토, 모두 확인하고 고침
- [x] 성능 측정, 측정 결과로 태그 안내를 고침
- [x] 문서, 민감정보 검사, 후보 패키지, commit·push
- [x] 소유자의 승인: `VERSION` 을 `1.1.0` 으로, main 병합, 태그, 릴리스

## 다시 시작하는 법

1. `git log -3`, `git status` 로 main 이 origin 과 같은지 보고, `gh release view` 로 마지막 릴리스를 확인한다.
2. README 의 "고치고 검증하기" 대로 시험한다. React 는 `cd examples/reference-react && npm ci && npm run build && npm run build:dev` 가 먼저다.
3. 다음 할 일은 [docs/ROADMAP.md](docs/ROADMAP.md) 의 제품 적용이다. 제품 저장소는 따로 승인을 받는다.
