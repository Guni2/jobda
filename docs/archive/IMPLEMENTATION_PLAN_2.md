# 잡다 (JobDa) — 구현 플랜

> **잡다**: "Job을 잡다". 채용공고 추천 RAG 파이프라인 + AI 상담 서비스.

> 이 문서는 Claude Code가 단계(Phase)별로 구현하기 위한 플랜입니다.
> **한 번에 한 Phase만 구현**하고, 각 Phase의 "완료 기준"을 모두 통과한 뒤 다음으로 넘어갑니다.

---

## 0. 목적과 범위

### 0-1. 누구를 위한 프로젝트인가
- **1차 독자: 채용 면접관(AI/ML Engineer 포지션)**. README, 아키텍처, 평가 결과 표를 보고, 간단한 데모 UI에서 직접 채팅해 본다.
- 보여주려는 역량: 데이터 수집·전처리 파이프라인, LLM 정제, 검색/추천 설계, 라우팅, 모델 서빙, 정량 평가, 운영화.

### 0-2. 성공 기준
1. 새 환경에서 README대로 따라 하면 30분 안에 데모 UI에서 공고 추천 채팅이 된다.
2. README에 아래 세 가지 평가 결과 표가 있고, 각 표는 **베이스라인 대비 개선 수치**를 보여준다.
   - 정제 정확도 (필드별)
   - 라우터 3종 비교 (정확도, 지연시간, 비용)
   - 검색 단계별 비교 (벡터 단독 → 하이브리드 → 리랭킹)
3. 설계 결정마다 "왜 이렇게 했는지"가 README에 한두 문단으로 정리되어 있다.

### 0-3. 하지 않을 것 (Non-goals)
- 로그인, 회원 관리, 멀티유저 세션 관리
- 프로덕션 클라우드 배포 (로컬 docker-compose 실행이 기준. 배포는 선택 과제)
- 본격적인 프론트엔드 (데모 UI는 Streamlit 수준)
- 모바일 대응, 다국어 지원
- 수집 데이터의 외부 공개·재배포

### 0-4. 실패로 간주하는 것 (Anti-goals)
- 평가 없이 "잘 동작한다"고만 주장하는 상태
- 검색 결과에 없는 공고를 LLM이 지어내서 추천하는 상태
- 크롤링이 대상 사이트에 부담을 주거나 robots.txt를 무시하는 상태
- API 키나 외부 서비스가 없으면 아무것도 실행되지 않는 상태

### 0-5. 결정 사항 구분

**사용자가 정한 것 (변경 시 사용자 확인 필요)**
| 항목 | 결정 |
|---|---|
| 최종 산출물 | README + 평가표 + Streamlit 데모 UI |
| 공고 상세/이미지 수집 | 크롤링 (§0-7 규칙 준수) |
| FAQ 데이터 | 사용자가 직접 작성한 FAQ 20~30개 |
| 평가셋 | 사용자가 직접 라벨링 |
| DB | PostgreSQL + pgvector 단일 DB |
| 라우터 | Jev / LLM / 임베딩 3종 비교 |

**구현자 기본값 (근거를 남기고 실험으로 조정 가능)**
| 항목 | 기본값 | 비고 |
|---|---|---|
| 임베딩 모델 | BAAI/bge-m3 | 한국어 지원 다국어 모델. Phase 8에서 다른 모델과 비교 |
| RRF k | 60 | 논문 관례값 |
| 라우터 신뢰도 임계값 | 0.7 | Phase 8 라우터 평가 결과로 조정 |
| 검색 top_k / 리랭크 top_n | 20 / 5 | |
| OCR 엔진 | PaddleOCR | Phase 2에서 환경 호환성 확인 후 확정 |

### 0-6. 용어: Jev
- **Jev**: 타입세이프 AI(TypeSafe AI)가 2026년 9월 공개한 **판정 전용 모델**. 텍스트를 생성하지 않고, 미리 정한 선택지 중 하나를 골라 확률·신뢰도와 함께 반환한다. 라우팅이나 분류처럼 정해진 선택지 안에서 판단하는 작업에 쓴다.
- 이 프로젝트에서는 **질문 의도 라우터**로만 사용한다. 조건(지역·직무 등) 추출과 답변 생성은 LLM이 맡는다.
- 접근 방법(대기자 명단, Vercel AI Gateway 등)과 API 스펙은 구현 시점에 공식 문서로 확인한다. 접근이 안 되면 Jev 라우터는 비활성화하고 나머지 2종으로 진행한다.

