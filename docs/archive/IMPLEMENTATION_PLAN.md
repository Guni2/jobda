# 잡다 (JobDa) — 구현 플랜

> **잡다**: "Job을 잡다". 채용공고 추천 RAG 파이프라인 + AI 상담 서비스.

> 이 문서는 Claude Code가 단계(Phase)별로 구현하기 위한 플랜입니다.
> **한 번에 한 Phase만 구현**하고, 각 Phase의 "완료 기준"을 모두 통과한 뒤 다음으로 넘어갑니다.

---

## 0. 프로젝트 개요

채용공고 데이터를 수집 → OCR/파싱 → LLM 정제 → PostgreSQL(pgvector)에 적재하고,
사용자의 질문을 라우터(Jev 또는 대체 구현)로 분기해 **메타데이터 필터 + 하이브리드 검색 + 리랭킹** 결과를 근거로 LLM이 공고를 추천하는 서비스.

```
[수집] 공식 API / 샘플 데이터
   ↓ raw_postings 저장
[파싱] HTML 파싱 + 이미지 OCR
   ↓
[정제] LLM structured output → Pydantic 검증
   ↓ jobs 저장
[청킹/임베딩] 섹션별 청크 → bge-m3 임베딩
   ↓ job_chunks 저장
──────────────────────────────────────
[질문] → [라우터] ─┬─ recommend → 필터 + 하이브리드 검색 → 리랭킹 → LLM 답변
                   ├─ faq       → 고정 답변/FAQ 검색
                   ├─ smalltalk → LLM 직접 답변
                   └─ out_of_scope → 안내 메시지
```

### 원칙
- **데이터 수집은 공식 API만 사용**한다(사람인 오픈 API, 고용24 채용정보 API). 채용 사이트 무단 크롤링 코드는 작성하지 않는다.
- 원본 공고 데이터는 git에 커밋하지 않는다(`data/` 는 `.gitignore`).
- 외부 서비스(LLM, Jev, OCR, 임베딩)는 모두 **인터페이스 + 어댑터**로 분리해 교체 가능하게 만든다.
- 외부 API의 엔드포인트·파라미터는 추측하지 말고 공식 문서를 확인한 뒤 구현한다. 확인이 안 되면 `TODO(verify-docs)` 주석을 남기고 사용자에게 알린다.
- 모든 Phase는 **API 키 없이도 샘플 데이터와 Fake 어댑터로 끝까지 동작**해야 한다.

---

## 1. 기술 스택

| 영역 | 선택 |
|---|---|
| 언어/패키지 | Python 3.12, uv |
| API 서버 | FastAPI, Uvicorn |
| DB | PostgreSQL 16 + pgvector, (선택) pg_bigm |
| ORM/마이그레이션 | SQLAlchemy 2.x, Alembic, psycopg 3 |
| 검증/설정 | Pydantic v2, pydantic-settings |
| OCR | PaddleOCR (korean) — 어댑터로 분리 |
| 임베딩 | BAAI/bge-m3 (sentence-transformers, 1024차원) |
| LLM | Anthropic / OpenAI — 어댑터로 분리 |
| 라우터 | Jev 어댑터 + LLM 라우터 + 임베딩 라우터 (비교용) |
| 스케줄링 | Phase 6에서 Airflow (그 전엔 CLI) |
| 실험 관리 | MLflow |
| 테스트/품질 | pytest, ruff, mypy |
| 인프라 | Docker, docker-compose |

---

## 2. 디렉터리 구조

