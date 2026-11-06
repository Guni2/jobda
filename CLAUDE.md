# CLAUDE.md

## 작업 방식
- IMPLEMENTATION_PLAN.md의 Phase를 하나씩 구현한다. 지시받은 Phase 범위 밖의 코드는 만들지 않는다.
- 각 Phase 끝에 완료 기준을 직접 실행해 확인하고 결과를 요약해 보고한다.
- §0-5의 "사용자가 정한 것"은 바꾸지 않는다. 바꿔야 할 이유가 생기면 먼저 보고한다.
- 외부 API 스펙은 추측하지 않는다. 확인이 필요하면 TODO(verify-docs)를 남기고 보고한다.
- 크롤링은 §0-7 규칙을 반드시 지킨다. 로그인·캡차·차단 우회 코드는 작성하지 않는다.
- 평가 정답 라벨은 만들지 않는다. 라벨링 도구와 템플릿만 만든다.

## 코드 규칙
- 백엔드: Python 3.12, 타입 힌트 필수, ruff + mypy 통과
- 프론트: TypeScript strict, ESLint 통과
- 외부 서비스는 인터페이스(base/어댑터)를 통해서만 호출
- 설정값은 config.py에서만 읽는다
- 스키마 변경은 Alembic 마이그레이션으로만
- 관리자 API는 Access JWT 검증 의존성을 반드시 거친다

## 명령
- 실행: docker compose up -d && (cd backend && uv run alembic upgrade head)
- 테스트: (cd backend && uv run pytest -m "not live") && (cd web && npm test)
- 린트: (cd backend && uv run ruff check . && uv run mypy src) && (cd web && npm run lint)
- 파이프라인: (cd backend && uv run jobda run-all --site all)
- 프론트: just web