### 0-7. 크롤링 규칙
크롤링은 사용자가 선택한 수집 방식이다. 아래 규칙을 코드 레벨에서 강제한다.
1. **목록은 공식 API, 상세는 크롤링**: 공고 목록·메타데이터는 공식 API(사람인 오픈 API, 고용24 채용정보 API)로 받고, API가 주지 않는 상세 본문·이미지만 해당 공고 URL에서 가져온다.
2. **robots.txt 준수**: 요청 전 robots.txt를 확인하고, 금지된 경로는 요청하지 않고 `status=skipped_robots`로 기록한다.
3. **속도 제한**: 도메인당 최소 요청 간격(기본 3초), 동시 요청 1개, 1회 실행당 최대 요청 수 제한(기본 200).
4. **캐시**: 한 번 받은 페이지는 로컬에 저장하고, 재수집 주기(기본 24시간) 안에는 다시 요청하지 않는다.
5. **도메인 허용 목록**: `CRAWL_ALLOWED_DOMAINS` 설정에 있는 도메인만 요청한다.
6. **User-Agent**: 프로젝트명과 용도를 밝히는 일반적인 UA를 쓴다. 개인 이메일 등 개인정보는 넣지 않는다.
7. **비공개 저장**: 수집 원본(`data/`)은 git에 커밋하지 않고, 데모에서도 원문 전체가 아니라 요약·링크 위주로 보여준다.
8. **로그인이 필요한 페이지, 캡차, 차단 우회는 하지 않는다.** 403/429를 받으면 해당 도메인 수집을 중단하고 기록한다.
9. README에 "개인 포트폴리오·학습 목적이며 수집 데이터를 재배포하지 않는다"는 안내를 넣는다.

### 0-8. 공통 원칙
- 외부 서비스(LLM, Jev, OCR, 임베딩, 수집 소스)는 모두 **인터페이스 + 어댑터**로 분리한다.
- 외부 API 스펙은 추측하지 않는다. 확인이 안 되면 `TODO(verify-docs)` 주석을 남기고 보고한다.
- 모든 Phase는 **API 키와 네트워크 없이도 샘플 데이터와 Fake 어댑터로 끝까지 동작**해야 한다.

---

## 1. 전체 흐름

```
[수집] 공식 API 목록 → 상세 URL 크롤링(§0-7) / 개발용 합성 샘플
   ↓ raw_postings 저장
[파싱] HTML 파싱 + 이미지 OCR
   ↓ parsed_postings 저장
[정제] LLM structured output → Pydantic 검증 → 중복 판별
   ↓ jobs 저장
[청킹/임베딩] 섹션별 청크 → 임베딩
   ↓ job_chunks 저장
──────────────────────────────────────
[질문] → [라우터] ─┬─ recommend → 필터 + 하이브리드 검색 → 리랭킹 → LLM 답변
                   ├─ faq       → FAQ 검색 → 답변
                   ├─ smalltalk → LLM 직접 답변
                   └─ out_of_scope → 안내 메시지
```

---

## 2. 기술 스택

| 영역 | 선택 |
|---|---|
| 언어/패키지 | Python 3.12, uv |
| API 서버 | FastAPI, Uvicorn |
| 데모 UI | Streamlit |
| DB | PostgreSQL 16 + pgvector (pg_bigm은 선택, 별도 이미지) |
| ORM/마이그레이션 | SQLAlchemy 2.x, Alembic, psycopg 3 |
| 검증/설정 | Pydantic v2, pydantic-settings |
| 크롤링 | httpx, selectolax(또는 BeautifulSoup), urllib.robotparser |
| OCR | PaddleOCR(korean) 1순위, EasyOCR 대안 — 어댑터로 분리 |
| 임베딩 | BAAI/bge-m3 (sentence-transformers, 1024차원) |
| LLM | Anthropic / OpenAI — 어댑터로 분리 |
| 라우터 | Jev + LLM + 임베딩 (비교용) |
| 스케줄링 | Phase 9에서 Airflow (그 전엔 CLI) |
| 실험 관리 | MLflow |
| 테스트/품질 | pytest, ruff, mypy |
| 인프라 | Docker, docker-compose |

