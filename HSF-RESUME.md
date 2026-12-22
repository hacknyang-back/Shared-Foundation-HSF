# 작업 재개 기록

중단되면 이 파일부터 읽는다. 결과와 교훈은 [HSF-RESULT.md](HSF-RESULT.md).

- 브랜치 `improvement/hkc-20261222`, 기준 `v1.0.0` = `a1387bb` (당시 main 과 같음). 목표 버전 1.1.0, 후보 `1.1.0-rc.1`.
- 승인된 것: 구현, 시험, 문서, 이 브랜치에 commit·push. **승인되지 않은 것: main 병합, 태그, GitHub 릴리스.**
- 제품 저장소는 읽기만 한다. 통합 시험은 저장소 밖의 복사본으로 한다.

## 진행

- [x] 분석, 기준 시험(1.0.0 은 95개 통과), 결함 재현과 반증
- [x] 구현(실패하는 시험 먼저), 참조 구현 2종, 형 선언
- [x] 회귀 시험 237개, 고장 주입 28곳, 실제 제품 복사본 시험(FAC 30개, DFC 빌드), React 18.3
- [x] 독립 검토 2건(25가지 지적)과 마지막 검토, 모두 확인하고 고침
- [x] 성능 측정, 측정 결과로 태그 안내를 고침
- [x] 문서, 민감정보 검사, 후보 패키지, commit·push
- [ ] **소유자의 결정**: main 병합 → `VERSION` 을 `1.1.0` 으로 → 태그 `v1.1.0` → 릴리스

## 다시 시작하는 법

1. `git log -3`, `git status` 로 이 브랜치가 origin 과 같은지 본다.
2. README 의 "고치고 검증하기" 대로 시험한다. React 는 `cd examples/reference-react && npm ci && npm run build && npm run build:dev` 가 먼저다.
3. 정식 릴리스 순서는 [docs/ROADMAP.md](docs/ROADMAP.md). 후보를 다시 만들려면 `python3 tools/release.py --candidate`.