```
jobda/
├── CLAUDE.md                  # Claude Code용 작업 규칙 (Phase 0에서 생성)
├── IMPLEMENTATION_PLAN.md
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
├── .env.example
├── alembic/
├── data/                      # gitignore
│   ├── samples/               # 개발용 샘플 공고 (합성 데이터)
│   └── eval/                  # 평가셋
├── src/jobda/
│   ├── config.py
│   ├── db/
│   │   ├── models.py
│   │   └── session.py
│   ├── ingest/
│   │   ├── base.py            # SourceClient 인터페이스
│   │   ├── saramin.py
│   │   ├── work24.py
│   │   └── sample.py          # 샘플 파일 로더
│   ├── parse/
│   │   ├── html_parser.py
│   │   └── ocr/
│   │       ├── base.py        # OCREngine 인터페이스
│   │       ├── paddle.py
│   │       └── fake.py
│   ├── refine/
│   │   ├── schema.py          # JobPosting Pydantic 스키마
│   │   ├── prompts.py
│   │   └── refiner.py
│   ├── index/
│   │   ├── chunker.py
│   │   ├── embedder.py
│   │   └── indexer.py
│   ├── search/
│   │   ├── filters.py
│   │   ├── vector.py
│   │   ├── keyword.py
│   │   ├── hybrid.py          # RRF 결합
│   │   └── rerank.py
│   ├── router/
│   │   ├── base.py            # Router 인터페이스, Route enum
│   │   ├── jev.py
│   │   ├── llm.py
│   │   ├── embedding.py
│   │   └── fallback.py        # 신뢰도 낮으면 다른 라우터로
│   ├── llm/
│   │   ├── base.py
│   │   ├── anthropic.py
│   │   ├── openai.py
│   │   └── fake.py
│   ├── chat/
│   │   ├── slots.py           # 조건(지역/경력/직무) 추출
│   │   └── service.py         # 전체 대화 흐름
│   ├── api/
│   │   ├── main.py
│   │   └── routes.py
│   ├── pipeline/
│   │   └── cli.py             # ingest / parse / refine / index 명령
│   └── eval/
│       ├── refine_eval.py
│       ├── search_eval.py
│       └── router_eval.py
├── dags/                      # Phase 6
└── tests/
```

---

## 3. 데이터 모델

### raw_postings (수집 원본)
| 컬럼 | 타입 | 설명 |
|---|---|---|
| id | bigserial PK | |
| source | text | `saramin`, `work24`, `sample` |
| source_id | text | 원천 공고 ID |
| payload | jsonb | API 응답 원본 |
| html | text null | 상세 HTML |
| image_urls | text[] | 공고 이미지 |
| fetched_at | timestamptz | |
| status | text | `fetched` → `parsed` → `refined` → `indexed` / `failed` |
| error | text null | 실패 사유 |

`UNIQUE(source, source_id)`

### parsed_postings
| 컬럼 | 타입 |
|---|---|
| raw_id | FK → raw_postings |
| text_from_html | text |
| text_from_ocr | text |
| ocr_engine | text |
| parsed_at | timestamptz |

### jobs (LLM 정제 결과)
| 컬럼 | 타입 |
|---|---|
| id | bigserial PK |
| raw_id | FK, unique |
| company | text |
| title | text |
| job_category | text |
| location_sido / location_sigungu | text |
| career_type | text (`신입`/`경력`/`무관`) |
| career_min / career_max | int null |
| education | text |
| employment_type | text |
| salary_text | text null |
| required_skills | text[] |
| preferred_skills | text[] |
| responsibilities | text |
| requirements | text |
| preferences | text |
| deadline | date null |
| source_url | text |
| refine_model | text |
| refine_prompt_version | text |
| content_hash | text (중복 판별) |
| refined_at | timestamptz |

인덱스: `(location_sido, location_sigungu)`, `(career_type, career_min)`, `deadline`, `GIN(required_skills)`, `content_hash`

### job_chunks
| 컬럼 | 타입 |
|---|---|
| id | bigserial PK |
| job_id | FK → jobs ON DELETE CASCADE |
| chunk_type | text (`responsibilities`/`requirements`/`preferences`/`summary`) |
| content | text |
| embedding | vector(1024) |
| embed_model | text |

인덱스: `HNSW (embedding vector_cosine_ops)`, (선택) pg_bigm GIN on `content`

### chat_logs (평가·디버깅용)
| 컬럼 | 타입 |
|---|---|
| id, session_id, user_message, route, route_confidence, router_name, slots(jsonb), retrieved_job_ids(bigint[]), answer, latency_ms(jsonb), created_at |

---

## 4. Phase별 구현

### Phase 0 — 프로젝트 기반
**작업**
1. uv 프로젝트 생성, 위 디렉터리 구조 생성
2. `docker-compose.yml`: `pgvector/pgvector:pg16` 이미지 + 앱 서비스
3. `config.py`: pydantic-settings로 `.env` 로드. `.env.example` 작성
   - `DATABASE_URL`, `LLM_PROVIDER`(fake/anthropic/openai), `ANTHROPIC_API_KEY`, `OPENAI_API_KEY`, `ROUTER`(jev/llm/embedding), `JEV_API_KEY`, `OCR_ENGINE`(fake/paddle), `SARAMIN_API_KEY`, `WORK24_API_KEY`