**실행 환경 메모**: OCR·임베딩 등 무거운 의존성은 Windows 로컬에서 설치 문제가 생길 수 있으므로, **앱은 docker-compose의 Linux 컨테이너에서 실행하는 것을 기본**으로 한다.

---

## 3. 디렉터리 구조

```
jobda/
├── CLAUDE.md
├── IMPLEMENTATION_PLAN.md
├── docker-compose.yml
├── docker/
│   ├── app.Dockerfile
│   └── db.Dockerfile          # (선택) pgvector + pg_bigm
├── pyproject.toml
├── .env.example
├── alembic/
├── data/                      # gitignore (단, faq/ref/eval 템플릿 제외 규칙은 아래 참조)
│   ├── samples/               # 개발용 합성 공고
│   ├── cache/                 # 크롤링 캐시
│   ├── faq/faq.yaml           # 사용자 작성 FAQ (커밋함)
│   ├── ref/regions.csv        # 지역 정규화 사전 (커밋함)
│   ├── ref/region_aliases.csv # 별칭 사전 (커밋함)
│   └── eval/                  # 사용자 라벨링 평가셋 (원문은 제외, ID·라벨만 커밋)
├── src/jobda/
│   ├── config.py
│   ├── db/{models.py, session.py}
│   ├── ingest/
│   │   ├── base.py            # SourceClient 인터페이스
│   │   ├── saramin.py         # 목록 API
│   │   ├── work24.py          # 목록/상세 API
│   │   ├── crawler.py         # 상세 페이지 크롤러 (§0-7 규칙)
│   │   └── sample.py
│   ├── parse/
│   │   ├── html_parser.py
│   │   └── ocr/{base.py, paddle.py, easyocr.py, fake.py}
│   ├── refine/{schema.py, prompts.py, refiner.py, regions.py, dedup.py}
│   ├── index/{chunker.py, embedder.py, indexer.py}
│   ├── search/{filters.py, vector.py, keyword.py, hybrid.py, rerank.py}
│   ├── faq/{loader.py, search.py}
│   ├── router/{base.py, jev.py, llm.py, embedding.py, fallback.py}
│   ├── llm/{base.py, anthropic.py, openai.py, fake.py}
│   ├── chat/{slots.py, service.py}
│   ├── api/{main.py, routes.py}
│   ├── pipeline/cli.py
│   └── eval/{refine_eval.py, router_eval.py, search_eval.py}
├── ui/streamlit_app.py
├── dags/                      # Phase 9
├── reports/                   # 평가 리포트
└── tests/
```

---

## 4. 데이터 모델

### raw_postings
| 컬럼 | 타입 | 설명 |
|---|---|---|
| id | bigserial PK | |
| source | text | `saramin`, `work24`, `sample` |
| source_id | text | 원천 공고 ID |
| source_url | text | 상세 페이지 URL |
| payload | jsonb | API 응답 원본 |
| html | text null | 크롤링한 상세 HTML |
| image_urls | text[] | 상세 페이지의 공고 이미지 |
| raw_hash | text | payload + html 해시 (변경 감지) |
| fetched_at | timestamptz | |
| status | text | 아래 상태 표 참조 |
| error | text null | |

`UNIQUE(source, source_id)`

**상태 값**
| 상태 | 의미 |
|---|---|
| `fetched` | 수집 완료 |
| `skipped_robots` | robots.txt 금지로 상세 미수집 (API 메타데이터만으로 이후 단계 진행) |
| `parsed` | 파싱·OCR 완료 |
| `refined` | 정제 완료 |
| `duplicate` | 다른 공고와 내용 중복으로 판정되어 정제 결과를 만들지 않음 (`duplicate_of` 기록) |
| `indexed` | 청크·임베딩 완료 |
| `failed` | 실패 (`error` 참고, 재시도 대상) |

**재처리 규칙**: 재수집 시 `raw_hash`가 바뀌면 상태를 `fetched`로 되돌리고 이후 단계를 다시 수행한다. 기존 jobs·job_chunks는 갱신한다.

`duplicate_of bigint null` 컬럼 추가 (→ raw_postings.id)

### parsed_postings
| 컬럼 | 타입 |
|---|---|
| id | bigserial PK |
| raw_id | FK → raw_postings, unique |
| text_from_html | text |
| text_from_ocr | text |
| ocr_engine | text |
| ocr_confidence | real null |
| parsed_at | timestamptz |

