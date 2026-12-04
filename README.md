# 🎯 잡다 · Jobda

**채용공고, 검색하지 말고 물어보세요.**

[![Live Demo](https://img.shields.io/badge/Live_Demo-바로_써보기-3B82F6?style=flat-square&logo=cloudflare&logoColor=white)](https://jobda-portfolio.hollow-helm.workers.dev/)
![Python](https://img.shields.io/badge/Python-3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![pgvector](https://img.shields.io/badge/PostgreSQL-pgvector-4169E1?style=flat-square&logo=postgresql&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js-16-000000?style=flat-square&logo=nextdotjs&logoColor=white)
![Cloudflare](https://img.shields.io/badge/Cloudflare-Workers·D1·Tunnel-F38020?style=flat-square&logo=cloudflare&logoColor=white)
![tests](https://img.shields.io/badge/tests-294_+_26_passed-22C55E?style=flat-square)

> *“강남에서 신입이 지원할 만한 백엔드 공고 있어?”*

서울 채용공고를 매일 모아 정제하고, 자연어 질문에 맞는 공고를 **원문 링크와 함께** 추천하는 서비스입니다. 수집부터 OCR, LLM 정제, 하이브리드 검색, 대화형 추천, 운영 관제까지 혼자 설계하고 구현해 실제로 배포했습니다.

**[▶ 시연 페이지](https://jobda-portfolio.hollow-helm.workers.dev/)** · [배포 구조](#배포-구조와-보안) · [로컬 실행](#로컬에서-실행하기) · [운영 인수인계](HANDOFF.md)

<p align="center">
  <img src="docs/images/home.png" alt="잡다 사용자 홈 화면: 자연어 입력창, 지역·경력 조건 칩, 추천 질문, 이번 주 많이 찾은 공고 카드" width="720" />
</p>

<sub>사용자 홈. 질문을 입력하거나 추천 질문을 누르면 조건에 맞는 공고를 카드로 받습니다. 지역·경력 칩으로 조건을 좁힐 수 있습니다.</sub>

- 📥 **누적 8,286건 수집, 7,825건 검색 가능:** 하루 6회(08~18시, 2시간 간격) 자동으로 수집합니다. 2026-12-04 기준 수치입니다.
- 🔄 **하루 1,444건, 4단계 통과율 100%:** 상세 수집부터 파싱·OCR, LLM 정제, 임베딩·적재까지 모든 단계를 끝까지 통과했습니다. 단계마다 입력, 출력, 실패 원인을 기록합니다.
- 💸 **공고 한 건 정제 비용 약 $0.004:** 같은 날 1,444건을 정제하는 데 LLM 비용 $5.47이 들었습니다. 내용 해시로 중복 공고 4,301건을 미리 걸러 낸 결과입니다. 일일 예산 상한을 넘으면 호출을 멈춥니다.
- 🛡 **차단을 우회하지 않는 수집:** robots.txt를 확인하고 요청 간격 3초, 실행당 요청 수 상한을 지킵니다. 캡차를 만나면 우회하지 않고 해당 피드를 건너뛴 뒤 관제 화면에 남깁니다.
- ✅ **테스트:** 백엔드 pytest **294개**, 웹 Vitest **26개**가 통과합니다. ruff와 mypy, ESLint와 TypeScript strict를 적용합니다.

**목차**: [주요 기능](#주요-기능) · [동작 원리](#질문-하나가-추천이-되기까지) · [운영 관제](#운영-관제) · [배포 구조와 보안](#배포-구조와-보안) · [기술 스택](#기술-스택) · [로컬 실행](#로컬에서-실행하기) · [자주 묻는 질문](#자주-묻는-질문)

## 주요 기능

| 사용자 | 운영자 |
| --- | --- |
| 자연어 질문 또는 추천 질문으로 시작 | 수집·파싱·정제·적재 단계별 입력, 출력, 실패 원인 확인 |
| 지역·경력 조건 칩으로 검색 범위 좁히기 | 최근 7일 적재 추이와 사이트별 수집량 |
| “마포로 바꿔줘”처럼 대화 중에 조건 변경 | 질문 추이, 인기 키워드, 회원과 비회원의 사용량 비교 |
| 추천 카드(회사, 지역, 마감 D-day)에서 원문 공고로 이동 | 질문 원문, 실제 답변, 오케스트레이터의 라우팅 판단 열람 |
| 회원 가입 후 최근 대화 이어 가기 | 사이트별 수집 규칙과 robots.txt 확인 시각 |

비회원은 브라우저당 질문 1회, 회원은 계정당 무료 질문 5회를 쓸 수 있습니다. 정기권 모달은 가격 안내 단계까지 구현했습니다.

## 질문 하나가 추천이 되기까지

```mermaid
flowchart LR
    subgraph 수집 파이프라인
      A[상세 수집<br/>사람인 · 잡코리아] --> B[파싱 · OCR<br/>텍스트 · 이미지 공고]
      B --> C[LLM 정제<br/>스키마 구조화 · 중복 제거]
      C --> D[임베딩 · 적재<br/>청크 단위]
    end
    D --> E[(PostgreSQL<br/>+ pgvector)]
    Q[사용자 질문] --> R{오케스트레이터}
    R -->|공고 추천| S[조건 추출<br/>키워드 + 벡터 검색<br/>RRF 결합]
    R -->|서비스 안내| F[FAQ 답변]
    E --> S
    S --> K[추천 카드<br/>+ 원문 링크]
```

1. **수집:** 서울 지역의 IT, 영상, 디자인, 영업, 교육, 회계, 마케팅, 인사 피드를 사이트마다 최대 3페이지씩 돕니다. 사람인은 공식 Open API 수집 경로도 구현했습니다(`SARAMIN_API_KEY`).
2. **파싱:** 상세 페이지의 본문을 추출합니다. 본문이 이미지로만 된 공고는 OCR(EasyOCR 또는 PaddleOCR) 경로로 보냅니다.
3. **정제:** LLM 구조화 출력으로 회사, 직무, 지역, 경력, 마감일을 정해진 스키마로 뽑습니다. 지역명은 별칭 사전으로 표준화합니다.
4. **색인:** 공고를 청크로 나눠 임베딩하고 pgvector에 저장합니다.
5. **추천:** 오케스트레이터가 질문이 추천 요청인지 서비스 안내인지 먼저 가릅니다. 추천이면 질문에서 조건(슬롯)을 뽑아 필터로 걸고, 키워드 검색과 벡터 검색의 순위를 **Reciprocal Rank Fusion**으로 합칩니다.
6. **근거 제시:** 답변에 나온 공고만 카드로 보여 줍니다. 맞는 공고가 없으면 관련 없는 카드를 띄우지 않습니다.

## 운영 관제

<p align="center">
  <img src="docs/images/admin.png" alt="잡다 관리자 파이프라인 관제 화면: 새 수집·정제 완료·DB 적재·실패·검색 가능 공고 KPI와 4단계 데이터 파이프라인 통과율" width="860" />
</p>

<sub>관리자 화면의 파이프라인 관제. 단계별 처리량과 통과율, 중복 스킵 건수, LLM 비용, 차단 기록을 날짜별로 봅니다. 5초마다 갱신됩니다.</sub>

## 배포 구조와 보안

```mermaid
flowchart LR
    U[사용자 브라우저] --> W[Cloudflare Worker]
    W --> S[Next.js 정적 화면]
    W --> D[(D1<br/>계정 · 세션 · 대화)]
    W -->|Cloudflare Tunnel| A[FastAPI<br/>추천 · 관제 API]
    A --> P[(PostgreSQL + pgvector)]
    C[수집 스케줄러<br/>Docker] --> P
```

| 항목 | 처리 방식 |
| --- | --- |
| 원본 API 노출 | 운영 PC의 `127.0.0.1`에만 바인딩하고 Cloudflare Tunnel로만 연결합니다. 외부에서 직접 접근할 수 없습니다. |
| 관리자 API | Worker가 D1 세션으로 관리자 로그인을 확인한 뒤에만 서버 측 토큰을 붙여 호출합니다. 브라우저에는 토큰이 내려가지 않습니다. |
| 남용 방지 | 로그인 시도와 비회원 질문에 IP 단위 rate limit을 겁니다. 회원은 질문 횟수를 D1에서 차감합니다. |
| 비용 통제 | `DAILY_LLM_BUDGET_USD`로 LLM 일일 예산 상한을 둡니다. |
| 비밀 관리 | API 키, 관리자 비밀번호, 내부 토큰은 `.env`와 Wrangler secret에만 둡니다. 저장소에는 빈 값이 든 `.env.example`만 올립니다. |

## 기술 스택

| 영역 | 사용 기술 |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, uv, ruff, mypy |
| 검색·AI | PostgreSQL + pgvector, 하이브리드 검색(RRF), OpenAI 구조화 출력, LLM 라우터, EasyOCR·PaddleOCR |
| 수집 | Selenium, 사람인 Open API, robots.txt 준수 정책, 페이지 캐시 |
| Frontend | Next.js 16, React 19, TypeScript strict, ESLint, Vitest |
| Infra | Cloudflare Workers · D1 · Tunnel, Docker Compose |

외부 서비스(LLM, OCR, 임베딩)는 모두 어댑터 인터페이스 뒤에 두었습니다. 그래서 `fake` 구현으로 바꾸면 키 없이 전체 흐름을 돌릴 수 있습니다.

## 로컬에서 실행하기

Docker Desktop과 Node.js 22.12 이상이 필요합니다. 아래 예시는 **합성 공고**로 동작하므로 실제 사이트에 접속하지 않고, 유료 API 키도 필요 없습니다.

```powershell
Copy-Item .env.example .env
docker compose up -d db
docker compose build worker api
docker compose run --rm worker uv run --extra ml alembic upgrade head
docker compose run --rm worker uv run --extra ml jobda seed --fixtures
docker compose run --rm worker uv run --extra ml jobda run-all --site all
docker compose run --rm worker uv run --extra ml jobda faq load
docker compose up -d api
cd web; npm ci; npm run dev
```

브라우저에서 http://localhost:3000 을 엽니다. 로그인, D1 세션, 관리자 접근 제어는 배포 환경의 Cloudflare Worker가 맡습니다.

### 테스트

```powershell
cd backend; uv run pytest -m "not live"; uv run ruff check .; uv run mypy src
cd web; npm test; npm run lint; npm run build
```

DB 통합 테스트를 포함하려면 별도 PostgreSQL 테스트 DB를 가리키는 `TEST_DATABASE_URL`을 지정합니다. 지정하지 않으면 해당 테스트는 건너뜁니다.

## 자주 묻는 질문

**Q. 시연 페이지에서 답변이 오지 않아요.**
화면과 로그인은 Cloudflare에서 항상 동작합니다. 추천 검색은 운영 PC의 Docker에서 실행되는 API와 DB를 거치므로, PC가 꺼져 있으면 응답하지 않을 수 있습니다.

**Q. 잡코리아 공고는 왜 적나요?**
잡코리아 일부 피드는 캡차로 막힙니다. 잡다는 차단을 우회하지 않습니다. 해당 피드를 건너뛰고 관제 화면에 `captcha`로 기록합니다.

**Q. LLM이 없는 공고를 지어내지 않나요?**
추천 카드는 검색 결과에 실제로 있는 공고 ID만 씁니다. 답변에 근거 공고가 없으면 카드를 띄우지 않고, 모든 카드에 원문 링크를 붙입니다.

**Q. 관리자 화면은 어떻게 보나요?**
사용자 화면에서 **로그인 · 회원가입 → 관리자로 로그인 → 홈 오른쪽 위 관리자 화면** 순서로 들어갑니다. 관리자 계정이 필요합니다.

## 코드 둘러보기

| 관심사 | 시작 파일 |
| --- | --- |
| 수집 대상과 사이트별 규칙 | [`backend/seeds/sites.json`](backend/seeds/sites.json) |
| 파이프라인 | [`pipeline/cli.py`](backend/src/jobda/pipeline/cli.py) · [`pipeline/steps.py`](backend/src/jobda/pipeline/steps.py) |
| 대화와 검색 | [`chat/service.py`](backend/src/jobda/chat/service.py) · [`search/hybrid.py`](backend/src/jobda/search/hybrid.py) |
| 사용자·운영 화면 | [`web/app/page.tsx`](web/app/page.tsx) · [`web/app/admin/page.tsx`](web/app/admin/page.tsx) |
| 인증과 저장 | [`cloudflare/worker.js`](cloudflare/worker.js) · [`cloudflare/migrations/`](cloudflare/migrations/) |
| 운영 절차 | [`HANDOFF.md`](HANDOFF.md) |

---

<sub>수치는 2026-12-04 운영 관제 기준입니다. 저장소에는 개발용 합성 데이터와 수집 규칙만 들어 있습니다. 운영 계정, 사용자 대화, 수집한 원문은 배포 환경에서 따로 관리합니다. 채용 정보 출처는 사람인과 잡코리아입니다.</sub>