4. SQLAlchemy 모델 + Alembic 초기 마이그레이션 (`CREATE EXTENSION vector` 포함)
5. ruff, mypy, pytest 설정. `make` 또는 `justfile`로 `up / migrate / test / lint` 명령
6. `CLAUDE.md` 생성 (아래 "8. CLAUDE.md 초안" 내용)

**완료 기준**
- `docker compose up -d` 후 `alembic upgrade head` 성공
- `pytest` 통과 (DB 연결 테스트 1개 이상)

---

### Phase 1 — 수집 (Ingest)
**작업**
1. `SourceClient` 인터페이스: `fetch(since: datetime) -> Iterable[RawPosting]`
2. `sample.py`: `data/samples/*.json` 로더. **합성 공고 50건**을 생성해 둔다
   - 직무 다양하게(백엔드, AI/ML, 데이터, 프론트, 기획 등), 지역·경력 섞기
   - 그중 10건은 상세 내용이 이미지에만 있는 케이스로 만든다(이미지 파일도 생성: Pillow로 한국어 텍스트 렌더링)
3. `saramin.py`, `work24.py`: 공식 API 문서를 확인 후 구현. 키가 없으면 실행 시 명확한 에러
   - 요청 간 딜레이, 재시도(지수 백오프), 페이지네이션
4. upsert: `UNIQUE(source, source_id)` 기준, 변경 없으면 skip
5. CLI: `jobda ingest --source sample|saramin|work24 [--since]`

**완료 기준**
- `jobda ingest --source sample` 로 50건 적재, 재실행 시 중복 0건
- 클라이언트 단위 테스트 (HTTP는 mock)

---

### Phase 2 — 파싱 + OCR
**작업**
1. `html_parser.py`: 본문 텍스트 추출, 스크립트/광고/네비게이션 제거, 이미지 URL 수집
2. `OCREngine` 인터페이스: `extract(image_bytes) -> OCRResult(text, confidence)`
3. `paddle.py` (korean), `fake.py` (샘플 이미지에 대응하는 정답 텍스트 반환)
4. 이미지 다운로드 → OCR → `parsed_postings` 저장, 상태 `parsed`
5. 실패 시 `status=failed`, `error` 기록 후 다음 건 계속
6. CLI: `jobda parse [--limit N]`

**완료 기준**
- 샘플 50건 전부 `parsed` 상태 (fake OCR 기준)
- paddle 엔진으로 샘플 이미지 10건 OCR 성공 (설치 가능한 환경에서)

---

### Phase 3 — LLM 정제
**작업**
1. `schema.py`: `JobPosting` Pydantic 모델 (jobs 테이블 필드와 동일, 필드별 description 포함)
   - `career_type` 등은 `Literal`로 제한, 지역은 시/도·시/군/구로 정규화
2. `prompts.py`: 정제 프롬프트. **버전 상수**(`REFINE_PROMPT_VERSION = "v1"`) 관리
   - 원문에 없는 정보는 null로 두고 추측 금지
   - 스킬명 정규화 규칙(예: "파이썬" → "Python")
3. `refiner.py`: HTML 텍스트 + OCR 텍스트를 합쳐 LLM 호출 → structured output → Pydantic 검증
   - 검증 실패 시 에러 메시지를 넣어 최대 2회 재시도
   - `content_hash` 계산(회사+제목+요건 정규화 후 해시)으로 중복 공고 skip
4. LLM 어댑터: `LLMClient.structured(prompt, schema) -> BaseModel`. fake 어댑터는 샘플의 정답 JSON 반환
5. CLI: `jobda refine [--limit N] [--model]`

**완료 기준**
- 샘플 50건 `refined` 상태, 검증 실패 0건 (fake 기준)
- 실제 LLM 키가 있을 때 50건 정제 후 비용/건, 평균 지연시간 로그 출력

---

### Phase 4 — 청킹 + 임베딩 + 인덱싱
**작업**
1. `chunker.py`: 공고 1건 → `summary`(회사·제목·직무·지역·경력 요약), `responsibilities`, `requirements`, `preferences` 청크
2. `embedder.py`: `Embedder` 인터페이스, bge-m3 구현(배치 처리), 테스트용 fake(결정적 랜덤 벡터)
3. `indexer.py`: `job_chunks` 저장, 상태 `indexed`. 재정제된 공고는 기존 청크 삭제 후 재생성
4. HNSW 인덱스 생성 마이그레이션
5. (선택) pg_bigm 확장 + `content` GIN 인덱스. 설치 불가 시 skills 배열 매칭으로 대체
6. CLI: `jobda index`, 그리고 전체 실행 `jobda run-all --source sample`

