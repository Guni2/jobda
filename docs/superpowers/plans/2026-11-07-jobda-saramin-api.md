# 사람인 공식 API 수집 추가

**목표:** 사람인은 헤드리스 접속이 막혀 있어 크롤링 대신 공식 채용공고 API로 수집한다. 사람인 공고도 기존 파이프라인(수집 → 파싱 → LLM 정제 → 임베딩·저장)과 관제 퍼널에 그대로 들어가게 한다. 사용자 결정: 2026-11-07.

**범위 밖:** 사람인 상세 페이지 크롤링이나 우회(undetected-chromedriver, UA 위장, 프록시 등)는 절대 넣지 않는다. 잡코리아 크롤링 동작은 바꾸지 않는다.

## 확인한 API 스펙 (2026-11-07, oapi.saramin.co.kr/guide/job-search, /guide/info, /guide/code-table5)
- `GET https://oapi.saramin.co.kr/job-search`, 헤더 `Accept: application/json`
- 파라미터
  - `access-key` (필수)
  - `job_mid_cd=2` (IT개발·데이터)
  - `start` (0부터 시작하는 페이지 번호)
  - `count` (최대 110)
  - `sort=pd` (게시일 역순)
  - `fields=posting-date,expiration-date,keyword-code`
- 호출 한도: 하루 500회. 키는 이용 신청 → 승인 → 로그인 후 발급된다.
- 응답 `jobs.job[]`의 필드
  - 식별: `id`, `url`, `active`
  - 회사: `company.detail.name`, `company.detail.href`
  - 공고: `position.title`, `position.location.name` (예: "서울 > 관악구,서울 > 동작구"), `position.job-type.name`, `position.job-mid-code`, `position.job-code.name`
  - 경력·학력: `position.experience-level` (`code` 0 경력무관 / 1 신입 / 2 경력 / 3 신입·경력, `min`, `max`, `name`), `position.required-education-level.name`
  - 기타: `keyword` (쉼표로 구분), `salary.name`
  - 시각: `posting-timestamp`, `expiration-timestamp`, `opening-timestamp` (모두 Unix 초), `close-type` (code 1 마감일 / 2 채용시 / 3 상시 / 4 수시)
- 오류 응답: `{"code": n, "message": ...}`
  - 1: 키 없음
  - 2: 잘못된 키
  - 3: 잘못된 파라미터
  - 4: 일일 한도 초과
  - 99: 기타 오류
- 응답에 공고 본문이 없다. 상세 내용은 `url`(사람인 원문)으로만 볼 수 있다.
- 출처 표기나 저장 제한은 문서에 명시돼 있지 않다. 카드에 원문 링크와 "사람인" 출처를 보여준다. 이 부분은 `TODO(verify-docs)`로 남긴다.

## 설계
1. **설정** `config.py`
   - `saramin_api_key: SecretStr | None = None`
   - `saramin_api_base: str = "https://oapi.saramin.co.kr"`
   - `.env.example`에 `SARAMIN_API_KEY=` 추가
   - 키 값은 로그, 오류 메시지, 보고서, 테스트 출력 어디에도 남기지 않는다.
2. **마이그레이션 0007** (Alembic)
   - `sites.fetch_mode text not null default 'crawl'` (값: `crawl` 또는 `api`)
   - `raw_postings.api_payload jsonb null`
3. **어댑터** `crawl/saramin_api.py`
   - `JobSearchClient` Protocol과 `SaraminApiClient(httpx)`
   - `FakeSaraminClient`: 테스트용. `tests/fixtures/saramin_job_search.json`에 문서 예시 형태의 픽스처 2~3건을 둔다.
   - `fetch_page(start, count) -> list[dict]`
   - 오류 코드는 예외로 바꾼다. 4번은 `ApiQuotaExceeded`, 1·2번은 `ApiKeyMissing`/`ApiKeyInvalid`.
   - 키가 없으면 명확한 예외를 던진다. 네트워크는 재시도 2회(지수 백오프). 호출 사이 간격은 `site.request_delay_sec`를 지킨다.