### jobs
| 컬럼 | 타입 |
|---|---|
| id | bigserial PK |
| raw_id | FK, unique |
| company, title, job_category | text |
| location_sido, location_sigungu | text (regions.csv 기준 정규화) |
| career_type | text (`신입`/`경력`/`무관`) |
| career_min, career_max | int null |
| education, employment_type | text |
| salary_text | text null |
| required_skills, preferred_skills | text[] |
| responsibilities, requirements, preferences | text |
| deadline | date null |
| source_url | text |
| refine_model, refine_prompt_version | text |
| content_hash | text (중복 판별) |
| refined_at | timestamptz |

인덱스: `(location_sido, location_sigungu)`, `(career_type, career_min)`, `deadline`, `GIN(required_skills)`, `content_hash`

### job_chunks
| 컬럼 | 타입 |
|---|---|
| id | bigserial PK |
| job_id | FK → jobs ON DELETE CASCADE |
| chunk_type | text (`summary`/`responsibilities`/`requirements`/`preferences`) |
| content | text |
| embedding | vector(1024) |
| embed_model | text |

인덱스: `HNSW (embedding vector_cosine_ops)`, (선택) pg_bigm GIN on `content`

### faq_items
| id, question, answer, tags(text[]), embedding vector(1024) |

### chat_logs
| id, session_id, user_message, route, route_confidence, router_name, slots(jsonb), retrieved_job_ids(bigint[]), answer, latency_ms(jsonb), created_at |

---

## 5. Phase별 구현

### Phase 0 — 프로젝트 기반
**작업**
1. uv 프로젝트, 디렉터리 구조 생성. `.gitignore`에 `data/` 포함하되 `data/faq/`, `data/ref/`, `data/eval/*.labels.jsonl` 은 예외
2. `docker-compose.yml`: `pgvector/pgvector:pg16` + app 서비스. pg_bigm은 `docker/db.Dockerfile`로 선택 빌드(기본 비활성)
3. `config.py` + `.env.example`
   - `DATABASE_URL`, `LLM_PROVIDER`(fake/anthropic/openai), `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`
   - `ROUTER`(jev/llm/embedding), `JEV_API_KEY`
   - `OCR_ENGINE`(fake/paddle/easyocr)
   - `SARAMIN_API_KEY`, `WORK24_API_KEY`
   - `CRAWL_ENABLED`(기본 false), `CRAWL_ALLOWED_DOMAINS`, `CRAWL_DELAY_SEC`(3), `CRAWL_MAX_REQUESTS`(200), `CRAWL_CACHE_TTL_HOURS`(24), `CRAWL_USER_AGENT`
4. SQLAlchemy 모델 + Alembic 초기 마이그레이션 (`CREATE EXTENSION vector`)
5. ruff, mypy, pytest, `justfile`(`up / migrate / test / lint / ui`)
6. `CLAUDE.md` 생성 (§8)

**완료 기준**
- `docker compose up -d` 후 `alembic upgrade head` 성공
- `pytest` 통과 (DB 연결 테스트 포함)

---

### Phase 1 — 수집
**작업**
1. `SourceClient` 인터페이스: `fetch(since) -> Iterable[RawPosting]`
2. `sample.py`: **개발용 합성 공고 50건** 생성·로드 (`data/samples/`)
   - 직무·지역·경력 다양하게. 10건은 상세가 이미지에만 있는 케이스(Pillow로 한국어 이미지 생성)
   - **중복 케이스 3건**(내용 같고 ID만 다름)과 **변경 케이스 2건**(재수집 시 내용 수정)을 포함
   - 이 데이터는 개발·테스트 전용이며 Phase 8 평가에는 쓰지 않는다
3. `saramin.py`, `work24.py`: 공식 문서 확인 후 목록 수집 구현. 재시도(지수 백오프), 페이지네이션
4. `crawler.py`: §0-7 규칙 구현
   - robots.txt 캐시·검사, 도메인 허용 목록, 요청 간격, 최대 요청 수, 페이지 캐시
   - 403/429 수신 시 해당 도메인 중단
   - `CRAWL_ENABLED=false`면 크롤링을 건너뛰고 API 메타데이터만 저장
