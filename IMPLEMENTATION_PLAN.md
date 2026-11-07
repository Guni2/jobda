# 잡다 (JobDa) — 구현 플랜 v3

> **잡다**: "Job을 잡다". 크롤링한 채용공고로 만든 RAG 추천 서비스 + 파이프라인 관제 시스템.

> 이 문서는 Claude Code가 단계(Phase)별로 구현하기 위한 플랜입니다.
> **한 번에 한 Phase만 구현**하고, 각 Phase의 "완료 기준"을 모두 통과한 뒤 다음으로 넘어갑니다.
> 화면 시안: https://claude.ai/artifact/Y853vpYLqGnSPm1eXfh4CQ (사용자 첫 화면 / 추천 대화 / 파이프라인 관제 / 수집 패턴 등록)

---

## 0. 목적과 범위

### 0-1. 누구를 위한 프로젝트인가
- **1차 독자: 채용 면접관(AI/ML Engineer 포지션)**.
  - 이력서의 URL로 들어가 **사용자 화면**에서 직접 공고 추천을 받아본다.
  - **관리자 화면**(파이프라인 관제)은 면접 중 화면 공유로 보여주며 설명한다.
- 보여주려는 역량: 크롤링 수집 설계, OCR·LLM 정제, 검색/추천, 라우팅, 정량 평가, 운영(관제·배포).
- 개인 포트폴리오이며 서비스를 공개 운영하지 않는다. 수집 데이터는 외부에 재배포하지 않는다.

### 0-2. 성공 기준
1. 사용자 화면에서 로그인 없이 바로 질문하고, **실제 LLM이 미리 구축한 DB를 근거로** 공고를 추천한다. (1차 목표는 로컬에서 동작 → 사용자 검수. 공개 URL은 배포 결정 후)
2. 관리자 화면에서 오늘 몇 건을 수집·정제·적재했는지, 어디서 몇 건이 왜 빠졌는지, 사용자가 어떤 공고를 많이 추천받고 클릭했는지 보여줄 수 있다.
3. 관리자가 코드 수정 없이 화면에서 클릭만으로 사이트 수집 패턴을 등록하고, 첫 페이지 전체로 테스트할 수 있다.
4. README에 평가 결과 표 3개(정제 정확도 / 라우터 3종 비교 / 검색 단계별 비교)가 있고, 각 표는 베이스라인 대비 수치를 보여준다.
5. 설계 결정마다 "왜 이렇게 했는지"가 README에 한두 문단으로 정리되어 있다.

### 0-3. 하지 않을 것 (Non-goals)
- 사용자 로그인·회원 관리 (사용자는 익명 세션. 관리자만 Cloudflare Access로 인증)
- 고용24 공식 채용 API 연동. 사람인은 사용자 결정(2026-11-07)에 따라 공식 API 수집을 사용한다(상세 본문·이미지 없음, 메타데이터 기반).
- 목록 다음 페이지의 상시 수집 (매일 실행은 **첫 페이지만**. 초기 데이터 확충용 `--max-pages` 최대 5만 예외, 2026-11-07 사용자 결정)
- 클라우드 서버(VPS) 배포, 오토스케일링, 고가용성 (집 PC 1대가 기준)
- 모바일 앱, 다국어

### 0-4. 실패로 간주하는 것 (Anti-goals)
- 평가 없이 "잘 동작한다"고만 주장하는 상태
- 검색 결과에 없는 공고를 LLM이 지어내서 추천하는 상태
- 크롤링이 대상 사이트에 부담을 주거나 robots.txt·차단 신호를 무시하는 상태
- 공개 URL이 악용되어 OpenAI 비용이 통제 없이 나가는 상태
- 관리자 화면(특히 원격 브라우저)이 인증 없이 열려 있는 상태
- 테스트와 파이프라인이 API 키·네트워크 없이는 하나도 돌지 않는 상태 (데모만 키 필요)

### 0-5. 결정 사항 구분

**사용자가 정한 것 (변경 시 사용자 확인 필요)**
| 항목 | 결정 |
|---|---|
| 수집 방식 | Python + Selenium(헤드리스 Chrome) 크롤링 |
| 수집 대상 | 사람인, 잡코리아 (2곳) |
| 수집 범위 | 매일 자동 실행은 목록 첫 페이지만. 데이터 확충 때만 `jobda crawl --max-pages N`(최대 5, 목록 패턴에 `page_param`이 있을 때)으로 2~5페이지 수집. 간격 3초·실행당 100요청 한도는 그대로 (2026-11-07 사용자 결정) |
| 패턴 등록 방식 | 원격 브라우저 화면을 SSE로 실시간 전송 → 관리자가 클릭하면 XPath 자동 추출 |
| 목록 패턴 | 공고 링크를 하나 클릭하면 같은 모양의 링크를 모두 공고로 인식 |
| 상세 패턴 | 상세 페이지는 사이트 안에서 모두 같은 구조로 간주, 한 번만 설정 |
| 패턴 테스트 | 첫 페이지 목록 전체에 상세 패턴을 적용해 안 뽑힌 필드를 확인 |
| 화면 | 사용자 화면(Claude식 대화 화면) + 관리자 화면(NiFi·ZenML식 파이프라인 관제) |
| 관제 화면 내용 | 오늘 수집·정제·적재 건수, 단계별 이탈, 사용자 반응 통계(많이 추천·클릭된 공고, 피드백) |
| LLM | OpenAI (데모는 실제 키로 동작) |
| 배포 | **보류.** 로컬 docker-compose로 먼저 완성 → 사용자 검수·수정 → 배포는 그 뒤에 결정. 방향은 Cloudflare 무료 플랜 + 집 PC, 도메인 없음(§6 Phase 11 메모) |
| 평가셋 규모 (1차) | 정제 50건 / 라우터 질문 200개 / 검색 질의 30개 |
| FAQ | 사용자가 직접 작성한 FAQ 20~30개 |
| 평가셋 | 사용자가 직접 라벨링 |
| DB | PostgreSQL + pgvector 단일 DB |
| 라우터 | Jev / LLM / 임베딩 3종 비교 |

