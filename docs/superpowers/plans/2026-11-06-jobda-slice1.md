# 잡다 1차 슬라이스 (수집 → 추천 → 화면) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** 사람인·잡코리아 첫 페이지를 손으로 쓴 XPath 패턴으로 크롤링해 pgvector에 적재하고, 사용자 화면에서 실제 LLM 추천 채팅을, 관리자 화면에서 파이프라인 관제를 로컬로 검수할 수 있게 한다.

**Architecture:** `backend/`(FastAPI + SQLAlchemy + Selenium 워커, Python 3.12/uv)와 `web/`(Next.js 정적 빌드)를 docker-compose로 로컬 실행한다. 파이프라인은 단계 함수(`crawl → parse → dedup → refine → index`)를 runner가 순서대로 실행하며 단계별 수치를 `pipeline_step_runs`에 남기고, 관제 화면은 이 테이블을 읽는다. 외부 의존(브라우저·OCR·LLM·임베딩)은 모두 Protocol + Fake 구현이 있어 테스트는 키·네트워크 없이 돈다.

**Tech Stack:** Python 3.12, uv, FastAPI, SQLAlchemy 2, Alembic, psycopg 3, pgvector, Pydantic v2, pydantic-settings, Typer, Selenium 4 + Chromium, lxml, PaddleOCR, sentence-transformers(bge-m3), openai SDK, pytest / Next.js(App Router, TS, `output: "export"`), Tailwind, Vitest + Testing Library.