5. upsert: `UNIQUE(source, source_id)`, `raw_hash` 비교로 변경 감지
6. CLI: `jobda ingest --source sample|saramin|work24 [--since] [--crawl/--no-crawl]`

**완료 기준**
- `jobda ingest --source sample` 50건 적재, 재실행 시 신규 0건, 변경 케이스 2건은 `fetched`로 재설정
- 크롤러 단위 테스트: robots 금지 경로 미요청, 요청 간격 준수, 최대 요청 수 초과 시 중단, 429 시 중단 (HTTP mock)

---

### Phase 2 — 파싱 + OCR
**작업**
1. `html_parser.py`: 본문 추출, 스크립트·광고·네비게이션 제거, 공고 이미지 URL 수집
2. `OCREngine` 인터페이스: `extract(image_bytes) -> OCRResult(text, confidence)`
3. **환경 확인을 먼저 한다**: app 컨테이너(Linux, Python 3.12)에서 PaddleOCR 설치·한국어 인식이 되는지 확인. 안 되면 EasyOCR로 전환하고 결과를 보고
4. `paddle.py` / `easyocr.py` / `fake.py`(샘플 이미지의 정답 텍스트 반환)
5. 이미지 다운로드도 §0-7 규칙(허용 도메인, 간격, 캐시)을 따른다
6. 실패 시 `failed` + `error` 기록 후 계속
7. CLI: `jobda parse [--limit N]`

**완료 기준**
- 샘플 50건 `parsed` (fake OCR)
- 실제 OCR 엔진으로 샘플 이미지 10건 인식 성공, 엔진별 문자 정확도(CER) 간단 측정 결과 출력

---

### Phase 3 — LLM 정제
**작업**
1. `regions.py`: 지역 정규화
   - `data/ref/regions.csv`: 행정안전부 행정표준코드(법정동코드) 기반 시/도·시/군/구 목록. 출처와 기준일을 파일 상단 주석 또는 README에 기록
   - `data/ref/region_aliases.csv`: 별칭 사전(예: `강남 → 서울 강남구`, `판교 → 경기 성남시 분당구`). 초안 50개를 만들고 사용자 검토를 요청
   - 매칭 실패 시 원문 보존 + `location_sigungu=null`
2. `schema.py`: `JobPosting` Pydantic 모델 (Literal 제한, 필드별 description)
3. `prompts.py`: 정제 프롬프트 + `REFINE_PROMPT_VERSION`
   - 원문에 없는 정보는 null, 추측 금지
   - 스킬명 정규화 규칙(예: "파이썬" → "Python")
4. `refiner.py`: HTML 텍스트 + OCR 텍스트 → LLM structured output → 검증, 실패 시 에러 메시지 포함해 최대 2회 재시도
5. `dedup.py`: `content_hash` 계산. 이미 존재하면 `duplicate` 상태 + `duplicate_of` 기록
6. CLI: `jobda refine [--limit N] [--model]`

**완료 기준**
- 샘플 50건 = `refined` 47건 + `duplicate` 3건 (fake 기준), 검증 실패 0건
- 실제 LLM 사용 시 건당 비용·평균 지연시간 로그 출력

---

### Phase 4 — 청킹 + 임베딩 + 인덱싱
**작업**
1. `chunker.py`: 공고 → `summary`, `responsibilities`, `requirements`, `preferences` (빈 섹션 제외)
2. `embedder.py`: bge-m3(배치), fake(결정적 벡터)
3. `indexer.py`: `job_chunks` 저장, `indexed`. 재정제 공고는 청크 삭제 후 재생성
4. HNSW 인덱스 마이그레이션
5. (선택) pg_bigm: `docker/db.Dockerfile` 사용 시에만 활성화. 비활성 시 skills 배열 매칭으로 대체
6. CLI: `jobda index`, `jobda run-all --source sample`

**완료 기준**
- `jobda run-all --source sample` 한 번으로 수집~인덱싱 완료
- refined 공고 수와 청크 수가 기대값과 일치

---

### Phase 5 — 검색
**작업**
1. `filters.py`: 조건 → SQL WHERE (지역, 경력, 고용형태, 마감 전)
2. `vector.py`: 필터 + 코사인 거리 정렬, 공고 단위 중복 제거(청크 최고점)
   - 필터가 강할 때 결과 부족 문제를 **테스트로 먼저 재현**한 뒤 해결: pgvector 버전 확인 후 `hnsw.iterative_scan`, 부족 시 후보 확대 재시도