**구현자 기본값 (근거를 남기고 조정 가능)**
| 항목 | 기본값 | 비고 |
|---|---|---|
| 프론트엔드 | Next.js(App Router, TypeScript) 하나로 사용자·관리자 화면 모두 | 원격 브라우저·실시간 관제는 Streamlit으로 어렵다 |
| LLM 모델 | `gpt-4o` (환경변수로 변경) | myong-project 패턴 재사용 (§0-9) |
| 임베딩 | BAAI/bge-m3 (로컬, 1024차원) | Phase 10에서 OpenAI 임베딩과 비교 |
| OCR | PaddleOCR(korean), 안 되면 EasyOCR | Phase 3에서 환경 확인 |
| 원격 브라우저 프레임 | Selenium 스크린샷 반복(초당 3~5장) | 부족하면 CDP `Page.startScreencast`로 교체 |
| 중복 판별 위치 | 파싱 후, LLM 정제 **전** | 정규화 텍스트 해시. LLM 비용 절약 + 해시 안정성 |
| RRF k / top_k / rerank top_n | 60 / 20 / 5 | |
| 라우터 신뢰도 임계값 | 0.7 | Phase 10 평가로 조정 |
| 평가 베이스라인 | 정제: 스키마 설명 없는 단순 프롬프트 / 라우터: 키워드 규칙 / 검색: 벡터 단독 | |

### 0-6. 용어: Jev
- **Jev**: 타입세이프 AI(TypeSafe AI)가 2026년 9월 공개한 **판정 전용 모델**. 미리 정한 선택지 중 하나를 골라 확률·신뢰도와 함께 반환한다.
- 이 프로젝트에서는 **질문 의도 라우터**로만 사용한다. 조건 추출과 답변 생성은 LLM이 맡는다.
- 접근 방법과 API 스펙은 구현 시점에 공식 문서로 확인한다. 접근이 안 되면 Jev 라우터는 비활성화하고 나머지 2종으로 진행한다.

### 0-7. 크롤링 규칙 (코드 레벨에서 강제)
1. **등록된 사이트만**: `sites` 테이블에 등록되고 활성화된 도메인만 요청한다. 원격 브라우저도 등록된 도메인 밖으로는 이동하지 않는다.
2. **robots.txt 준수**: 요청 전 확인(캐시). 금지 경로는 요청하지 않고 `skipped_robots`로 기록한다.
3. **속도 제한**: 사이트별 최소 요청 간격(기본 3초), 동시 브라우저 1개, 실행당 최대 요청 수(기본 100).
4. **캐시**: 받은 페이지·이미지는 로컬에 저장하고, 재수집 주기(기본 24시간) 안에는 다시 요청하지 않는다.
5. **차단 신호 존중**: 403/429, 캡차 페이지를 감지하면 해당 사이트 수집을 그 실행에서 중단하고 기록한다. 로그인·캡차·차단 우회 코드는 작성하지 않는다.
6. **User-Agent**: 일반 브라우저 UA를 쓰되 개인정보는 넣지 않는다.
7. **비공개 저장**: 원본(`data/`)은 git에 커밋하지 않는다. 사용자 화면에는 원문 전체가 아니라 요약·스킬·원문 링크만 보여준다.
8. README에 "개인 포트폴리오·학습 목적이며 수집 데이터를 재배포하지 않는다"는 안내를 넣는다.

### 0-8. 공통 원칙
- 외부 서비스(LLM, Jev, OCR, 임베딩, 브라우저)는 모두 **인터페이스 + 어댑터**로 분리한다.
- 외부 API 스펙은 추측하지 않는다. 확인이 안 되면 `TODO(verify-docs)` 주석을 남기고 보고한다.
- 테스트와 파이프라인은 **API 키·네트워크 없이** 저장된 HTML 픽스처와 Fake 어댑터로 끝까지 동작해야 한다. 데모(사용자 화면)만 OpenAI 키가 필요하다.

### 0-9. OpenAI 호출 패턴 (myong-project에서 가져옴)
`C:\myong-project\src\lib\adapters\openai-interpreter.ts`, `src/lib/env.ts`의 패턴을 Python으로 옮긴다.
- structured output(`chat.completions.parse` + 스키마)으로 받고, 받은 결과를 Pydantic으로 **한 번 더 검증**한다. Python SDK에서 `parse`가 `client.chat.completions`인지 `client.beta.chat.completions`인지는 설치 버전으로 확인한다.
- **strict 모드 제약**: 기본값(default)을 쓸 수 없고 모든 필드가 required여야 한다. 값이 없을 수 있는 필드는 "required + nullable"로 정의한 **OpenAI 전송용 스키마**를 따로 두고, 응답을 도메인 스키마로 변환·검증한다.
- `refusal` 응답을 별도로 처리한다.
- 에러 로그에는 에러 이름과 HTTP 상태만 남기고, 사용자에게는 일반 안내 문구만 보여준다.
- 모델은 환경변수(`OPENAI_MODEL`, 기본 `gpt-4o`)로 바꿀 수 있다.
- `LLM_PROVIDER=fake`면 키 없이 동작하고, `openai`인데 키가 없으면 시작 시 즉시 에러.

---

## 1. 시스템 구성

```
                       Cloudflare
   ┌──────────────────────────────────────────────────┐
   │ Pages: Next.js 정적 빌드 (jobda.<도메인>)          │
   │   /            사용자 화면                         │
   │   /admin/*     관리자 화면  ← Cloudflare Access    │
   │ Tunnel: api.<도메인> → 집 PC                       │
   │   /api/*        공개 (Rate Limiting + Turnstile)   │
   │   /api/admin/*  ← Cloudflare Access               │
   └──────────────────────────────────────────────────┘
                          │ cloudflared
   ┌──────────────────────┴───────────────────────────┐
   │ 집 PC (Windows + Docker Desktop/WSL2, 항상 켜 둠)   │
   │  docker-compose                                   │
   │   api       FastAPI (채팅, 관제 API, SSE)           │
   │   worker    파이프라인 실행 + Selenium/Chrome        │
   │   db        PostgreSQL 16 + pgvector               │
   │   airflow   일 1회 스케줄 (Phase 11)                │
   │   mlflow    평가 기록                               │
   │   cloudflared                                      │
   └───────────────────────────────────────────────────┘
```