4. **수집** `crawl_step`
   - `site.fetch_mode == "api"`인 사이트는 `crawl_site` 대신 `api_collect(db, site, client, run.id, max_pages)`를 쓴다.
     - 페이지당 `count=100`, `start`는 0부터 `max_pages-1`까지.
     - `active == 1`인 공고만 쓴다.
     - 이미 저장된 `source_id`(=API `id`)는 건너뛰고 duplicates로 센다. 단, 저장된 행의 status가 `failed`이면 다시 받는다. 크롤러와 같은 규칙이다.
     - 새 행: `RawPosting(source_id=id, url=job["url"], api_payload=job, html_path=None, crawl_status="ok", status="fetched", raw_hash=sha256(정렬된 JSON))`
   - StepResult 집계는 크롤과 같은 뜻으로 맞춘다. `listed`는 받은 수, `out`은 새로 저장한 수, `duplicates`는 건너뛴 수다. 관제 퍼널(`postings_funnel`)이 그대로 동작해야 한다.
   - `ApiQuotaExceeded`는 status를 partial로 하고 `meta.blocked["사람인"]="api_quota"`를 남긴다. 키가 없으면 그 사이트만 실패로 처리하고 `meta.site_errors["사람인"]="ApiKeyMissing"`를 남긴다. 다른 사이트는 계속 수집한다.
   - `Deps`에 `saramin_client_factory`를 추가한다. 기본값은 설정 키로 만든 `SaraminApiClient`다.
5. **파싱** `parse_step`
   - `raw.api_payload`가 있으면 XPath·OCR 대신 `parse/saramin.py`의 `fields_from_api(job) -> dict[str, str]`로 필드를 만든다. 결과 키는 기존 detail 패턴 필드 이름과 같아야 한다(`company`, `title`, `posted_at`, `deadline`, `body` 등).
     - `posted_at`과 `deadline`은 타임스탬프를 KST `YYYY-MM-DD`로 바꾼다. `close-type`이 상시나 채용시면 deadline에 그 이름을 넣는다.
     - `body`는 메타데이터를 합성한 텍스트다: 직무, 근무지, 고용형태, 경력, 학력, 급여, 키워드.
   - `body_status`는 새 값 `"api"`로 기록한다. 관제의 body_status 집계에 `api`를 추가한다.
   - OCR은 호출하지 않는다.
6. **정제와 색인:** 바꾸지 않는다. 합성 body가 LLM 정제로 들어간다. 사람인 키워드가 기술명이면 `required_skills`로 추출되는지 확인한다.
7. **시드** `seeds/sites.json` 사람인
   - `enabled: true`, `fetch_mode: "api"`
   - `list_url: "https://oapi.saramin.co.kr/job-search?job_mid_cd=2"`
   - `disabled_reason: null`
   - 기존 XPath 패턴은 보존한다.
   - `jobda seed`가 `fetch_mode`를 반영해야 한다. 키가 없는 환경에서 seed를 실행해도 크롤 단계가 깨지지 않아야 한다(사람인만 ApiKeyMissing으로 처리).
8. **관리자:** 사이트 관리 화면과 API에 `fetch_mode`를 표시한다(읽기 전용 배지 "API" 또는 "크롤링"). 사람인은 robots/pattern-test 대상에서 제외한다.
9. **문서**
   - README: 사람인 비활성 문단을 "공식 API 수집(본문 없음, 메타데이터 기반)"으로 고친다.
   - IMPLEMENTATION_PLAN.md: 비목표의 "공식 채용 API 연동" 문구를 사용자 결정(2026-11-07)으로 갱신한다.

## 테스트 (실패하는 테스트 먼저)
- `test_saramin_api.py`
  - 어댑터의 오류 코드 매핑 (httpx MockTransport 사용)
  - 키가 없을 때 예외
  - 요청 파라미터와 헤더에 키 값이 로그로 새지 않음
- `test_api_collect.py`
  - 새 공고 저장
  - `active=0` 건너뜀
  - 같은 id 중복 스킵, failed 행은 다시 받음
  - 할당량 초과 시 partial
  - 키 없음이 다른 사이트 수집을 막지 않음
- `test_parse_saramin.py`
  - 필드 매핑, KST 날짜 변환, close-type 처리, body 합성
  - `body_status == "api"`, OCR 미호출
- 관제 퍼널 테스트: 사람인 API 공고가 수집 → 파싱 → 정제 → 저장 수에 포함되는지
- 기존 전체 테스트, ruff, mypy, 프론트 lint·test·build가 모두 통과

## 완료 기준
- `uv run pytest -m "not live"`, `uv run ruff check .`, `uv run mypy src`, `cd web && npm run lint && npm test && npm run build` 모두 통과
- 키 없이 `run-all`을 돌려도 잡코리아는 정상이고, 사람인은 ApiKeyMissing으로 기록된다.
- 키가 들어오면 Claude가 실제 1회 실행(`--max-pages 3`)해 QA한다. 이 실행은 Codex 범위 밖이다.
