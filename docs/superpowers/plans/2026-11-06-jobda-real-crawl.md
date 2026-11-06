# 실제 첫 페이지 수집 Implementation Plan

> **For agentic workers:** Use superpowers:executing-plans. 사용자 지정 A~E 순서로 테스트 먼저, 구현, 전체 검증, 커밋한다.

**Goal:** 사람인·잡코리아 첫 페이지를 정책에 따라 수집하고 iframe 본문까지 파싱한다.
**Architecture:** 상세 문서와 본문 문서 수집을 공유 모듈로 분리해 크롤러와 DB 비기록 패턴 테스트에서 재사용한다. CDN robots도 동일 정책의 간격·예산을 사용한다.
**Tech Stack:** Selenium, lxml, SQLAlchemy/PostgreSQL, Typer, Next.js.
**Spec:** IMPLEMENTATION_PLAN.md §0-7, §4 및 이번 사용자 지시 A~E.

## Global Constraints

- 첫 페이지만, 기본 3초·100요청·24시간 캐시 유지. 403/429·캡차는 사이트 중단.
- 로그인·차단 우회·프록시·UA 로테이션 금지. 원본 data/ 커밋 금지.
- TEST_DATABASE_URL=postgresql+psycopg://jobda:jobda@localhost:5432/jobda_test.
- 각 작업 커밋 전에 pytest, ruff check ., mypy src, vitest run, npm run lint/build.

## Review Focus

- iframe 상대 URL·다른 호스트·robots 금지·요청 예산 소진: A 합성 테스트.
- CDN robots의 403/429와 캐시 재사용: A 합성 테스트.
- iframe 내용만 바뀐 경우 재파싱: A 합성 테스트.
- 패턴 테스트 실패·예산 중단을 전체 성공으로 오인하지 않음: B 테스트.
- 모든 상세가 unchanged인 실행 통과율 100%: D API·화면 테스트.

## A — 본문과 이미지

- [ ] crawler/parse/rules/API/web의 합성 회귀 테스트 작성, 실패 확인.
- [ ] Site.asset_domains, RawPosting.frame_html_path와 0003 마이그레이션.
- [ ] 공통 문서 수집 함수: body_frame XPath의 src 해석, 같은 도메인 제한, wait_for, 정책·캐시, iframe 포함 해시.
- [ ] asset_domains는 이미지 전용. 호스트별 robots 로드도 간격·예산 적용. 비허용 이미지 skipped_images.
- [ ] 관리자 API·화면 편집. 전체 검증 후 feat(crawl): iframe body and asset domains.

## B — 패턴 CLI

- [ ] Fake 첫 페이지 전체/필드별 실패/DB 무변경/--save/중단 테스트 실패 확인.
- [ ] jobda pattern-test --site saramin|jobkorea [--save], 공통 수집·추출 재사용, 표·요약 출력.
- [ ] 전체 검증 후 feat(cli): first-page pattern test.

## C — 실사이트

- [ ] 시드 활성화·XPath 요구 테스트 실패 확인.
- [ ] 실제 DOM·robots 확인, 시드 보완, pattern-test 두 사이트 실행.
- [ ] 필수 100%, body 90% 목표. 차단은 중단·수치 보고.
- [ ] seed, crawl --site all, run --steps parse,dedup. 실사이트와 합성 건수 분리.
- [ ] 전체 검증 후 feat(crawl): enable real sites.

## D — 개발 UX·관제

- [ ] 한국어 네트워크 오류, unchanged 분리·통과율 테스트 실패 확인.
- [ ] web/.env.development, README, 공통 API 오류, meta.unchanged/API/화면 반영.
- [ ] 전체 검증 후 fix(web): local env, korean errors, unchanged count.

## E — 보고서

- [ ] 실제 필드별 성공률·실수집 건수·판단·TODO·테스트 결과 보고서 갱신.
- [ ] 변경 전체 검토, 필요한 수정 검증, 문서 커밋과 깨끗한 작업 트리 확인.

## 판단·진행 기록

- 판단: 사용자 지정 브랜치에서 직접 실행한다. 별도 worktree·재승인은 사용자 지시와 맞지 않는다.
- 기준: pytest 90 passed, 2 deselected; Vitest 6 passed.