3. `keyword.py`: required_skills 배열 매칭 (+ pg_bigm 활성 시 본문 검색)
4. `hybrid.py`: RRF 결합
5. `rerank.py`: v1 규칙 기반(필수 스킬 일치율, 경력 적합도) + 검색 점수 가중합. v2(선택) cross-encoder
6. CLI: `jobda search "질의" [--location] [--career]` (디버깅용)

**완료 기준**
- "서울 강남구, 경력 3년 이하" 필터 시 조건 밖 공고 0건
- 강한 필터에서 결과 부족 재현 테스트 → 해결 후 통과

---

### Phase 6 — 라우터 + 대화 + API
**작업**
1. FAQ
   - `data/faq/faq.yaml` 템플릿과 예시 5개를 만든다. **나머지 15~25개는 사용자가 작성**하므로, 작성 후 알려달라고 보고한다
   - `faq/loader.py`로 `faq_items` 적재·임베딩, `faq/search.py`로 유사도 검색. 유사도가 낮으면 "관련 FAQ가 없다"고 답변
2. 라우터
   - `Route` enum: `recommend`, `faq`, `smalltalk`, `out_of_scope`
   - `Router.route(message, history) -> RouteDecision(route, confidence, router_name, latency_ms)`
   - `jev.py`(§0-6), `llm.py`, `embedding.py`, `fallback.py`(임계값 미만이면 LLM 라우터로 재판정)
3. 슬롯 추출 (`chat/slots.py`): `{job_category, location, career_years, skills, employment_type}`, 대화 누적, 지역은 Phase 3의 `regions.py`로 정규화. 필수 슬롯(직무 또는 스킬)이 없으면 되묻기
4. 대화 흐름 (`chat/service.py`): 라우팅 → 슬롯 → 검색 → 리랭킹 → 답변(추천 이유 + 링크). **검색 결과에 없는 공고는 언급하지 않는다**(답변 후 공고 ID 검증)
5. `chat_logs` 기록
6. API: `POST /chat`, `GET /jobs/{id}`, `GET /health`, `POST /admin/pipeline/run`(로컬 전용)

**완료 기준**
- fake 어댑터만으로 4개 Route 모두 정상 응답
- 통합 테스트: 라우팅, 슬롯 되묻기, 추천, FAQ, 지어낸 공고 차단 각 1개 이상

---

### Phase 7 — 데모 UI
**작업**
1. `ui/streamlit_app.py`: 채팅 화면 + 사이드바(간단 프로필 입력: 경력, 스킬, 희망 지역)
2. 추천 결과를 카드로 표시(회사, 제목, 지역, 경력, 매칭 스킬, 원문 링크)
3. 디버그 토글: 라우트·신뢰도·추출 슬롯·단계별 지연시간 표시 (면접 시연용)
4. `just ui`로 실행, docker-compose에 ui 서비스 추가

**완료 기준**
- 브라우저에서 "강남 백엔드 신입 공고 추천해줘" → 카드 표시, 디버그 정보 확인 가능

---

### Phase 8 — 평가
**원칙**
- 평가는 **실제 수집 공고**로 한다. 합성 샘플(Phase 1)과 fake 어댑터 데이터는 평가에 쓰지 않는다
- 정답 라벨은 **사용자가 직접 작성**한다. Claude Code는 라벨링 도구와 템플릿, 지표 계산 코드만 만든다
- 라벨 파일에는 공고 원문을 넣지 않고 ID와 라벨만 저장한다

**작업**
1. 라벨링 도구: `jobda eval label refine|router|search` — 터미널 또는 Streamlit 페이지에서 공고/질문을 하나씩 보여주고 라벨 입력
2. 평가셋 규모 기준
   - 정제: 실제 공고 50건의 필드 정답 (`refine.labels.jsonl`)
   - 라우터: 질문 200개 + 정답 Route (구어체·오타·애매한 질문 포함) (`router.labels.jsonl`)
   - 검색: **인덱스 공고 300건 이상**인 상태에서 질의/프로필 30개, 각 질의의 관련도 라벨 0/1/2 (`search.labels.jsonl`). 후보는 여러 검색 방식 결과를 합친 풀에서 뽑아 라벨링(pooling)