**완료 기준**
- `jobda run-all --source sample` 한 번으로 수집~인덱싱 완료
- 청크 수 = 공고 수 × 4 (빈 섹션 제외)

---

### Phase 5 — 검색 + 라우팅 + 채팅 API
**작업**

**5-1. 검색**
1. `filters.py`: 슬롯 → SQL WHERE (지역, 경력, 고용형태, 마감 안 지남)
2. `vector.py`: 필터 + `ORDER BY embedding <=> :q`. 공고 단위로 중복 제거(청크 최고점)
   - 필터가 강할 때 결과가 부족해지는 문제: `SET hnsw.iterative_scan` 사용 (pgvector 버전 확인 후). 결과 수가 limit 미만이면 후보 확대 재시도
3. `keyword.py`: required_skills 배열 매칭 + (가능하면) pg_bigm 검색
4. `hybrid.py`: RRF(k=60)로 벡터·키워드 순위 결합
5. `rerank.py`: 사용자 프로필(스킬, 경력) ↔ 공고 매칭 점수
   - v1: 규칙 기반 점수(필수 스킬 일치율, 경력 범위 적합도) + 검색 점수 가중합
   - v2(선택): cross-encoder 리랭커(bge-reranker-v2-m3)

**5-2. 라우터**
1. `Route` enum: `recommend`, `faq`, `smalltalk`, `out_of_scope`
2. `Router.route(message, history) -> RouteDecision(route, confidence, router_name, latency_ms)`
3. 구현 3종
   - `jev.py`: Jev API 문서 확인 후 구현(선택지 = Route 값). 접근 권한이 없으면 `TODO(verify-docs)` 남기고 skip 가능하게
   - `llm.py`: tool calling 또는 structured output으로 분류
   - `embedding.py`: Route별 예시 문장 임베딩과 코사인 유사도
4. `fallback.py`: 1차 라우터 confidence < 임계값(설정값, 기본 0.7)이면 LLM 라우터로 재판정

**5-3. 슬롯 추출 + 대화 흐름**
1. `slots.py`: LLM structured output으로 `{job_category, location, career_years, skills, employment_type}` 추출. 대화 기록에서 누적
2. 필수 슬롯(직무 또는 스킬 중 하나)이 없으면 되묻는 응답 생성
3. `service.py`: 라우팅 → 슬롯 → 검색 → 리랭킹 → LLM 답변(추천 이유 + 공고 링크). 검색 결과에 없는 공고는 언급 금지
4. 모든 단계 지연시간과 결과를 `chat_logs`에 저장

**5-4. API**
- `POST /chat` `{session_id, message, profile?}` → `{answer, route, jobs[], debug?}`
- `GET /jobs/{id}`
- `GET /health`
- `POST /admin/pipeline/run` (로컬 전용)

**완료 기준**
- fake 어댑터만으로 `/chat` 이 4개 Route 모두 정상 응답
- "강남 백엔드 신입 공고 추천해줘" → 필터 조건에 맞는 공고만 반환
- 통합 테스트: 라우팅 · 슬롯 되묻기 · 추천 흐름 각 1개 이상

---

### Phase 6 — 평가 (포트폴리오 핵심)
**작업**
1. 평가셋 구축 (`data/eval/`)
   - `refine_gold.jsonl`: 공고 50건의 정답 필드
   - `router_eval.jsonl`: 질문 200개 + 정답 Route (구어체, 오타, 애매한 질문 포함)
   - `search_eval.jsonl`: 질의/프로필 30개 + 관련 공고 ID 목록
2. `refine_eval.py`: 필드별 정확도(정확 일치/스킬 F1), OCR+LLM vs VLM 비교(선택)
3. `router_eval.py`: 라우터 3종 + fallback 조합의 정확도, 클래스별 F1, p50/p95 지연시간, 1,000건당 비용
4. `search_eval.py`: Recall@10, NDCG@10 — 벡터 단독 / 하이브리드 / 하이브리드+리랭킹 비교, 임베딩 모델 2~3종 비교(선택)
5. 결과를 MLflow에 기록하고 `reports/` 에 마크다운 표로 저장