**Spec:** `C:\포토폴리오\jobda\IMPLEMENTATION_PLAN_3.md` (이 계획은 Phase 0~9-1을 묶은 1차 슬라이스. 시안: https://claude.ai/artifact/Y853vpYLqGnSPm1eXfh4CQ)

**이번 계획에서 하지 않는 것 (2차 이후 계획):** 수집 패턴 등록 화면(Phase 9-2, 원격 브라우저), Jev·임베딩·키워드 라우터와 fallback 비교, 리랭킹, 평가(Phase 10), Airflow·Cloudflare 배포(Phase 11), 채팅 스트리밍. 라우터는 LLM 라우터 하나, 채팅 API는 완성 응답(JSON) 하나로 시작한다.

## Global Constraints

- Python 3.12, uv. 타입 힌트 필수, `ruff check` + `mypy src` 통과.
- 프론트: TypeScript strict, ESLint 통과. Next.js `output: "export"`.
- PostgreSQL 16 + pgvector, 임베딩 차원 `1024`, HNSW `vector_cosine_ops`.
- 크롤링 기본값: 요청 간격 `3.0`초, 실행당 최대 요청 `100`, 캐시 TTL `24`시간, 동시 브라우저 1개, 목록은 **첫 페이지만**.
- 로그인·캡차·차단 우회 코드 금지. 403/429·캡차 감지 시 그 사이트는 그 실행에서 중단.
- `data/*`는 git 제외(예외: `data/faq/`, `data/ref/`, `data/eval/*.labels.jsonl`).
- LLM: `LLM_PROVIDER` = `fake` | `openai`, 기본 모델 `gpt-4o`. `openai`인데 키가 없으면 시작 시 에러.
- RRF k `60`, 검색 top_k `20`, 추천 카드 최대 `5`.
- 일일 LLM 비용 한도 `DAILY_LLM_BUDGET_USD`(기본 `2.0`). 초과 시 recommend는 LLM 없이 카드만.
- 디자인 토큰(시안): 배경 `#1a1a19`, 사이드바 `#201f1e`, 표면 `#262523`, 선 `#33322f`, 글자 `#ecebe6`, 보조 글자 `#a3a29c`, 포인트 `#7b9bd1`, 포인트 위 글자 `#0f1a2b`, 관리자 배경 `#141414`. 폰트 Noto Sans KR. 다른 서비스 로고·브랜드 사용 금지.
- 외부 API 스펙이 불확실하면 추측하지 말고 `TODO(verify-docs)` 주석 + 보고.

## Review Focus

1. **늦게 그려지는 페이지**: Selenium이 HTML을 받았을 때 목록이 아직 렌더링 전이면 링크 0개가 된다 → 목록 링크 XPath가 나타날 때까지 최대 10초 기다리고, 그래도 0개면 단계 실패로 기록(조용히 0건 성공 금지). Task 6 테스트.
2. **목록 안 중복 링크**: 같은 공고가 상단 추천 영역과 본문에 두 번 나오는 경우 → `source_id` 기준으로 한 번만 수집. Task 6 테스트.
3. **조건 없는 질문**: "아무거나 추천해줘"처럼 직무·스킬이 없으면 검색하지 않고 되묻는다. Task 15 테스트.
4. **검색 결과 0건**: 필터에 맞는 공고가 없으면 LLM이 공고를 지어내지 않고 "조건에 맞는 공고가 없다 + 조건 완화 제안"만 하고 카드 0개. Task 15 테스트.
5. **마감일 없는 공고(상시채용)**: `deadline=null`은 마감 필터에서 제외되지 않고, 카드에는 D-day 대신 "상시"로 표시. Task 13, Task 19 테스트.

---

## File Structure

```
jobda/
├── .gitignore  justfile  docker-compose.yml  .env.example  CLAUDE.md
├── IMPLEMENTATION_PLAN.md            # v3를 이 이름으로 (Task 1)
├── docs/archive/                     # v1, v2
├── data/faq/faq.yaml  data/ref/regions.csv  data/ref/region_aliases.csv
├── docker/api.Dockerfile  docker/worker.Dockerfile
├── backend/
│   ├── pyproject.toml  alembic.ini  alembic/
│   ├── seeds/sites.json              # 사람인·잡코리아 사이트 + 손으로 쓴 패턴
│   ├── src/jobda/
│   │   ├── config.py
│   │   ├── db/{base.py, models.py, session.py}
│   │   ├── crawl/{browser.py, rules.py, cache.py, xpath.py, crawler.py}
│   │   ├── parse/{extractor.py, step.py, ocr/{base.py, fake.py, paddle.py}}
│   │   ├── refine/{dedup.py, regions.py, schema.py, openai_schema.py, prompts.py, refiner.py}
│   │   ├── llm/{base.py, fake.py, openai_client.py}
│   │   ├── index/{chunker.py, embedder.py, indexer.py}
│   │   ├── search/{filters.py, vector.py, keyword.py, hybrid.py}
│   │   ├── chat/{router.py, slots.py, faq.py, guard.py, budget.py, service.py}
│   │   ├── pipeline/{runner.py, steps.py, cli.py}
│   │   └── api/{main.py, deps.py, schemas.py, public.py, admin.py}
│   └── tests/ (conftest.py, fixtures/html/, test_*.py — 모듈별 1파일)
└── web/
    ├── app/page.tsx  app/admin/page.tsx  app/admin/sites/page.tsx  app/admin/reactions/page.tsx
    ├── components/user/{Sidebar,Composer,JobCard,SlotTags,ChatView,HomeView}.tsx
    ├── components/admin/{AdminHeader,KpiRow,PipelineGraph,StepPanel,DailyBars,ReactionLists}.tsx
    ├── lib/{api.ts, session.ts, types.ts, format.ts}
    └── tests/*.test.tsx
```

---

### Task 1: 저장소 기반 + 설정

**Files:**
- Create: `.gitignore`, `justfile`, `.env.example`, `CLAUDE.md`, `backend/pyproject.toml`, `backend/src/jobda/__init__.py`, `backend/src/jobda/config.py`, `backend/tests/test_config.py`
- Move: `IMPLEMENTATION_PLAN_3.md` → `IMPLEMENTATION_PLAN.md`, `IMPLEMENTATION_PLAN.md`(v1)·`IMPLEMENTATION_PLAN_2.md` → `docs/archive/`

**Interfaces:**
- Produces: `jobda.config.Settings`, `jobda.config.get_settings() -> Settings` (lru_cache). 필드: `database_url: str`, `llm_provider: Literal["fake","openai"]="fake"`, `openai_api_key: str | None=None`, `openai_model: str="gpt-4o"`, `openai_price_in_per_mtok: float=2.5`, `openai_price_out_per_mtok: float=10.0` (`TODO(verify-docs)`), `ocr_engine: Literal["fake","paddle"]="fake"`, `embedder: Literal["fake","bge-m3"]="fake"`, `data_dir: Path=Path("../data")`, `crawl_default_delay_sec: float=3.0`, `crawl_default_max_requests: int=100`, `crawl_cache_ttl_hours: int=24`, `daily_llm_budget_usd: float=2.0`, `admin_token: str="dev-admin"`, `cors_origins: list[str]=["http://localhost:3000"]`.

- [ ] **Step 1:** 파일 이동(v3 → `IMPLEMENTATION_PLAN.md`, v1·v2 → `docs/archive/`), `git init`, `.gitignore`(`data/*`, `!data/faq/`, `!data/ref/`, `!data/eval/`, `data/eval/*` 중 `!data/eval/*.labels.jsonl`, `.env`, `.superpowers/`, `node_modules/`, `.venv/`, `web/out/`).
- [ ] **Step 2:** `backend/pyproject.toml`: 패키지 `jobda`(src 레이아웃), 의존성 위 Tech Stack, dev: pytest, ruff, mypy. 스크립트 `jobda = "jobda.pipeline.cli:app"`. `uv sync`.
- [ ] **Step 3: 실패하는 테스트**

```python
def test_openai_without_key_fails(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "openai"); monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    with pytest.raises(ValueError, match="OPENAI_API_KEY"):
        Settings(database_url="postgresql+psycopg://x/y")

def test_defaults():
    s = Settings(database_url="postgresql+psycopg://x/y")
    assert (s.llm_provider, s.crawl_default_delay_sec, s.crawl_default_max_requests) == ("fake", 3.0, 100)
```

- [ ] **Step 4:** `uv run pytest tests/test_config.py -v` → FAIL (import error)
- [ ] **Step 5:** `config.py` 구현 (`model_validator(mode="after")`로 키 검사, env 파일 `../.env`)
- [ ] **Step 6:** `uv run pytest tests/test_config.py -v` → PASS
- [ ] **Step 7:** `justfile`(`up`, `migrate`, `test`, `lint`, `web`, `crawl site`, `run-all`), `.env.example`(Settings 전 필드), `CLAUDE.md`(스펙 §9 내용, 경로는 `IMPLEMENTATION_PLAN.md`)
- [ ] **Step 8: Commit** `git add -A && git commit -m "chore: bootstrap repo and settings"`

---

### Task 2: DB 모델 + 마이그레이션 + 테스트 DB

**Files:**
- Create: `docker-compose.yml`(db 서비스만, `pgvector/pgvector:pg16`, 포트 5432, DB `jobda`·`jobda_test`를 init 스크립트로), `backend/src/jobda/db/{base.py,models.py,session.py}`, `backend/alembic.ini`, `backend/alembic/env.py`, `backend/alembic/versions/0001_init.py`, `backend/tests/conftest.py`, `backend/tests/test_models.py`

**Interfaces:**
- Produces (SQLAlchemy 2 Mapped 모델, 컬럼은 스펙 §4 그대로): `Site`, `CrawlPattern`, `PipelineRun`, `PipelineStepRun`, `RawPosting`, `ParsedPosting`, `Job`, `JobChunk`(`embedding: Vector(1024)`), `FaqItem`, `ChatLog`, `Event`.
  - `RawPosting.status`: `"fetched"|"parsed"|"refined"|"indexed"|"duplicate"|"failed"`, `crawl_status`: `"ok"|"skipped_robots"|"blocked"|"error"`.
  - `PipelineStepRun.step`: `"crawl"|"parse"|"dedup"|"refine"|"index"` (스펙의 list/detail 크롤은 `crawl` 한 단계로 묶고 `meta`에 `listed`, `fetched` 기록).
  - `ChatLog.cost_usd: float`, `ChatLog.answer_job_ids: list[int]`.
  - `Event.type`: `"impression"|"click_source"|"feedback_up"|"feedback_down"|"save"|"unsave"`.
- `jobda.db.session.make_engine(url: str) -> Engine`, `SessionLocal`, `get_session() -> Iterator[Session]`.
- `tests/conftest.py` fixture `db: Session` — `TEST_DATABASE_URL`에 `CREATE EXTENSION IF NOT EXISTS vector` + `Base.metadata.create_all` 1회, 테스트마다 트랜잭션 롤백.

- [ ] **Step 1: 실패하는 테스트**

```python
def test_raw_posting_unique_per_site(db):
    site = Site(name="사람인", base_domain="www.saramin.co.kr", list_url="https://www.saramin.co.kr/x")
    db.add(site); db.flush()
    db.add(RawPosting(site_id=site.id, source_id="1", url="u", raw_hash="h", status="fetched", crawl_status="ok"))
    db.add(RawPosting(site_id=site.id, source_id="1", url="u", raw_hash="h", status="fetched", crawl_status="ok"))
    with pytest.raises(IntegrityError): db.flush()

def test_job_chunk_vector_roundtrip(db): ...  # 1024 길이 벡터 저장 후 읽어 길이 1024
```

- [ ] **Step 2:** `docker compose up -d db && uv run pytest tests/test_models.py -v` → FAIL
- [ ] **Step 3:** 모델 구현 + Alembic `0001_init`(확장, 전 테이블, 스펙 §4 인덱스. HNSW는 Task 12)
- [ ] **Step 4:** `uv run pytest tests/test_models.py -v` → PASS, `uv run alembic upgrade head` 성공
- [ ] **Step 5: Commit** `feat(db): models and initial migration`

---

### Task 3: 크롤링 규칙 + 페이지 캐시

**Files:**
- Create: `backend/src/jobda/crawl/rules.py`, `backend/src/jobda/crawl/cache.py`, `backend/tests/test_rules.py`, `backend/tests/test_cache.py`

**Interfaces:**
- Produces:
  - `@dataclass(frozen=True) SiteConfig(id: int, name: str, base_domain: str, list_url: str, request_delay_sec: float, max_requests_per_run: int, cache_ttl_hours: int)` + `SiteConfig.from_model(site: Site) -> SiteConfig`
  - 예외: `CrawlBlocked(reason: str)`, `RequestBudgetExceeded`, `RobotsDisallowed(url: str)`, `DomainNotAllowed(url: str)`
  - `class CrawlPolicy(site: SiteConfig, robots_txt: str | None, clock: Callable[[], float] = time.monotonic, sleep: Callable[[float], None] = time.sleep)`
    - `before_request(url: str) -> None`: 도메인 검사 → robots 검사(`urllib.robotparser`, UA `"*"`) → 예산 검사 → 마지막 요청 이후 `request_delay_sec`이 안 지났으면 남은 시간만큼 `sleep`
    - `check_page(html: str, title: str) -> None`: 캡차/차단 감지 시 `CrawlBlocked`. 감지 문자열(대소문자 무시): `"captcha"`, `"recaptcha"`, `"자동입력 방지"`, `"access denied"`, `"too many requests"`, `"403 forbidden"`
    - `requests_made: int`
  - `class PageCache(root: Path, ttl_hours: int, now: Callable[[], float] = time.time)`: `get(url) -> str | None`(TTL 지나면 None), `put(url, html) -> Path`, `put_bytes(url, data, suffix) -> Path`. 파일명 = `sha1(url)`.

- [ ] **Step 1: 실패하는 테스트** (가짜 clock/sleep 사용)

```python
def test_waits_between_requests():
    slept = []; t = [0.0]
    p = CrawlPolicy(site(delay=3.0), None, clock=lambda: t[0], sleep=slept.append)
    p.before_request("https://www.saramin.co.kr/a"); t[0] = 1.0
    p.before_request("https://www.saramin.co.kr/b")
    assert slept == [pytest.approx(2.0)]

def test_other_domain_rejected(): ...   # https://evil.com → DomainNotAllowed
def test_robots_disallow(): ...         # robots "Disallow: /zf_user/jobs/relay" → RobotsDisallowed
def test_budget(): ...                  # max 2 → 3번째 RequestBudgetExceeded
def test_captcha_detected(): ...        # html에 "reCAPTCHA" → CrawlBlocked
def test_cache_ttl(): ...               # put 후 25시간 경과 → get None
```

- [ ] **Step 2:** `uv run pytest tests/test_rules.py tests/test_cache.py -v` → FAIL
- [ ] **Step 3:** 구현
- [ ] **Step 4:** 같은 명령 → PASS
- [ ] **Step 5: Commit** `feat(crawl): policy rules and page cache`

---

### Task 4: XPath 유틸 + 공고 ID 추출

**Files:**
- Create: `backend/src/jobda/crawl/xpath.py`, `backend/tests/test_xpath.py`

**Interfaces:**
- Produces:
  - `apply_xpath(html: str, xpath: str) -> list[str]`: lxml.html로 평가. 결과가 요소면 `text_content()`를 공백 정리(연속 공백 → 1칸, strip), 속성/문자열이면 그대로 strip. 빈 문자열 제외.
  - `extract_links(html: str, xpath: str, base_url: str) -> list[str]`: xpath가 `<a>`를 가리키면 `@href`, 절대 URL로 변환, 순서 유지 중복 제거.
  - `extract_source_id(url: str, site_name: str) -> str`: 사람인 `rec_idx=(\d+)`, 잡코리아 `/Recruit/GI_Read/(\d+)` (`TODO(verify-docs)`: 실제 URL로 Task 21에서 확인). 실패 시 `sha1(url)[:16]`.

- [ ] **Step 1: 실패하는 테스트**

```python
def test_text_normalized():
    assert apply_xpath("<div><h1> 백엔드\n  개발자 </h1></div>", "//h1") == ["백엔드 개발자"]

def test_links_absolute_and_deduped():
    html = '<a class="t" href="/zf_user/jobs/relay/view?rec_idx=1">x</a><a class="t" href="/zf_user/jobs/relay/view?rec_idx=1">x</a>'
    assert extract_links(html, "//a[@class='t']", "https://www.saramin.co.kr/list") == \
        ["https://www.saramin.co.kr/zf_user/jobs/relay/view?rec_idx=1"]

def test_source_ids():
    assert extract_source_id("https://www.saramin.co.kr/zf_user/jobs/relay/view?rec_idx=4821", "사람인") == "4821"
    assert extract_source_id("https://www.jobkorea.co.kr/Recruit/GI_Read/4471932?x=1", "잡코리아") == "4471932"
    assert len(extract_source_id("https://x/y", "사람인")) == 16
```

- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS
- [ ] **Step 5: Commit** `feat(crawl): xpath helpers and source id`

---

### Task 5: 브라우저 드라이버 (Fake + Selenium) + 워커 이미지

**Files:**
- Create: `backend/src/jobda/crawl/browser.py`, `docker/worker.Dockerfile`, `backend/tests/test_browser.py`
- Modify: `docker-compose.yml` (worker 서비스, `shm_size: 1gb`, `../data` 마운트)

**Interfaces:**
- Produces:
  - `class BrowserDriver(Protocol)`: `open(url: str) -> None`, `wait_for(xpath: str, timeout_sec: float) -> bool`, `page_source() -> str`, `title() -> str`, `current_url() -> str`, `fetch_bytes(url: str) -> bytes`, `close() -> None`
  - `class FakeDriver(pages: dict[str, str], files: dict[str, bytes] | None = None)`: `open` 기록(`opened: list[str]`), 없는 URL은 `KeyError`, `wait_for`는 현재 페이지에 xpath 결과가 있으면 True
  - `class SeleniumDriver(headless: bool = True, page_load_timeout: float = 20)`: Chromium(`--headless=new`, `--no-sandbox`, `--disable-dev-shm-usage`, 창 1280×800). `wait_for`는 `WebDriverWait` + `presence_of_element_located((By.XPATH, ...))`, 타임아웃이면 False. `fetch_bytes`는 브라우저 쿠키를 넘긴 `httpx.get`.
  - `make_driver(kind: Literal["fake","selenium"], **kw) -> BrowserDriver`
- worker 이미지: `python:3.12-slim` + `apt-get install chromium chromium-driver fonts-noto-cjk`.

- [ ] **Step 1: 실패하는 테스트** — FakeDriver: `open` 후 `page_source`, 없는 URL `KeyError`, `wait_for` 참/거짓. Selenium은 `@pytest.mark.live`로 `about:blank` 열기 1개.
- [ ] **Step 2:** `uv run pytest tests/test_browser.py -v -m "not live"` → FAIL
- [ ] **Step 3:** 구현
- [ ] **Step 4:** → PASS. `docker compose build worker && docker compose run --rm worker uv run pytest tests/test_browser.py -m live` → PASS
- [ ] **Step 5: Commit** `feat(crawl): browser drivers and worker image`

---

### Task 6: 크롤러 (첫 페이지 목록 → 상세 → raw_postings)

**Files:**
- Create: `backend/src/jobda/crawl/crawler.py`, `backend/tests/fixtures/html/{saramin_list.html,saramin_detail_1.html,saramin_detail_2.html,jobkorea_list.html,jobkorea_detail_1.html}`, `backend/seeds/sites.json`, `backend/tests/test_crawler.py`

픽스처는 두 사이트의 구조를 흉내 낸 **합성 HTML**이다(목록: 공고 링크 3개 + 상단 추천 영역에 같은 공고 링크 1개 중복, 상세: 회사·제목·등록일·마감일·본문, detail_2는 본문 이미지 1개).

**Interfaces:**
- Consumes: `SiteConfig`, `CrawlPolicy`, `PageCache`, `BrowserDriver`, `extract_links`, `extract_source_id`, 모델 `Site`, `CrawlPattern`, `RawPosting`
- Produces:
  - `@dataclass CrawlResult(listed: int, fetched: int, unchanged: int, skipped_robots: int, errors: int, blocked: str | None)`
  - `crawl_site(db: Session, site: Site, driver: BrowserDriver, policy: CrawlPolicy, cache: PageCache, run_id: int) -> CrawlResult`
    1. 활성 `list` 패턴의 `job_link` xpath로 `site.list_url` 열기 → `wait_for(job_link, 10)`. False거나 링크 0개면 `CrawlResult(errors=1, ...)` + 예외 `ListPatternEmpty`를 단계 실패로 올림
    2. 링크마다 `source_id` 추출 → 중복 source_id 제거
    3. 캐시 적중이면 요청 생략. 아니면 `before_request` → `open` → `check_page` → HTML·이미지(상세 패턴 `body_images` xpath의 `@src`) 저장
    4. `RawPosting` upsert: 새로 → `status="fetched"`; 기존이고 `raw_hash` 다름 → `status="fetched"`로 되돌림; 같음 → `unchanged += 1`
    5. `RobotsDisallowed` → `crawl_status="skipped_robots"` 행 저장 후 계속, `CrawlBlocked` → `blocked=reason` 후 즉시 종료, `RequestBudgetExceeded` → 종료
  - `load_seed_sites(db: Session, path: Path) -> list[Site]` (`seeds/sites.json`: 사이트 2개 + list/detail 패턴. 패턴 XPath는 픽스처용 값으로 시작하고 Task 21에서 실제 사이트 값으로 교체)

- [ ] **Step 1: 실패하는 테스트**

```python
def test_first_page_crawl(db, fake_saramin):  # FakeDriver + 픽스처
    r = crawl_site(db, site, driver, policy, cache, run_id)
    assert (r.listed, r.fetched, r.errors) == (3, 3, 0)          # 중복 링크는 1번만
    assert db.scalar(select(func.count()).select_from(RawPosting)) == 3

def test_rerun_unchanged(db, fake_saramin): ...      # 두 번째 실행 fetched 0, unchanged 3
def test_changed_html_resets_status(db, fake_saramin): ...  # 상세 HTML 바꾸고 캐시 비우면 status "fetched"
def test_list_not_rendered(db): ...                  # wait_for False → ListPatternEmpty
def test_blocked_stops(db): ...                      # 2번째 상세에 captcha → blocked 설정, fetched 1
def test_images_saved(db, fake_saramin): ...         # detail_2의 image_paths 길이 1, 파일 존재
```

- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS
- [ ] **Step 5: Commit** `feat(crawl): first-page crawler with upsert`

---

### Task 7: 파이프라인 runner + CLI

**Files:**
- Create: `backend/src/jobda/pipeline/{runner.py,steps.py,cli.py}`, `backend/tests/test_runner.py`

**Interfaces:**
- Produces:
  - `@dataclass StepResult(in_count: int, out_count: int, failed_count: int = 0, skipped_count: int = 0, cost_usd: float | None = None, meta: dict = field(default_factory=dict))`
  - `StepFn = Callable[[Session, PipelineRun, "Deps"], StepResult]`
  - `@dataclass Deps(settings: Settings, driver_factory: Callable[[], BrowserDriver], ocr: OCREngine, llm: LLMClient, embedder: Embedder)` + `build_deps(settings) -> Deps` (Fake/실제 선택). 이 Task에서는 ocr/llm/embedder 필드를 `Any`로 두고 Task 8·10·12에서 타입 지정.
  - `run_pipeline(db: Session, steps: list[str], deps: Deps, trigger: Literal["manual","schedule"] = "manual") -> PipelineRun`: `STEP_REGISTRY: dict[str, StepFn]` 순서대로 실행, 단계마다 `PipelineStepRun`(duration_ms 포함) 커밋. 단계 예외는 `failed_count`에 반영하지 않고 step 행 `meta.error`에 남기고 run `status="failed"`로 중단. 실패 건이 있으면 `"partial"`, 아니면 `"success"`.
  - `steps.py`: `crawl_step` (활성 사이트마다 `crawl_site`, `meta={"by_site": {name: fetched}, "listed": n, "blocked": {...}}`). 이후 Task에서 `parse_step`, `dedup_step`, `refine_step`, `index_step` 추가.
  - CLI(Typer): `jobda seed`, `jobda crawl --site saramin|jobkorea|all`, `jobda run-all`, `jobda run --steps parse,dedup`
- 사이트 키 매핑: `saramin` → `사람인`, `jobkorea` → `잡코리아`.

- [ ] **Step 1: 실패하는 테스트** — 가짜 step 2개(성공 / 실패 건 있음)로 `run_pipeline` → step 행 2개, run `status="partial"`; 예외 step → `"failed"`, 다음 step 실행 안 됨.
- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS
- [ ] **Step 5: Commit** `feat(pipeline): runner, crawl step, cli`

---

### Task 8: 파싱 + OCR

**Files:**
- Create: `backend/src/jobda/parse/{extractor.py,step.py}`, `backend/src/jobda/parse/ocr/{base.py,fake.py,paddle.py}`, `backend/tests/test_parse.py`
- Modify: `pipeline/steps.py` (`parse_step` 등록), `pyproject.toml` (paddle extra)

**Interfaces:**
- Produces:
  - `REQUIRED_FIELDS = ("company", "title")`, `TEXT_FIELDS = ("company","title","posted_at","deadline","body")`, 이미지 필드 `"body_images"`
  - `extract_fields(html: str, fields: dict[str, str]) -> tuple[dict[str, str], list[str]]`: 텍스트 필드는 `apply_xpath` 결과를 줄바꿈으로 합침. 값이 비면 missing에 추가. `body_images`는 제외(크롤 단계에서 저장됨).
  - `@dataclass OCRResult(text: str, confidence: float)`, `class OCREngine(Protocol): name: str; def extract(self, image: bytes) -> OCRResult`
  - `FakeOCR(texts: dict[str, str] | None = None)`: `sha1(image)`로 찾고 없으면 `OCRResult("", 0.0)`. `PaddleOCREngine(lang="korean")`.
  - `parse_step`: `status="fetched"`이고 `crawl_status="ok"`인 raw마다 → `ParsedPosting`(fields, missing_fields, text_from_ocr(이미지들 OCR 결과 이어붙임), ocr_engine, ocr_confidence 평균) → `status="parsed"`. 필수 필드 누락 → `status="failed"`, `error="missing: company"`. `skipped_robots` raw는 건너뛰고 `skipped_count`.

- [ ] **Step 1: 실패하는 테스트** — 픽스처 detail_1 → fields에 company·title·deadline, missing `[]`; 필수 누락 HTML → failed; detail_2 + FakeOCR 매핑 → `text_from_ocr` 채워짐; 재실행 시 이미 parsed는 처리 안 함.
- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS
- [ ] **Step 5:** worker 컨테이너에서 PaddleOCR 한국어 인식 확인(`@pytest.mark.live`, `fonts-noto-cjk`로 렌더링한 "백엔드 개발자" 이미지 → 결과에 "백엔드" 포함). 실패하면 EasyOCR 엔진으로 바꾸고 보고.
- [ ] **Step 6: Commit** `feat(parse): pattern field extraction and OCR`

---

### Task 9: 중복 판별 + 지역 정규화

**Files:**
- Create: `backend/src/jobda/refine/{dedup.py,regions.py}`, `data/ref/regions.csv`, `data/ref/region_aliases.csv`, `backend/tests/test_dedup.py`, `backend/tests/test_regions.py`
- Modify: `pipeline/steps.py` (`dedup_step`)

**Interfaces:**
- Produces:
  - `normalize_text(s: str) -> str`: NFKC, 소문자, 공백·구두점 제거
  - `content_hash(company: str, title: str, body: str, ocr: str) -> str`: 네 값을 normalize 후 `"\x1f"`로 이어 sha256
  - `dedup_step`: `parsed` raw마다 hash → `ParsedPosting.norm_text_hash`. 같은 해시를 가진 더 이른 raw(같은 사이트든 다른 사이트든)가 있으면 `status="duplicate"`, `duplicate_of`. 아니면 상태 유지(`parsed`).
  - `class RegionNormalizer`: `from_csv(regions: Path, aliases: Path) -> RegionNormalizer`, `normalize(text: str) -> tuple[str | None, str | None]` (sido, sigungu). 순서: 별칭 사전 → "서울 강남구"/"서울특별시 강남구" 형태 → 시/도만 → 실패 `(None, None)`.
  - `regions.csv`: `sido,sigungu` (행정표준코드관리시스템 법정동코드 기준, 파일 첫 줄 `# source: ..., as of: YYYY-MM-DD`). `region_aliases.csv`: `alias,sido,sigungu` 초안 50개(강남·판교·여의도·구디·성수 등) → **사용자 검토 요청 보고**.

- [ ] **Step 1: 실패하는 테스트**

```python
def test_hash_ignores_spacing():
    assert content_hash("A사", "백엔드 개발자", "본문", "") == content_hash("a사", "백엔드  개발자!", "본 문", "")

def test_regions():
    n = RegionNormalizer.from_csv(REGIONS, ALIASES)
    assert n.normalize("판교") == ("경기", "성남시 분당구")
    assert n.normalize("서울특별시 강남구 테헤란로") == ("서울", "강남구")
    assert n.normalize("서울 전체") == ("서울", None)
    assert n.normalize("화성(행성)") == (None, None)

def test_dedup_step_marks_later_copy(db): ...  # 같은 내용 raw 2개 → 두 번째 duplicate, duplicate_of=첫 번째
```

- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS
- [ ] **Step 5: Commit** `feat(refine): dedup before LLM and region normalizer`

---

### Task 10: LLM 클라이언트 (Fake + OpenAI)

**Files:**
- Create: `backend/src/jobda/llm/{base.py,fake.py,openai_client.py}`, `backend/tests/test_llm.py`

**Interfaces:**
- Produces:
  - `T = TypeVar("T", bound=BaseModel)`; `@dataclass LLMResult(Generic[T]): value: T; cost_usd: float; latency_ms: int; model: str`
  - 예외 `LLMRefusal(message: str)`, `LLMError(kind: str, status: int | None)`
  - `class LLMClient(Protocol): def structured(self, system: str, user: str, schema: type[T]) -> LLMResult[T]`
  - `FakeLLM(handler: Callable[[str, str, type[BaseModel]], BaseModel])`: cost 0, latency 0, model `"fake"`
  - `OpenAIClient(api_key: str, model: str, price_in: float, price_out: float)`: `chat.completions.parse(model, messages=[system, user], response_format=schema)` (SDK 버전에 따라 `client.beta.chat.completions.parse` — 설치 버전으로 확인). `message.refusal` → `LLMRefusal`, `parsed` 없음 → `LLMError("no_parsed", None)`. SDK 예외는 이름·상태만 로그하고 `LLMError(type(e).__name__, status)`. 비용 = `usage.prompt_tokens/1e6*price_in + usage.completion_tokens/1e6*price_out`.
  - `make_llm(settings) -> LLMClient`

- [ ] **Step 1: 실패하는 테스트** — FakeLLM 반환값·cost 0; OpenAIClient는 `openai` 클라이언트를 가짜 객체로 주입(`client=` 키워드 인자 허용)해 refusal → `LLMRefusal`, usage 1,000,000/0 → cost `2.5`.
- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS
- [ ] **Step 5: Commit** `feat(llm): structured output client with fake`

---

### Task 11: 정제 스키마 + 프롬프트 + refine 단계

**Files:**
- Create: `backend/src/jobda/refine/{schema.py,openai_schema.py,prompts.py,refiner.py}`, `backend/tests/test_refine.py`
- Modify: `pipeline/steps.py` (`refine_step`)

**Interfaces:**
- Consumes: `LLMClient`, `RegionNormalizer`, `ParsedPosting`
- Produces:
  - `schema.JobPosting` (도메인): `company: str`, `title: str`, `job_category: str`, `location_text: str | None`, `career_type: Literal["신입","경력","무관"]`, `career_min: int | None`, `career_max: int | None`, `education: str | None`, `employment_type: str | None`, `salary_text: str | None`, `required_skills: list[str] = []`, `preferred_skills: list[str] = []`, `responsibilities: str = ""`, `requirements: str = ""`, `preferences: str = ""`, `deadline: date | None`. 필드마다 `description`.
  - `openai_schema.JobPostingLLM`: 같은 필드, **기본값 없음, 전부 required, 없을 수 있는 값은 `X | None`**, deadline은 `str | None`("YYYY-MM-DD"). `to_domain(x: JobPostingLLM) -> JobPosting` (날짜 파싱 실패 → None).
  - `prompts.REFINE_PROMPT_VERSION = "v1"`, `SYSTEM_V1`(원문에 없는 정보는 null, 추측 금지, 스킬 정규화 예 "파이썬"→"Python", "자바"→"Java", "스프링"→"Spring"), `build_user_prompt(fields: dict[str,str], ocr_text: str) -> str`. 베이스라인 `"v0-baseline"`(규칙 없는 한 줄 지시)도 둔다.
  - `refine_one(llm: LLMClient, parsed: ParsedPosting, version: str = "v1", max_retries: int = 2) -> tuple[JobPosting, float]` (비용 합계). 검증 실패 시 에러 문자열을 user 프롬프트 끝에 붙여 재시도.
  - `refine_step`: `parsed` 상태 raw마다 → `Job` upsert(`raw_id` unique, 지역은 `RegionNormalizer`로 sido/sigungu, `source_url`=raw.url, `refine_model`, `refine_prompt_version`) → `status="refined"`. `LLMRefusal`/재시도 소진 → `failed`. `StepResult.cost_usd` 합계, `meta.avg_latency_ms`.

- [ ] **Step 1: 실패하는 테스트**

```python
def test_llm_schema_is_strict_compatible():
    schema = JobPostingLLM.model_json_schema()
    assert set(schema["required"]) == set(schema["properties"])
    assert all("default" not in p for p in schema["properties"].values())

def test_retry_then_success(): ...   # FakeLLM 첫 응답 career_type="인턴"(검증 실패) → 두 번째 정상 → 성공, 호출 2회, 두 번째 user 프롬프트에 에러 문구 포함
def test_refine_step_creates_job(db): ...  # parsed 1건 → Job 1건, location_sido "서울", status refined
def test_refusal_marks_failed(db): ...
```

- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS
- [ ] **Step 5: Commit** `feat(refine): schemas, prompt v1, refine step`

---

### Task 12: 청킹 + 임베딩 + 인덱싱

**Files:**
- Create: `backend/src/jobda/index/{chunker.py,embedder.py,indexer.py}`, `backend/alembic/versions/0002_hnsw.py`, `backend/tests/test_index.py`
- Modify: `pipeline/steps.py` (`index_step`)

**Interfaces:**
- Produces:
  - `@dataclass Chunk(chunk_type: Literal["summary","responsibilities","requirements","preferences"], content: str)`
  - `chunk_job(job: Job) -> list[Chunk]`: summary = `f"{company} | {title} | {job_category} | {sido} {sigungu} | {career_type} | 필수: {', '.join(required_skills)}"`, 나머지는 해당 텍스트가 비어 있지 않을 때만
  - `class Embedder(Protocol): name: str; dim: int; def embed(self, texts: list[str]) -> list[list[float]]`
  - `FakeEmbedder(dim=1024)`: **토큰 해시 백오브워즈**(공백 기준 토큰마다 `sha256(token) % dim` 위치에 +1 후 L2 정규화). 결정적이고, 같은 단어를 공유하는 텍스트끼리 가까워져 검색 테스트가 의미 있게 동작한다. 토큰이 없으면 0번 위치 1.0.
  - `BgeM3Embedder(batch_size=16)`: `SentenceTransformer("BAAI/bge-m3")`, `normalize_embeddings=True`
  - `make_embedder(settings) -> Embedder`
  - `index_step`: `refined` raw의 Job마다 기존 `JobChunk` 삭제 → 청크 생성·임베딩(배치) → 저장(`embed_model`) → `status="indexed"`. `meta.chunks`.
  - 마이그레이션 `0002`: `CREATE INDEX ix_job_chunks_embedding ON job_chunks USING hnsw (embedding vector_cosine_ops)`

- [ ] **Step 1: 실패하는 테스트** — 빈 preferences 공고 → 청크 3개; FakeEmbedder 결정성·차원 1024·노름 1; `index_step` 후 청크 수 일치·status indexed; 재실행 시 청크 중복 없음.
- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS. `uv run jobda run-all`(Fake 전부)로 픽스처가 indexed까지 가는지 확인하려면 `seed --fixtures` 옵션으로 FakeDriver를 쓰게 한다.
- [ ] **Step 5: Commit** `feat(index): chunking, embedders, hnsw`

---

### Task 13: 검색 (필터 + 벡터 + 키워드 + RRF)

**Files:**
- Create: `backend/src/jobda/search/{filters.py,vector.py,keyword.py,hybrid.py}`, `backend/tests/test_search.py`

**Interfaces:**
- Produces:
  - `@dataclass SearchFilters(sido: str | None = None, sigungu: str | None = None, career_years: int | None = None, employment_type: str | None = None, today: date | None = None)`
  - `apply_filters(stmt: Select, f: SearchFilters) -> Select`: 지역 일치; `career_years`가 0이면 `career_type in ("신입","무관")`, n>0이면 `career_type in ("경력","무관")` AND (`career_min is null or career_min <= n`); 마감: `deadline is null or deadline >= today`
  - `@dataclass Hit(job_id: int, score: float)`
  - `vector_search(db, query_vec: list[float], f: SearchFilters, k: int = 20) -> list[Hit]`: 청크 거리로 정렬 후 공고별 최고점만. 트랜잭션 안에서 `SET LOCAL hnsw.iterative_scan = relaxed_order` 시도(pgvector < 0.8이면 무시). 결과가 k 미만이면 `LIMIT`을 `k*10`으로 늘려 한 번 재시도.
  - `keyword_search(db, skills: list[str], f: SearchFilters, k: int = 20) -> list[Hit]`: `required_skills && :skills`(대소문자 무시: 저장·질의 모두 정규화된 표기 사용), 점수 = 겹친 개수
  - `rrf_merge(lists: list[list[Hit]], k: int = 60, top: int = 20) -> list[Hit]`
  - `hybrid_search(db, embedder, query: str, skills: list[str], f: SearchFilters, k: int = 20) -> list[Hit]`

- [ ] **Step 1: 실패하는 테스트**

```python
def test_filter_excludes_other_region_and_expired(db, jobs): ...   # 강남 신입 필터 → 다른 지역·마감 지난 공고 0건
def test_null_deadline_included(db, jobs): ...                     # 상시채용(deadline None) 포함
def test_strict_filter_still_returns(db, many_jobs): ...           # 공고 200개 중 조건 맞는 3개가 거리상 하위 → 3개 모두 반환 (결과 부족 재현)
def test_rrf_order():
    a, b = [Hit(1,.9), Hit(2,.8)], [Hit(2,3), Hit(3,2)]
    assert [h.job_id for h in rrf_merge([a, b])] == [2, 1, 3]
```

- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS
- [ ] **Step 5: Commit** `feat(search): filters, vector, keyword, rrf`

---

### Task 14: 라우터 + 조건 추출 + FAQ

**Files:**
- Create: `backend/src/jobda/chat/{router.py,slots.py,faq.py}`, `data/faq/faq.yaml`, `backend/tests/test_router_slots_faq.py`
- Modify: `pipeline/cli.py` (`jobda faq load`)

**Interfaces:**
- Produces:
  - `Route = Literal["recommend","faq","smalltalk","out_of_scope"]`; `@dataclass RouteDecision(route: Route, confidence: float, router_name: str, latency_ms: int)`
  - `class Router(Protocol): def route(self, message: str, history: list[dict]) -> RouteDecision`
  - `LLMRouter(llm: LLMClient)`: 스키마 `RouteOut(route: Route, confidence: float)`, `router_name="llm"`
  - `class Slots(BaseModel)`: `job_category: str | None`, `location: str | None`, `career_years: int | None`, `skills: list[str]`, `employment_type: str | None` (+ strict용 `SlotsLLM`)
  - `extract_slots(llm, message: str, prev: Slots) -> Slots`: 새 값이 있으면 덮고 skills는 합집합
  - `Slots.is_searchable() -> bool`: `job_category` 또는 `skills`가 있음
  - `faq.yaml`: `- question: / answer: / tags: []` 형식, 예시 5개(신입 지원 서류, 공고 마감 의미, 데이터 출처, 추천 기준, 저장한 공고 위치) → **나머지 15~25개는 사용자가 작성**한다고 보고
  - `load_faq(db, path, embedder) -> int`, `search_faq(db, embedder, question: str, min_score: float = 0.6) -> FaqItem | None`

- [ ] **Step 1: 실패하는 테스트** — FakeLLM으로 LLMRouter 결과 전달; `extract_slots` 누적(1턴 "강남" → 2턴 "백엔드 신입" → location·job_category·career_years=0 모두 유지); `is_searchable` False("아무거나"); FAQ 로드 후 같은 질문은 찾고, 무관한 질문은 None.
- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS
- [ ] **Step 5: Commit** `feat(chat): llm router, slots, faq`

---

### Task 15: 대화 서비스 + 지어낸 공고 차단 + 비용 한도

**Files:**
- Create: `backend/src/jobda/chat/{guard.py,budget.py,service.py}`, `backend/tests/test_chat_service.py`

**Interfaces:**
- Consumes: `Router`, `extract_slots`, `RegionNormalizer`, `hybrid_search`, `search_faq`, `LLMClient`, `Embedder`
- Produces:
  - `filter_answer_ids(answer_ids: list[int], retrieved_ids: list[int]) -> list[int]` (순서 유지, 검색 결과에 없는 ID 제거)
  - `class BudgetGuard(db, limit_usd: float)`: `spent_today() -> float`(오늘 `chat_logs.cost_usd` + 오늘 `pipeline_step_runs.cost_usd`), `allow() -> bool`
  - `class AnswerOut(BaseModel)`: `answer_text: str`, `job_ids: list[int]`, `reasons: list[ReasonOut]` (`ReasonOut(job_id: int, reason: str)` — strict 호환을 위해 dict 대신 list)
  - `@dataclass JobCardData(job: Job, reason: str, matched_skills: list[str])`
  - `@dataclass ChatResult(answer: str, route: Route, slots: Slots, cards: list[JobCardData], chat_log_id: int)`
  - `class ChatService(db, router, llm, embedder, regions, budget)`: `handle(session_id: str, message: str, history: list[dict], prev_slots: Slots | None) -> ChatResult`
    - recommend: 슬롯 → `is_searchable()` 아니면 되묻기(검색·답변 LLM 호출 없음, 고정 문구 `"어떤 직무나 기술을 찾으시는지 알려주시면 맞는 공고를 찾아볼게요."`) → 지역 정규화 → `hybrid_search` → 0건이면 고정 문구 `"조건에 맞는 공고를 찾지 못했어요. 지역이나 경력 조건을 조금 넓혀 볼까요?"` + 카드 0 → 있으면 상위 `5`개 공고 요약을 근거로 `AnswerOut` 생성 → `filter_answer_ids` → 카드
    - 예산 초과(`allow()` False): recommend는 답변 LLM 없이 검색 상위 5개 카드 + `"지금은 간단 모드로 검색 결과만 보여드려요."`, 그 외 route는 `"지금은 사용량이 많아 잠시 후 다시 시도해 주세요."`
    - faq: `search_faq` 결과 answer, 없으면 `"관련 안내를 찾지 못했어요."`
    - smalltalk: LLM 한 문장 답, out_of_scope: `"잡다는 채용공고 추천만 도와드려요."`
    - 매 호출 `ChatLog` 저장(route, confidence, router_name, slots, retrieved_job_ids, answer_job_ids, latency_ms 단계별, cost_usd)

- [ ] **Step 1: 실패하는 테스트**

```python
def test_asks_back_without_job_or_skill(svc): ...          # "아무거나 추천해줘" → 고정 되묻기, cards []
def test_no_results_no_hallucination(svc_empty_db): ...     # 0건 → 고정 문구, LLM 답변 호출 0회
def test_invented_id_dropped(svc): ...                      # FakeLLM이 job_ids=[실제, 99999] → 카드 1개
def test_budget_exceeded_cards_only(svc_over_budget): ...   # 답변 LLM 호출 0, 카드 ≤5
def test_routes(svc): ...                                   # faq / smalltalk / out_of_scope 각 응답, chat_logs 4행
```

- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS
- [ ] **Step 5: Commit** `feat(chat): service with guard and budget`

---

### Task 16: 공개 API + 이벤트

**Files:**
- Create: `backend/src/jobda/api/{main.py,deps.py,schemas.py,public.py}`, `docker/api.Dockerfile`, `backend/tests/test_api_public.py`
- Modify: `docker-compose.yml` (api 서비스, 포트 8000)

**Interfaces:**
- Produces (Pydantic 응답 스키마, `schemas.py`):
  - `ChatRequest(session_id: str (UUID 형식), message: str (1~1000자), history: list[ChatTurn] (최대 20), slots: SlotsView | None)`
  - `JobCard(id, company, title, location: str, career_label: str, employment_type: str | None, deadline: date | None, d_day: int | None, skills: list[str], matched_skills: list[str], reason: str, source_url: str)`
  - `ChatResponse(answer: str, route: str, slots: SlotsView, jobs: list[JobCard], chat_log_id: int)` — 다음 턴에 프론트가 `slots`를 그대로 돌려보낸다
  - `PopularJob(id, company, title, location, deadline, count)`
  - `EventIn(session_id: str, type: EventType, job_id: int, chat_log_id: int | None)`
- 엔드포인트(`public.py`, prefix `/api`): `POST /chat`, `GET /jobs/{id}`, `GET /jobs/popular?days=7&limit=3` (`impression` 기준 집계), `POST /events` (204), `GET /health` (`{"ok": true, "db": true}`)
- `deps.py`: `get_db`, `get_chat_service`, `require_admin`(헤더 `X-Admin-Token` == `settings.admin_token`, 아니면 401 — 배포 시 Access JWT 검증으로 교체할 단일 지점)
- `main.py`: `create_app() -> FastAPI`, CORS `settings.cors_origins`, 라우터 `public`, `admin`(Task 17)
- `career_label`: `신입` / `경력 N년+` / `경력무관`; `d_day`: 마감일 - 오늘(없으면 None)

- [ ] **Step 1: 실패하는 테스트** (TestClient + Fake 의존성) — `/api/chat` 추천 응답에 jobs·slots; 잘못된 session_id 422; 1001자 422; `/api/events` 204 후 events 1행; `/api/jobs/popular` impression 많은 순; `/api/health`.
- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS, `docker compose up -d api` 후 `curl localhost:8000/api/health`
- [ ] **Step 5: Commit** `feat(api): public chat, jobs, events`

---

### Task 17: 관리자 API

**Files:**
- Create: `backend/src/jobda/api/admin.py`, `backend/tests/test_api_admin.py`

**Interfaces:**
- 모든 라우트 `Depends(require_admin)`, prefix `/api/admin`
- 응답 스키마(`schemas.py`에 추가):
  - `Overview(date: date, kpis: Kpis, by_site: dict[str, int], steps: list[StepView], daily: list[DailyCount], last_run: RunView | None)`
  - `Kpis(collected: int, refined: int, stored: int, failed: int, searchable: int, total_jobs: int)` — 해당 날짜 run들의 step 합계. `searchable` = deadline null 또는 오늘 이후인 jobs
  - `StepView(step: str, in_count, out_count, failed_count, skipped_count, duration_ms, cost_usd: float | None, status: Literal["done","partial","waiting"], meta: dict)`
  - `DailyCount(date: date, stored: int)` 최근 7일, 없는 날은 0
  - `RunView(id, trigger, started_at, finished_at, status)`
  - `Failure(raw_id: int, site: str, source_id: str, step: str, error: str)`
  - `Reactions(top_recommended: list[JobCount], top_clicked: list[JobClick], feedback: Feedback, routes: dict[str, int])` — `JobClick.ctr` = click_source / impression
- 엔드포인트: `GET /overview?date=`(기본 오늘), `GET /runs?limit=20`, `GET /runs/{id}`, `GET /failures?step=&date=`, `POST /failures/{raw_id}/retry`(status를 실패 직전 단계 입력 상태로 되돌림: parse 실패 → `fetched`, refine 실패 → `parsed`), `POST /pipeline/run`(백그라운드 스레드로 `run_pipeline(all)`, 실행 중이면 409), `GET /reactions?days=7`, `GET/POST/PUT /sites`, `GET /sites/{id}/patterns`, `PUT /sites/{id}/patterns/{page_type}`(새 version, 이전 비활성)

- [ ] **Step 1: 실패하는 테스트** — 토큰 없으면 401; run 없는 날짜 overview → 전부 0, `steps`는 5단계 모두 `"waiting"`, 500 아님; step 기록 후 kpis 합계 일치; daily 7개; retry 후 status 변경; 실행 중 409; 패턴 PUT 시 version 증가·활성 1개.
- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS
- [ ] **Step 5: Commit** `feat(api): admin overview, runs, failures, reactions, sites`

---

### Task 18: 웹 기반 (Next.js + 토큰 + API 클라이언트)

**Files:**
- Create: `web/` (create-next-app, App Router, TS, Tailwind, ESLint), `web/next.config.ts`(`output: "export"`), `web/tailwind.config.ts`(Global Constraints 색 토큰을 `bg`, `side`, `surface`, `line`, `ink`, `muted`, `accent`, `accent-ink`, `admin` 이름으로), `web/app/layout.tsx`(Noto Sans KR via `next/font/google`, `lang="ko"`), `web/lib/{types.ts,api.ts,session.ts,format.ts}`, `web/vitest.config.ts`, `web/tests/format.test.ts`

**Interfaces:**
- `types.ts`: Task 16·17 응답 스키마와 같은 이름·필드의 TS 타입
- `api.ts`: `API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000"`; `postChat(req): Promise<ChatResponse>`, `getPopular()`, `postEvent(e): Promise<void>`(실패해도 throw 안 함), `admin.getOverview(date?)`, `admin.getReactions(days)`, `admin.getFailures(step, date)`, `admin.retry(rawId)`, `admin.runNow()`, `admin.getSites()`, `admin.saveSite(s)` — admin 함수는 `X-Admin-Token: process.env.NEXT_PUBLIC_ADMIN_TOKEN` (로컬 전용, 배포 시 교체)
- `session.ts`: `getSessionId(): string` (localStorage `jobda.session`, 없으면 `crypto.randomUUID()`, localStorage 예외 시 메모리 값)
- `format.ts`: `dDayLabel(deadline: string | null, today: Date): string` → `"상시"` / `"오늘 마감"` / `"D-5"` / `"마감"`

- [ ] **Step 1: 실패하는 테스트**

```ts
test("dDayLabel", () => {
  const t = new Date("2026-11-06");
  expect(dDayLabel(null, t)).toBe("상시");
  expect(dDayLabel("2026-11-06", t)).toBe("오늘 마감");
  expect(dDayLabel("2026-11-11", t)).toBe("D-5");
  expect(dDayLabel("2026-11-01", t)).toBe("마감");
});
```

- [ ] **Step 2:** `cd web && npx vitest run` → FAIL / **Step 3:** 구현 / **Step 4:** → PASS, `npm run build` 성공
- [ ] **Step 5: Commit** `feat(web): scaffold, tokens, api client`

---

### Task 19: 사용자 화면

**Files:**
- Create: `web/app/page.tsx`, `web/components/user/{Sidebar,HomeView,Composer,ChatView,SlotTags,JobCard}.tsx`, `web/tests/JobCard.test.tsx`, `web/tests/ChatView.test.tsx`

시안 "사용자 · 첫 화면", "사용자 · 추천 대화"를 따른다.

**Interfaces / 동작:**
- `page.tsx`: 상태 `messages`, `slots`, `loading`. 첫 메시지 전에는 `HomeView`, 이후 `ChatView`. 최근 대화는 localStorage `jobda.chats`(제목 = 첫 질문 앞 20자) — 클릭 시 해당 대화 복원.
- `Sidebar`: 로고(과녁 아이콘 + "잡다"), 새 대화, 저장한 공고(localStorage `jobda.saved` 목록 패널), 내 조건(현재 `slots` 표시), 최근 대화, 게스트. 폭 < 768px이면 햄버거로 접힘.
- `HomeView`: 인사말 "어떤 일자리를 찾고 계세요?", `Composer`, 예시 칩 3개(클릭 시 바로 전송), "이번 주 많이 찾은 공고" 카드 3개(`getPopular`, 없으면 섹션 숨김).
- `Composer`: textarea(Enter 전송, Shift+Enter 줄바꿈, 빈 문자열 전송 안 함), 지역·경력 버튼은 현재 슬롯 값 표시(클릭 시 해당 문구를 입력창에 프리필), 이력서(+) 버튼은 `disabled` + `title="준비 중"`.
- `ChatView`: 사용자 말풍선 오른쪽, 답변 위에 `SlotTags`, 답변 텍스트, `JobCard` 목록. 대기 중 "공고를 찾는 중…" 표시.
- `JobCard`: 회사, 제목, `dDayLabel` 배지(마감 7일 이내 경고색), 지역·경력·고용형태, 스킬 칩(`matched_skills`는 포인트 테두리), 추천 이유, 원문 보기(`target="_blank" rel="noopener"`), 👍/👎/저장(아이콘 버튼 + `aria-label`). 마운트 시 `impression` 1회, 원문 클릭 `click_source`, 피드백·저장 이벤트.

- [ ] **Step 1: 실패하는 테스트**

```tsx
test("JobCard sends impression once and click on source", async () => {
  const post = vi.spyOn(api, "postEvent").mockResolvedValue();
  render(<JobCard job={job} chatLogId={1} />);
  expect(post).toHaveBeenCalledWith(expect.objectContaining({ type: "impression", job_id: job.id }));
  await user.click(screen.getByRole("link", { name: /원문 보기/ }));
  expect(post).toHaveBeenCalledWith(expect.objectContaining({ type: "click_source" }));
  expect(post).toHaveBeenCalledTimes(2);
});
test("상시채용 shows 상시", ...);            // deadline null → "상시"
test("ChatView shows slot tags and cards", ...);
```

- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS, `npm run build`
- [ ] **Step 5:** 수동 확인: `just up && just web` → `localhost:3000`에서 Fake 데이터로 질문 → 카드 표시, events 테이블에 impression 기록
- [ ] **Step 6: Commit** `feat(web): user chat screen`

---

### Task 20: 관리자 화면 (관제 · 사용자 반응 · 사이트)

**Files:**
- Create: `web/app/admin/page.tsx`, `web/app/admin/reactions/page.tsx`, `web/app/admin/sites/page.tsx`, `web/components/admin/{AdminHeader,KpiRow,PipelineGraph,StepPanel,DailyBars,ReactionLists}.tsx`, `web/tests/PipelineGraph.test.tsx`

시안 "관리자 · 파이프라인 관제"를 따른다.

**동작:**
- `AdminHeader`: 메뉴(파이프라인, 사이트, 사용자 반응; 수집 패턴·실행 기록·평가는 "준비 중" 비활성), 마지막 실행 상태, "지금 실행"(`admin.runNow`, 409면 "이미 실행 중" 토스트).
- `KpiRow`: 새로 수집 / 정제 완료 / DB 적재 / 실패 / 검색 가능 공고, 보조 줄에 사이트별 건수.
- `PipelineGraph`: 시작 노드 "크롤링 데이터"(collected, 사이트별) → 상세 수집(crawl) → 파싱·OCR → 중복 판별 → LLM 정제 → 임베딩·적재(index). 노드 = in → out, 통과율 막대, 상태 점(done 초록 `#6cc58a` / partial 노랑 `#e3b45a` / waiting 회색), 메타 한 줄. 노드 사이 연결선은 흐르는 점선 애니메이션(CSS `background-position` 키프레임 0.7s, 색 `#7b9bd1`), `prefers-reduced-motion`이면 정지. 노드 클릭 → 선택.
- `StepPanel`: 선택 단계 수치(StepView + meta), 실패 건(`admin.getFailures`), "실패 건 재시도"(건마다), 비용(refine).
- `DailyBars`: 최근 7일 적재, 오늘 막대 포인트 색.
- 5초 폴링(`setInterval`, 탭 숨김 시 중지).
- `reactions/page.tsx`: 기간(7/30일), 많이 추천된 공고, 많이 클릭된 공고(CTR), 피드백 비율 막대, 질문 유형 막대.
- `sites/page.tsx`: 사이트 표 + 편집 폼(이름, 도메인, 목록 URL, 사용 여부, 간격, 최대 요청, 캐시 TTL) + 활성 패턴 XPath를 읽기 전용으로 표시(편집은 2차 계획의 패턴 스튜디오).

- [ ] **Step 1: 실패하는 테스트** — `PipelineGraph`에 overview 픽스처 → 노드 6개 렌더, partial 단계 노란 점, 노드 클릭 시 `onSelect("refine")`; reduced-motion 환경에서 `.flow` 애니메이션 클래스 정지 스타일.
- [ ] **Step 2:** → FAIL / **Step 3:** 구현 / **Step 4:** → PASS, `npm run build`
- [ ] **Step 5:** 수동 확인: `jobda run-all`(Fake) 후 `/admin`에 수치·노드·실패 건 표시, "지금 실행" 동작
- [ ] **Step 6: Commit** `feat(web): admin pipeline, reactions, sites`

---

### Task 21: 실제 데이터 연결 + 검수용 시연 준비

**Files:**
- Modify: `backend/seeds/sites.json` (실제 XPath), `backend/src/jobda/crawl/xpath.py` (실제 URL 형식 확인 후 정규식), `README.md`(로컬 실행 방법만)

- [ ] **Step 1:** 사람인·잡코리아 실제 목록 첫 페이지 URL(예: 키워드 "개발자")과 상세 페이지를 브라우저 개발자도구로 열어 `job_link`, `company`, `title`, `posted_at`, `deadline`, `body`, `body_images` XPath를 작성 → `seeds/sites.json`. 본문이 iframe이면 `TODO`로 남기고 보고(2차 계획 패턴 스튜디오에서 처리).
- [ ] **Step 2:** 두 사이트 robots.txt 확인 결과를 보고. 금지 경로면 그 사이트는 `enabled=false`로 두고 보고.
- [ ] **Step 3:** `.env`에 `LLM_PROVIDER=openai`, `OPENAI_API_KEY`, `EMBEDDER=bge-m3`, `OCR_ENGINE=paddle` 설정 → `docker compose run --rm worker uv run jobda seed && uv run jobda run-all`
  Expected: 사이트별 첫 페이지 공고가 indexed, 관제 화면에 단계별 수치·비용 표시
- [ ] **Step 4:** `uv run pytest -m "not live"` 전부 PASS, `cd web && npx vitest run && npm run build` PASS, `ruff`·`mypy`·`eslint` 통과
- [ ] **Step 5:** 사용자에게 검수 요청: `localhost:3000`(사용자 화면), `localhost:3000/admin`(관제). 실제 수집 건수, 정제 비용, 알려진 한계(첫 페이지만, iframe 미처리 여부, 지역 별칭 검토 필요, FAQ 작성 필요)를 함께 보고
- [ ] **Step 6: Commit** `chore: real site patterns and local demo readme`