3. `refine_eval.py`: 필드별 정확도(정확 일치), 스킬 F1. OCR 엔진별 비교(선택)
4. `router_eval.py`: 3종 + fallback 조합의 정확도, 클래스별 F1, p50/p95 지연시간, 1,000건당 비용, 임계값별 곡선
5. `search_eval.py`: Recall@10, NDCG@10 — 벡터 단독 / 하이브리드 / 하이브리드+리랭킹, 임베딩 모델 비교(선택)
6. MLflow 기록 + `reports/*.md` 표 생성

**완료 기준**
- `jobda eval all`로 세 평가 실행 및 리포트 생성
- 라벨 파일이 없으면 "라벨링이 필요하다"는 안내와 함께 종료

---

### Phase 9 — 운영화 + README
**작업**
1. Airflow DAG: `ingest → parse → refine → index` 일 1회, 증분 처리, 실패 건 재시도
2. 마감 공고를 검색 대상에서 제외하는 일일 작업
3. app 멀티스테이지 Dockerfile, docker-compose에 api·ui·airflow
4. JSON 구조화 로그 + trace id
5. README
   - 프로젝트 소개(이름 뜻), 데모 GIF, 아키텍처 다이어그램
   - 설계 결정 이유: pgvector 단일 DB, 목록은 API·상세는 규칙 있는 크롤링, 라우터 3종 비교, 하이브리드 검색
   - Phase 8 평가 결과 표
   - 실행 방법(30분 안에 데모까지)
   - 데이터 수집 안내(개인 포트폴리오·학습 목적, 재배포 없음)

**완료 기준**
- 새 환경에서 README대로 30분 안에 데모 UI 동작
- §0-2 성공 기준 충족

---

## 6. 테스트 전략
- 단위: 크롤러 규칙, 파서, 지역 정규화, 스키마 검증, 중복 판별, 청커, 필터→SQL, RRF, 리랭킹, 지어낸 공고 차단
- 통합: docker-compose Postgres + fake 어댑터로 전체 파이프라인
- 외부 호출은 항상 mock. 실제 키·네트워크가 필요한 테스트는 `@pytest.mark.live`로 분리

---

## 7. 포트폴리오 강조 포인트
1. 목록 API + 규칙 있는 크롤링(robots, 속도 제한, 캐시) 수집 설계
2. OCR + LLM 정제와 정확도 수치, 중복·변경 공고 처리
3. pgvector 단일 DB로 필터 + 벡터 + 키워드 검색
4. 필터 + HNSW 결과 부족 문제 재현과 해결
5. 라우터 3종 정량 비교와 fallback 임계값 결정 근거
6. 검색 단계별 품질 개선 수치
7. 지어낸 공고를 막는 답변 검증

---

## 8. CLAUDE.md 초안 (Phase 0에서 생성)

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
- Python 3.12, 타입 힌트 필수, ruff + mypy 통과
- 외부 서비스는 src/jobda/*/base.py 인터페이스를 통해서만 호출
- 설정값은 config.py에서만 읽는다
- 스키마 변경은 Alembic 마이그레이션으로만

## 명령
- 실행: docker compose up -d && uv run alembic upgrade head
- 테스트: uv run pytest -m "not live"
- 린트: uv run ruff check . && uv run mypy src
- 파이프라인: uv run jobda run-all --source sample
- UI: just ui
```

---

## 9. Claude Code 프롬프트 예시

```
IMPLEMENTATION_PLAN.md를 읽고 Phase 0만 구현해줘. 끝나면 완료 기준을 실행해서 결과 보여줘.
```
```
Phase 1 진행해줘. 크롤러는 §0-7 규칙별로 테스트를 먼저 작성하고 구현해.
```
```
Phase 5 진행해줘. 강한 필터에서 결과가 부족해지는 문제를 테스트로 먼저 재현해줘.
```

---

## 10. 변경 이력
- v2: 목적·성공 기준·Non-goals 추가, Jev 정의 추가, 크롤링 규칙 추가, 중복/변경 공고 상태 정의, FAQ 출처 정의, 평가셋 분리·규모 기준, Phase 5 분할(검색 / 라우터·대화·API / 데모 UI), Phase 번호 정리, parsed_postings PK, 지역 정규화 사전 출처, pg_bigm 별도 이미지, OCR 환경 확인 단계