**완료 기준**
- `jobda eval all` 한 번으로 세 평가 실행 및 리포트 생성

---

### Phase 7 — 운영화
**작업**
1. Airflow DAG: `ingest → parse → refine → index` (일 1회), 증분 처리, 실패 건 재시도 태스크
2. 마감 공고 처리: 매일 `deadline < today` 공고를 검색 대상에서 제외
3. 앱 Dockerfile(멀티스테이지), docker-compose에 api·airflow 서비스 추가
4. 구조화 로그(JSON) + 요청별 trace id
5. 간단한 대시보드(선택): 라우트 분포, 평균 지연, 실패율
6. README: 아키텍처 다이어그램, 설계 결정 이유(pgvector 선택, 공식 API 사용, 라우터 비교), 평가 결과 표, 실행 방법

**완료 기준**
- 새 환경에서 README 순서대로 따라 하면 30분 안에 `/chat` 동작
- README에 Phase 6 평가 결과 표 포함

---

## 5. 설정값 (config 기본값)

| 키 | 기본값 |
|---|---|
| `EMBED_MODEL` | `BAAI/bge-m3` |
| `EMBED_DIM` | `1024` |
| `SEARCH_TOP_K` | `20` |
| `RERANK_TOP_N` | `5` |
| `RRF_K` | `60` |
| `ROUTER_CONFIDENCE_THRESHOLD` | `0.7` |
| `REFINE_MAX_RETRIES` | `2` |
| `INGEST_REQUEST_DELAY_SEC` | `1.0` |

---

## 6. 테스트 전략
- 단위 테스트: 파서, 스키마 검증, 청커, 필터→SQL 변환, RRF, 리랭킹 점수
- 통합 테스트: docker-compose의 Postgres를 사용, fake 어댑터로 파이프라인 전체 실행
- 외부 API는 항상 mock. 실제 키가 필요한 테스트는 `@pytest.mark.live` 로 분리하고 기본 실행에서 제외

---

## 7. 포트폴리오에서 강조할 포인트
1. 공식 API 기반 수집 설계 (법적 리스크 고려)
2. OCR + LLM 정제 파이프라인과 정제 정확도 수치
3. pgvector 단일 DB로 필터 + 벡터 + 키워드 검색 (전용 벡터DB를 쓰지 않은 이유)
4. 필터 + HNSW 결과 부족 문제와 해결 과정
5. 라우터 3종(Jev / LLM / 임베딩) 정량 비교와 fallback 설계
6. 하이브리드 검색 + 리랭킹 단계별 품질 개선 수치

---

## 8. CLAUDE.md 초안 (Phase 0에서 그대로 생성)

```markdown
# CLAUDE.md

## 작업 방식
- IMPLEMENTATION_PLAN.md의 Phase를 하나씩 구현한다. 지시받은 Phase 범위 밖의 코드는 만들지 않는다.
- 각 Phase 끝에 완료 기준을 직접 실행해 확인하고, 결과를 요약해 보고한다.
- 외부 API 스펙은 추측하지 않는다. 문서 확인이 필요하면 TODO(verify-docs)를 남기고 보고한다.
- 채용 사이트 크롤링 코드는 작성하지 않는다. 수집은 공식 API와 샘플 데이터만 사용한다.

## 코드 규칙
- Python 3.12, 타입 힌트 필수, ruff + mypy 통과
- 외부 서비스는 src/jobda/*/base.py 인터페이스를 통해서만 호출
- 설정값은 config.py에서만 읽는다 (os.environ 직접 접근 금지)
- 새 테이블/컬럼은 반드시 Alembic 마이그레이션으로 추가

## 명령
- 실행: docker compose up -d && uv run alembic upgrade head
- 테스트: uv run pytest -m "not live"
- 린트: uv run ruff check . && uv run mypy src
- 파이프라인: uv run jobda run-all --source sample
```

---

## 9. Claude Code에 넣을 프롬프트 예시

```
IMPLEMENTATION_PLAN.md를 읽고 Phase 0만 구현해줘. 끝나면 완료 기준을 실행해서 결과 보여줘.
```
```
Phase 1 진행해줘. 샘플 데이터 50건 생성부터 시작하고, saramin/work24 클라이언트는 공식 문서 확인이 안 되면 TODO로 남겨.
```
```
Phase 5-1 검색만 먼저 구현하고, 필터가 강할 때 결과 개수가 부족해지는지 테스트 케이스로 재현해줘.
```