### 데이터 흐름
```
[사이트·패턴] sites + crawl_patterns (관리자 화면에서 등록)
   ↓
[목록 수집] 첫 페이지 열기 → 공고 링크 XPath로 상세 URL 목록
   ↓
[상세 수집] 상세 페이지 HTML + 이미지 저장 → raw_postings
   ↓
[파싱] 상세 패턴 XPath를 저장된 HTML에 적용 + 본문 이미지 OCR → parsed_postings
   ↓
[중복 판별] 정규화 텍스트 해시
   ↓
[정제] OpenAI structured output → Pydantic 검증 → jobs
   ↓
[청킹/임베딩] 섹션별 청크 → bge-m3 → job_chunks
──────────────────────────────────────
[질문] → [라우터] ─┬─ recommend → 조건 추출 → 필터 + 하이브리드 검색 → 리랭킹 → LLM 답변
                   ├─ faq       → FAQ 검색 → 답변
                   ├─ smalltalk → LLM 직접 답변
                   └─ out_of_scope → 안내 메시지
[사용자 반응] 추천 노출·원문 클릭·피드백·저장 → events → 관제 통계
```

---

## 2. 기술 스택

| 영역 | 선택 |
|---|---|
| 백엔드 언어 | Python 3.12, uv |
| API 서버 | FastAPI, Uvicorn (SSE: `sse-starlette` 또는 StreamingResponse) |
| 크롤링 | Selenium 4 + 헤드리스 Chrome, lxml(XPath 적용), urllib.robotparser |
| 프론트엔드 | Next.js (App Router, TypeScript, `output: "export"` 정적 빌드), Tailwind CSS |
| DB | PostgreSQL 16 + pgvector (pg_bigm은 선택) |
| ORM/마이그레이션 | SQLAlchemy 2.x, Alembic, psycopg 3 |
| 검증/설정 | Pydantic v2, pydantic-settings |
| OCR | PaddleOCR(korean) 1순위, EasyOCR 대안 |
| 임베딩 | BAAI/bge-m3 (sentence-transformers) |
| LLM | OpenAI (Anthropic 어댑터는 선택) |
| 라우터 | Jev + LLM + 임베딩 |
| 스케줄링 | Airflow (Phase 11, 그 전엔 CLI·관리자 화면의 "지금 실행") |
| 실험 관리 | MLflow |
| 테스트/품질 | pytest, ruff, mypy / Vitest, ESLint |
| 인프라 | Docker Compose, Cloudflare Pages·Tunnel·Access·Rate Limiting·Turnstile |

**실행 환경 메모**: 백엔드는 모두 docker-compose의 Linux 컨테이너에서 실행한다(Windows에서 OCR·Chrome 설치 문제 회피). 집 PC는 절전 해제, Docker Desktop 자동 시작, 컨테이너 `restart: unless-stopped`.

---

## 3. 디렉터리 구조

```
jobda/
├── CLAUDE.md
├── IMPLEMENTATION_PLAN.md          # 이 문서 (Phase 0에서 v3를 이 이름으로 바꾸고 v1·v2는 docs/archive/로)
├── docker-compose.yml
├── docker/{api.Dockerfile, worker.Dockerfile}
├── .env.example
├── data/                           # gitignore: `data/*` + 아래 예외
│   ├── cache/                      # 크롤링 페이지·이미지
│   ├── faq/faq.yaml                # 사용자 작성 FAQ (커밋)
│   ├── ref/regions.csv             # 지역 정규화 사전 (커밋)
│   ├── ref/region_aliases.csv      # 별칭 사전 (커밋)
│   └── eval/                       # 라벨 파일 (ID·라벨만 커밋)
├── backend/
│   ├── pyproject.toml
│   ├── alembic/
│   ├── tests/
│   │   └── fixtures/html/          # 사람인·잡코리아 목록/상세 HTML 샘플 (테스트 전용)
│   └── src/jobda/
│       ├── config.py
│       ├── db/{models.py, session.py}
│       ├── crawl/
│       │   ├── browser.py          # BrowserDriver 인터페이스 + Selenium 구현 + Fake
│       │   ├── rules.py            # §0-7 규칙 (robots, 간격, 최대 요청, 차단 감지)
│       │   ├── list_crawler.py     # 첫 페이지 → 상세 URL 목록
│       │   ├── detail_crawler.py   # 상세 HTML·이미지 저장
│       │   └── xpath.py            # XPath 생성·일반화·적용
│       ├── pattern_studio/         # 원격 브라우저 세션 (Phase 9)
│       │   ├── session.py          # 세션 생성·종료·타임아웃
│       │   ├── stream.py           # SSE 프레임 전송
│       │   ├── input.py            # 클릭·스크롤·키 입력 전달
│       │   └── tester.py           # 첫 페이지 전체 테스트
│       ├── parse/{extractor.py, ocr/{base.py, paddle.py, easyocr.py, fake.py}}
│       ├── refine/{schema.py, openai_schema.py, prompts.py, refiner.py, regions.py, dedup.py}
│       ├── index/{chunker.py, embedder.py, indexer.py}
│       ├── search/{filters.py, vector.py, keyword.py, hybrid.py, rerank.py}
│       ├── faq/{loader.py, search.py}
│       ├── router/{base.py, jev.py, llm.py, embedding.py, keyword.py, fallback.py}
│       ├── llm/{base.py, openai.py, fake.py}
│       ├── chat/{slots.py, service.py, guard.py}   # guard: 지어낸 공고 차단
│       ├── events/{service.py}                     # 노출·클릭·피드백·저장
│       ├── pipeline/{runner.py, cli.py}            # 단계별 실행 + 실행 기록
│       ├── api/{main.py, public.py, admin.py, deps.py}
│       └── eval/{refine_eval.py, router_eval.py, search_eval.py, label_cli.py}
├── web/                            # Next.js
│   ├── app/(user)/page.tsx         # 사용자 첫 화면 + 대화
│   ├── app/admin/{pipeline,runs,sites,patterns,reactions,eval}/page.tsx
│   ├── components/
│   └── lib/api.ts
├── dags/                           # Phase 11
├── reports/                        # 평가 리포트
└── docs/archive/
```

---

## 4. 데이터 모델

### sites
| 컬럼 | 타입 | 설명 |
|---|---|---|
| id | bigserial PK | |
| name | text | `사람인`, `잡코리아` |
| base_domain | text unique | 허용 도메인 |
| list_url | text | 수집할 목록 첫 페이지 URL (검색 조건 포함) |
| enabled | bool | |
| request_delay_sec | real | 기본 3.0 |
| max_requests_per_run | int | 기본 100 |
| cache_ttl_hours | int | 기본 24 |
| robots_checked_at, robots_allowed | timestamptz, bool | |
| created_at, updated_at | timestamptz | |

### crawl_patterns
| 컬럼 | 타입 | 설명 |
|---|---|---|
| id | bigserial PK | |
| site_id | FK → sites | |
| page_type | text | `list` / `detail` |
| version | int | 저장할 때마다 +1 |
| fields | jsonb | list: `{"job_link": "<xpath>"}` / detail: `{"company","title","posted_at","deadline","body","body_images": "<xpath>"}` |
| sample_url | text | 패턴을 만든 페이지 |
| is_active | bool | 사이트·page_type당 활성 1개 |
| last_test | jsonb null | 최근 첫 페이지 테스트 결과 요약 |
| created_at | timestamptz | |

### pipeline_runs / pipeline_step_runs (관제 화면용)
- `pipeline_runs`: id, trigger(`manual`/`schedule`), started_at, finished_at, status(`running`/`success`/`partial`/`failed`)
- `pipeline_step_runs`: id, run_id, site_id null, step(`list_crawl`/`detail_crawl`/`parse`/`dedup`/`refine`/`embed`/`store`), in_count, out_count, failed_count, skipped_count, duration_ms, cost_usd null, meta(jsonb)

### raw_postings
| 컬럼 | 타입 | 설명 |
|---|---|---|
| id | bigserial PK | |
| site_id | FK → sites | |
| source_id | text | URL에서 추출한 공고 ID (추출 규칙은 사이트별 정규식, 실패 시 URL 해시) |
| url | text | 상세 URL |
| html_path | text null | 캐시에 저장한 HTML 경로 |
| image_paths | text[] | 저장한 본문 이미지 경로 |
| raw_hash | text | HTML 해시 (변경 감지) |
| crawl_status | text | `ok` / `skipped_robots` / `blocked` / `error` |
| status | text | 처리 단계: `fetched` → `parsed` → `refined` → `indexed`, 또는 `duplicate` / `failed` |
| duplicate_of | bigint null | → raw_postings.id |
| pattern_version | int | 수집 당시 상세 패턴 버전 |
| run_id | FK → pipeline_runs | |
| error | text null | |
| fetched_at | timestamptz | |

`UNIQUE(site_id, source_id)`. 재수집 시 `raw_hash`가 바뀌면 `status=fetched`로 되돌려 다시 처리하고, 기존 jobs·job_chunks는 갱신한다.

### parsed_postings
| id PK, raw_id FK unique, fields(jsonb: 패턴으로 뽑은 원문 값), missing_fields(text[]), text_from_ocr, ocr_engine, ocr_confidence real null, norm_text_hash, parsed_at |

### jobs
v2와 동일 (company, title, job_category, location_sido/sigungu, career_type, career_min/max, education, employment_type, salary_text, required_skills, preferred_skills, responsibilities, requirements, preferences, deadline, source_url, refine_model, refine_prompt_version, refined_at) + `site_id`.
인덱스: `(location_sido, location_sigungu)`, `(career_type, career_min)`, `deadline`, `GIN(required_skills)`.

### job_chunks
v2와 동일. `HNSW (embedding vector_cosine_ops)`.

### faq_items
id, question, answer, tags(text[]), embedding vector(1024)

### chat_logs
id, session_id, user_message, route, route_confidence, router_name, slots(jsonb), retrieved_job_ids(bigint[]), answer_job_ids(bigint[]), answer, latency_ms(jsonb), cost_usd, created_at

### events (사용자 반응)
| id, session_id, type(`impression`/`click_source`/`feedback_up`/`feedback_down`/`save`/`unsave`), job_id, chat_log_id null, created_at |
- `impression`: 추천 카드가 화면에 표시될 때 1회
- `click_source`: "원문 보기" 클릭 (관제의 "많이 클릭된 공고"와 CTR 기준)
- 익명 `session_id`는 브라우저 localStorage에 저장하는 UUID. 저장한 공고·최근 대화도 이 세션 기준.

---

## 5. 화면 명세 (시안 링크 참고)

### 5-1. 사용자 화면 (`/`)
- **레이아웃**: 왼쪽 사이드바(새 대화, 저장한 공고, 내 조건, 최근 대화, 게스트 표시) + 가운데 본문. 폰 폭에서는 사이드바를 접는다.
- **첫 화면**: 인사말, 입력창(지역·경력 조건 버튼, 보내기), 예시 질문 칩, "이번 주 많이 찾은 공고" 카드 3개(events 집계).
- **추천 대화**: 답변 위에 이해한 조건 태그(지역·직무·경력·스킬). 공고 카드: 회사, 제목, 지역·경력·고용형태, 마감 D-day, 스킬(일치한 스킬 강조), 추천 이유, 원문 보기, 👍/👎, 저장.
- 답변은 스트리밍(SSE)으로 표시한다.
- 이력서 첨부(+) 버튼은 시안에만 두고 **기능은 범위 밖**(비활성 표시).
- 비용 한도 초과·요청 제한 시 친절한 안내 문구.

### 5-2. 관리자 화면 (`/admin`, Cloudflare Access 뒤)
| 메뉴 | 내용 |
|---|---|
| 파이프라인 | 오늘 요약(새로 수집·정제 완료·DB 적재·실패·검색 가능 공고), 노드 그래프(크롤링 데이터 → 상세 수집 → 파싱·OCR → 중복 판별 → LLM 정제 → 임베딩 → pgvector 적재, 흐르는 연결선), 노드 클릭 시 단계 상세(수치·실패 건·재시도·로그), 최근 7일 적재 추이, "지금 실행" |
| 실행 기록 | pipeline_runs 목록, 실행별 단계 수치 |
| 사이트 | 사이트 등록·수정(§4 sites 필드), 사이트별 마지막 수집·성공률·차단 기록 |
| 수집 패턴 | §5-3 |
| 사용자 반응 | 많이 추천된 공고, 많이 클릭된 공고(CTR), 피드백 비율, 질문 유형(라우트) 분포, 기간 선택 |
| 평가 | Phase 10 리포트 표시 |

관제 수치는 **폴링(5초)** 으로 갱신하고, 실행 중일 때만 SSE로 단계 진행을 받는다.

### 5-3. 수집 패턴 등록 (`/admin/patterns`)
- **왼쪽 원격 브라우저**: 서버의 헤드리스 Chrome(1280×800) 화면을 SSE로 받아 표시. 관리자의 클릭·스크롤·키 입력은 POST로 서버에 전달해 그대로 실행. 주소창·뒤로·새로고침. 등록된 도메인 밖으로는 이동 불가.
- **오른쪽 필드 패널**:
  - **1단계 목록**: [공고 링크] 선택 → 링크 하나 클릭 → 같은 모양 링크를 모두 감지해 강조, 감지 개수와 XPath, 제목 미리보기. → "첫 공고 열기"
  - **2단계 상세**: 회사명·제목(필수), 등록일, 마감일, 본문, 본문 이미지(OCR 대상). 필드의 [선택] → 화면 클릭 → XPath와 뽑힌 값 미리보기.
- **첫 페이지 전체 테스트**: 감지된 모든 공고에 상세 패턴 적용(§0-7 간격 준수). 결과 표: 공고 × 필드 ✓/✗ + 값 일부, 상단 요약("28건 중 25건 전체 성공 · 등록일 3건 실패"). 실패 칸을 누르면 왼쪽 브라우저가 그 공고를 연다.
- **패턴 저장**: 새 버전으로 저장하고 활성화.
- **세션 제한**: 동시 세션 1개, 입력 없이 10분이면 자동 종료.

---

## 6. Phase별 구현

### Phase 0 — 프로젝트 기반
**작업**
1. 문서 정리: 이 문서를 `IMPLEMENTATION_PLAN.md`로, v1·v2는 `docs/archive/`로. git init.
2. `backend/` uv 프로젝트, `web/` Next.js 프로젝트, §3 디렉터리 생성
3. `.gitignore`: `data/*` + `!data/faq/` `!data/ref/` `!data/eval/` (eval은 `*.labels.jsonl`만), `.env`, `.superpowers/`
4. `docker-compose.yml`: db(`pgvector/pgvector:pg16`), api, worker(Chrome 포함 이미지)
5. `config.py` + `.env.example`
   - `DATABASE_URL`, `LLM_PROVIDER`(fake/openai), `OPENAI_API_KEY`, `OPENAI_MODEL`
   - `ROUTER`(jev/llm/embedding/keyword), `JEV_API_KEY`, `OCR_ENGINE`(fake/paddle/easyocr)
   - `CRAWL_DEFAULT_DELAY_SEC`(3), `CRAWL_DEFAULT_MAX_REQUESTS`(100), `CRAWL_CACHE_TTL_HOURS`(24)
   - `DAILY_LLM_BUDGET_USD`(예: 2.0), `PUBLIC_RATE_LIMIT_PER_MIN`, `CORS_ORIGINS`
6. SQLAlchemy 모델 + Alembic 초기 마이그레이션 (`CREATE EXTENSION vector`, §4 전체 테이블)
7. ruff, mypy, pytest, ESLint, `justfile`(`up / migrate / test / lint / web`)
8. `CLAUDE.md` 생성 (§9)

**완료 기준**
- `docker compose up -d` 후 `alembic upgrade head` 성공
- `pytest` 통과(DB 연결 포함), `web`에서 `npm run build` 성공

---

### Phase 1 — 패턴 기반 크롤러 엔진
패턴 등록 화면(Phase 9) 전에, **패턴을 JSON으로 직접 넣어** 데이터를 먼저 흘린다.

**작업**
1. `browser.py`: `BrowserDriver` 인터페이스(`open(url)`, `page_source()`, `screenshot()`, `click(x,y)`, `scroll(dy)`, `element_at(x,y)`, `current_url()`), Selenium 구현, Fake 구현(픽스처 HTML 반환)
2. `rules.py`: §0-7 규칙. 등록 도메인 검사, robots 캐시, 사이트별 간격, 최대 요청 수, 403/429·캡차 감지 시 중단
3. `xpath.py`: XPath 적용(lxml), 목록 링크 XPath로 상세 URL 추출(상대 경로 → 절대 URL), `source_id` 추출
4. `list_crawler.py` → `detail_crawler.py`: 첫 페이지 열기 → 상세 URL 목록 → 상세 HTML·이미지 저장 → `raw_postings` upsert(`raw_hash` 변경 감지)
5. `pipeline/runner.py`: 실행마다 `pipeline_runs`, 단계마다 `pipeline_step_runs` 기록
6. 시드: 사람인·잡코리아 `sites` 행과 손으로 만든 초기 패턴(JSON). 실제 사이트에서 XPath를 확인해 작성
7. 테스트 픽스처: 두 사이트의 목록·상세 HTML 각 2~3개를 `tests/fixtures/html/`에 저장
8. CLI: `jobda crawl --site saramin|jobkorea [--dry-run]`

**완료 기준**
- 픽스처+Fake 브라우저로 목록→상세 수집 테스트 통과, 재실행 시 신규 0건
- 규칙 단위 테스트: 미등록 도메인 차단, robots 금지 미요청, 간격 준수, 최대 요청 초과 시 중단, 429 시 중단
- 실제 사이트로 `jobda crawl --site saramin` 1회 실행해 첫 페이지 공고가 `raw_postings`에 적재됨 (수동 확인)

---

### Phase 2 — 사이트·패턴 관리 API
1. `/api/admin/sites` CRUD, `/api/admin/patterns` 조회·저장(버전 증가, 활성 1개 보장)
2. `/api/admin/pipeline/run` (수동 실행, 이미 실행 중이면 409)

**완료 기준**: API 테스트 통과

---

### Phase 3 — 파싱 + OCR
**작업**
1. `parse/extractor.py`: 활성 상세 패턴의 XPath를 저장된 HTML에 적용 → `parsed_postings.fields`, 뽑히지 않은 필드는 `missing_fields`
2. 본문이 iframe인 사이트: 상세 수집 단계에서 iframe 내용도 함께 저장하고, 패턴에 iframe 경로를 기록한다
3. **OCR 환경 확인을 먼저**: worker 컨테이너에서 PaddleOCR 한국어 인식 확인. 안 되면 EasyOCR로 전환 후 보고
4. 본문 이미지 OCR → `text_from_ocr`, `ocr_confidence`
5. 실패 시 `failed` + `error` 후 계속
6. CLI: `jobda parse [--limit N]`

**완료 기준**
- 픽스처 기준 필드 추출 테스트 통과(필수 필드 누락 0)
- 실제 수집분에서 이미지 공고 5건 이상 OCR 성공, 간단한 CER 측정 결과 출력

---

### Phase 4 — 중복 판별 + LLM 정제
**작업**
1. `dedup.py`: 회사+제목+본문(+OCR) 정규화 텍스트 해시. 이미 있으면 `duplicate` + `duplicate_of`. **정제 전에** 수행
2. `regions.py`: `data/ref/regions.csv`(행정표준코드 기반, 출처·기준일 기록), `region_aliases.csv`(초안 50개 → 사용자 검토 요청). 매칭 실패 시 원문 보존 + `location_sigungu=null`
3. `schema.py`(도메인 스키마) + `openai_schema.py`(strict용: 기본값 없음, 모든 필드 required, 없을 수 있는 값은 nullable) — §0-9
4. `prompts.py`: 정제 프롬프트 + `REFINE_PROMPT_VERSION`. 원문에 없는 정보는 null, 스킬명 정규화
5. `refiner.py`: 패턴 필드 + OCR 텍스트 → OpenAI structured output → 도메인 스키마 검증, 실패 시 에러를 넣어 최대 2회 재시도. `refusal` 처리. 건당 비용·지연 기록
6. 베이스라인 프롬프트(`v0-baseline`: 스키마 설명·규칙 없음)도 함께 둔다 (Phase 10 비교용)
7. CLI: `jobda refine [--limit N] [--prompt-version]`

**완료 기준**
- Fake LLM 기준 픽스처 전부 `refined` 또는 `duplicate`, 검증 실패 0
- 실제 키로 20건 정제, 건당 비용·평균 지연 로그 출력

---

### Phase 5 — 청킹 + 임베딩 + 인덱싱
**작업**
1. `chunker.py`: `summary`, `responsibilities`, `requirements`, `preferences` (빈 섹션 제외)
2. `embedder.py`: bge-m3(배치), Fake(결정적 벡터)
3. `indexer.py`: `job_chunks` 저장 → `indexed`. 재정제 공고는 청크 삭제 후 재생성
4. HNSW 인덱스 마이그레이션
5. CLI: `jobda index`, `jobda run-all --site all`

**완료 기준**
- `jobda run-all`로 수집~인덱싱 한 번에 완료, 각 단계가 `pipeline_step_runs`에 기록됨
- refined 공고 수와 청크 수가 기대값과 일치

---

### Phase 6 — 검색
v2 Phase 5와 동일.
1. `filters.py`(지역·경력·고용형태·마감 전), `vector.py`(필터 + 코사인, 공고 단위 중복 제거)
   - 강한 필터에서 결과 부족 문제를 **테스트로 먼저 재현** → `hnsw.iterative_scan`(pgvector 버전 확인) 또는 후보 확대 재시도
2. `keyword.py`(required_skills 배열 매칭), `hybrid.py`(RRF), `rerank.py`(v1 규칙 기반: 스킬 일치율·경력 적합도 + 검색 점수)
3. CLI: `jobda search "질의" [--location] [--career]`

**완료 기준**: 필터 조건 밖 공고 0건, 결과 부족 재현 테스트 → 해결 후 통과

---

### Phase 7 — 라우터 + 대화 + 공개 API
**작업**
1. FAQ: `data/faq/faq.yaml` 템플릿 + 예시 5개. **나머지는 사용자가 작성** → 작성 후 알려달라고 보고. 적재·임베딩·유사도 검색, 낮으면 "관련 FAQ 없음"
2. 라우터: `Route` enum(`recommend`/`faq`/`smalltalk`/`out_of_scope`), `jev.py`·`llm.py`·`embedding.py`·`keyword.py`(베이스라인), `fallback.py`(임계값 미만이면 LLM 라우터로. 1차가 LLM이면 fallback 없음)
3. 슬롯 추출: `{job_category, location, career_years, skills, employment_type}`, 대화 누적, 지역은 `regions.py`로 정규화. 직무·스킬 둘 다 없으면 되묻기
4. 답변 생성: LLM이 structured output으로 `{answer_text, job_ids[], reasons{job_id: text}}`를 반환. `guard.py`가 `job_ids`를 검색 결과와 대조해 없는 ID는 제거하고, 카드는 **검색 결과 데이터로만** 렌더링
5. 비용 방어: 일일 LLM 비용이 `DAILY_LLM_BUDGET_USD`를 넘으면 recommend는 LLM 없이 검색 결과 카드만, 나머지는 안내 문구
6. 공개 API
   - `POST /api/chat` `{session_id, message, history?}` → SSE 스트림(답변 텍스트 → 조건 태그·카드 데이터)
   - `GET /api/jobs/{id}`, `GET /api/jobs/popular?days=7`
   - `POST /api/events` `{session_id, type, job_id, chat_log_id?}`
   - `GET /api/health`
7. `chat_logs` 기록

**완료 기준**
- Fake 어댑터로 4개 Route 정상 응답
- 통합 테스트: 라우팅, 되묻기, 추천, FAQ, 지어낸 공고 차단, 예산 초과 동작 각 1개 이상

---

### Phase 8 — 사용자 화면 (Next.js)
**작업**
1. §5-1 화면을 시안대로 구현 (다크 테마, 파란 포인트, Noto Sans KR). 로고와 브랜드는 잡다 자체 디자인(다른 서비스 로고·브랜드 사용 금지)
2. 익명 세션 UUID(localStorage), 최근 대화·저장한 공고는 세션 기준
3. SSE 스트리밍 답변, 카드 표시 시 `impression`, 원문 보기 `click_source`, 👍/👎, 저장 이벤트 전송
4. 폰 폭 대응(사이드바 접기)

**완료 기준**
- 로컬에서 "강남 백엔드 신입 공고 추천해줘" → 조건 태그 + 카드 표시, events에 노출·클릭 기록
- Vitest 컴포넌트 테스트(카드, 이벤트 전송)

---

### Phase 9 — 관리자 화면 + 수집 패턴 등록
**9-1. 관제 화면**
1. 관리자 API: `/api/admin/overview?date=`, `/api/admin/runs`, `/api/admin/runs/{id}`, `/api/admin/steps/{id}/failures`, `/api/admin/reactions?days=`, 실패 건 재시도
2. §5-2 화면: 파이프라인 노드 그래프(흐르는 연결선 애니메이션, `prefers-reduced-motion`이면 정지), 노드 상세 패널, 7일 추이, 사용자 반응, 사이트 관리

**9-2. 수집 패턴 등록 (§5-3)**
1. `pattern_studio/session.py`: 세션 생성(사이트 선택 → 해당 사이트 목록 URL 열기), 동시 1개, 10분 무입력 종료
2. `stream.py`: `GET /api/admin/studio/{sid}/frames` SSE. 스크린샷 JPEG(base64) 초당 3~5장 + 현재 URL
3. `input.py`: `POST /api/admin/studio/{sid}/input` `{type: click|scroll|key|navigate, ...}`. 표시 좌표 → 1280×800 뷰포트 좌표 환산. 미등록 도메인으로의 이동 차단
4. `POST /api/admin/studio/{sid}/pick` `{field, x, y}`: `document.elementFromPoint`로 요소 찾기(iframe이면 내부로 한 단계) → XPath 생성
   - 생성 우선순위: 고유 id → 라벨 텍스트 기준(`//dt[text()='등록일']/following-sibling::dd`) → 안정적인 class 조합 → 마지막에 위치 기반
   - 목록 `job_link`: 클릭한 링크에서 반복 위치의 인덱스를 제거해 일반화하고, 같은 XPath에 걸리는 링크 개수·제목 미리보기 반환
   - 뽑힌 값 미리보기와 하이라이트 박스 좌표 반환
5. `tester.py`: `POST /api/admin/studio/{sid}/test` → 첫 페이지 모든 공고에 상세 패턴 적용(§0-7 간격), 진행 상황 SSE, 결과 표
6. 패턴 저장 → `crawl_patterns` 새 버전 활성화

**완료 기준**
- Fake 브라우저로 pick → XPath 생성 → 적용 테스트(id/라벨/class 각 케이스), 목록 링크 일반화 테스트
- 실제 사람인·잡코리아에서 화면 클릭만으로 목록·상세 패턴 등록 → 첫 페이지 테스트 → 저장 → `jobda crawl`이 새 패턴으로 수집 (수동 시연)

---

### Phase 10 — 평가
**원칙**
- 평가는 **실제 수집 공고**로, **고정 스냅샷**에서 한다(`eval_snapshot_id`를 붙인 jobs·job_chunks 복사본 또는 시점 필터). 마감 처리로 평가 결과가 바뀌지 않게 한다.
- 정답 라벨은 **사용자가 직접 작성**한다. Claude Code는 라벨링 도구·템플릿·지표 코드만 만든다.
- 라벨 파일에는 원문 없이 ID와 라벨만 저장한다.

**작업**
1. 라벨링 도구: `jobda eval label refine|router|search` (관리자 화면 "평가" 메뉴의 라벨링 페이지로 만들어도 됨)
2. 평가셋 규모
   - 정제: 실제 공고 50건의 필드 정답
   - 라우터: 질문 200개 + 정답 Route
   - 검색: 인덱스 공고 **300건 이상**(첫 페이지만 수집하므로 며칠 누적 필요)에서 질의 30개, 관련도 0/1/2, 후보는 여러 방식 결과를 합친 풀
3. 베이스라인 대비 비교: 정제(`v0-baseline` vs 현재 프롬프트, 필드별 정확도·스킬 F1), 라우터(keyword vs Jev/LLM/임베딩/fallback, 정확도·클래스별 F1·p50/p95 지연·1,000건당 비용·임계값 곡선), 검색(벡터 단독 → 하이브리드 → +리랭킹, Recall@10·NDCG@10)
4. MLflow 기록 + `reports/*.md` + 관리자 "평가" 메뉴에 표시

**완료 기준**: `jobda eval all`로 세 평가 실행·리포트 생성, 라벨 없으면 "라벨링 필요" 안내 후 종료

---

### Phase 11 — 운영화 + 배포 + README
**작업**
1. Airflow DAG: `crawl(사이트별) → parse → dedup → refine → index` 일 1회, 실패 건 재시도 태스크. `pipeline_runs`에 trigger=`schedule`
2. 마감 공고를 검색 대상에서 제외하는 일일 작업
3. 구조화 로그(JSON) + 요청별 trace id
4. **Cloudflare 배포 — 보류 (사용자가 검수 후 결정).** 아래는 도메인이 있을 때의 원안이다. 사용자는 현재 "도메인 없이 무료"(Quick Tunnel)를 선택했으며, 그 경우의 제약과 대안은 이 항목 끝의 메모를 따른다.
   - Next.js 정적 빌드 → Cloudflare Pages (`jobda.<도메인>`)
   - 집 PC에 `cloudflared` 컨테이너로 Tunnel 구성 → `api.<도메인>` → api 컨테이너
   - Cloudflare Access: `/admin/*`(Pages)와 `api.<도메인>/api/admin/*` 를 본인 이메일만 허용. 백엔드는 Access JWT(`Cf-Access-Jwt-Assertion`)를 검증해 이중으로 막는다
   - Rate Limiting 규칙(공개 `/api/chat` IP당 분당 N회), Turnstile(첫 질문 전 1회)
   - CORS는 Pages 도메인만 허용
   - SSE 응답은 `Content-Type: text/event-stream`, `Cache-Control: no-cache`, 압축 끔, 15초마다 keep-alive 주석 전송 (Tunnel 경유 시 버퍼링·타임아웃 방지)
   - 전제: Cloudflare에 연결된 도메인이 1개 필요하다
   - 무료 플랜 기준: Pages·Tunnel·Turnstile 무료, Access는 Zero Trust 무료 플랜(소수 사용자), Rate Limiting은 무료 플랜의 규칙 개수·조건 제약 안에서 설정하고 부족한 부분은 백엔드 IP별 제한으로 보완한다 (구현 시 현재 무료 한도를 공식 문서로 확인)
   - 집 PC: 절전 해제, Docker Desktop 자동 시작, `restart: unless-stopped`, DB 일일 백업(로컬 디스크)
   - **메모: 도메인 없이(Quick Tunnel) 갈 경우** — Quick Tunnel은 재시작마다 URL이 바뀌고, SSE 미지원, 동시 요청 200개, 가동 보장 없음(공식 문서). 대안: (a) `jobda.pages.dev`의 Pages Function이 KV에 저장된 현재 Tunnel URL로 공개 API만 프록시(집 PC 스크립트가 Tunnel 시작 시 URL을 KV에 갱신, 비밀 헤더로 직접 접근 차단), (b) 공개 채팅은 스트리밍 대신 완성 응답 + 진행 표시, (c) 관리자 화면·API는 공개하지 않고 집 PC localhost에서만 사용, (d) 요청 제한은 백엔드 IP별 제한 + Turnstile. 대면 면접 시 관리자 화면 접근 방법(Tailscale 등)은 미정.
   - 그 전까지 코드는 이 결정에 묶이지 않게 한다: 공개 API와 관리자 API 라우터 분리, 채팅 API는 스트리밍/완성 응답 둘 다 지원, 관리자 인증은 의존성 하나로 교체 가능하게.
5. README: 소개(이름 뜻), 데모 URL·GIF, 아키텍처 다이어그램, 설계 결정 이유(크롤링 + 클릭형 패턴 등록, pgvector 단일 DB, 정제 전 중복 판별, 라우터 3종 비교, 지어낸 공고 차단, Cloudflare Tunnel + Access), 평가 결과 표, 로컬 실행 방법, 데이터 수집 안내

**완료 기준**
- 외부 네트워크(휴대폰 LTE)에서 공개 URL로 추천 채팅 동작
- `/admin`이 Access 인증 없이는 열리지 않음, 백엔드 admin API도 JWT 없으면 401
- §0-2 성공 기준 충족

---

## 7. 테스트 전략
- 단위: 크롤링 규칙, XPath 생성·일반화·적용, 필드 추출, 지역 정규화, 스키마 검증(OpenAI용↔도메인), 중복 판별, 청커, 필터→SQL, RRF, 리랭킹, 지어낸 공고 차단, 예산 가드
- 통합: docker-compose Postgres + Fake 브라우저(픽스처 HTML) + Fake LLM/OCR/임베딩으로 전체 파이프라인
- 프론트: Vitest 컴포넌트 테스트
- 실제 사이트·키가 필요한 테스트는 `@pytest.mark.live`로 분리하고 기본 실행에서 제외

---

## 8. 포트폴리오 강조 포인트
1. 비개발자용 클릭형 수집 패턴 등록 (원격 브라우저 SSE 스트리밍 + XPath 자동 추출·일반화 + 첫 페이지 전체 테스트)
2. 규칙 있는 크롤링 (robots, 속도 제한, 캐시, 차단 신호 존중)
3. OCR + LLM 정제와 정확도 수치, 정제 전 중복 판별로 비용 절감
4. pgvector 단일 DB로 필터 + 벡터 + 키워드 검색, 강한 필터 결과 부족 문제 재현과 해결
5. 라우터 3종 정량 비교와 fallback 임계값 근거
6. 검색 단계별 품질 개선 수치
7. 지어낸 공고를 막는 답변 검증
8. 파이프라인 관제 + 사용자 반응 통계 + 집 PC를 Cloudflare Tunnel/Access로 안전하게 공개

---

## 9. CLAUDE.md 초안 (Phase 0에서 생성)

```markdown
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
```

---

## 10. 변경 이력
- v3: 수집을 공식 API → Selenium 크롤링(사람인·잡코리아, 첫 페이지만)으로 변경. 사이트 등록·클릭형 수집 패턴 등록(원격 브라우저 SSE, XPath 자동 추출, 첫 페이지 전체 테스트) 추가. 화면을 Next.js 사용자/관리자 화면으로 재정의(Streamlit 제거), 관제·사용자 반응 통계와 events 테이블 추가. OpenAI 기본 + myong-project 호출 패턴. 중복 판별을 정제 전으로 이동. 지어낸 공고 차단 방식 구체화, 일일 비용 가드. 평가 베이스라인 정의·스냅샷 고정. 배포를 Cloudflare Pages + Tunnel(집 PC) + Access로 확정. Phase 재구성(0~11).
- v2: 목적·성공 기준·Non-goals, Jev 정의, 크롤링 규칙, 중복/변경 상태, FAQ 출처, 평가셋 분리, Phase 5 분할 등
