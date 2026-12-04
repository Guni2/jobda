<div align="center">

# 🎯 잡다 · Jobda

**자연어로 묻고, 근거와 함께 추천받는 서울 채용공고 검색 서비스**

> “강남에서 신입이 지원할 만한 백엔드 공고 있어?”

[![Live Demo](https://img.shields.io/badge/Live_Demo-바로_써보기-3B82F6?style=for-the-badge&logo=cloudflare&logoColor=white)](https://jobda-portfolio.hollow-helm.workers.dev/)

![Python](https://img.shields.io/badge/Python_3.12-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![PostgreSQL](https://img.shields.io/badge/PostgreSQL_+_pgvector-4169E1?logo=postgresql&logoColor=white)
![Next.js](https://img.shields.io/badge/Next.js_16-000000?logo=nextdotjs&logoColor=white)
![TypeScript](https://img.shields.io/badge/TypeScript-3178C6?logo=typescript&logoColor=white)
![Cloudflare Workers](https://img.shields.io/badge/Cloudflare_Workers_+_D1-F38020?logo=cloudflare&logoColor=white)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

</div>

---

## 한눈에 보기

| | |
| --- | --- |
| **무엇을** | 사람인·잡코리아의 서울 채용공고를 모아 정제하고, 대화형으로 찾아 주는 서비스 |
| **어떻게** | 수집 → 파싱(OCR 포함) → LLM 정제 → 임베딩 → 키워드 + 벡터 **하이브리드 검색(RRF)** |
| **차별점** | 추천마다 **원문 링크**를 제공하고, 운영자는 수집 단계와 답변 경로를 관제 화면에서 추적 |
| **배포** | Cloudflare Worker(화면·인증·D1) + Tunnel 너머의 FastAPI·PostgreSQL |

> **🔗 시연:** https://jobda-portfolio.hollow-helm.workers.dev/
> 원본 API와 DB는 운영 PC의 Docker에서 실행합니다. PC가 꺼져 있으면 추천 기능이 응답하지 않을 수 있습니다.

## ✨ 주요 기능

### 사용자
- 💬 **자연어 질문:** 추천 질문을 누르거나 자유롭게 물어볼 수 있습니다. 지역·경력 칩으로 조건을 좁힙니다.
- 🃏 **추천 카드:** 회사, 직무, 지역, 마감 D-day를 보여 주고, 원문 공고로 바로 연결합니다.
- 🔁 **대화형 조건 변경:** 대화 중에 "마포로 바꿔줘" 같은 말로 조건을 바꿔 다시 찾을 수 있습니다.
- 👤 **계정과 이력:** 비회원은 브라우저당 1회, 회원은 무료 5회까지 질문할 수 있고, 최근 대화를 이어 갈 수 있습니다.

### 운영자
- 📊 **파이프라인 관제:** 수집·파싱·정제·적재 각 단계의 입력, 출력, 실패 원인을 보여 줍니다.
- 📈 **사용 지표:** 질문 추이, 인기 키워드, 회원과 비회원의 사용량을 비교합니다.
- 🔍 **답변 추적:** 질문 원문, 실제 답변, 오케스트레이터의 라우팅 판단을 볼 수 있습니다.

> 관리자 화면은 **로그인 · 회원가입 → 관리자로 로그인 → 홈 오른쪽 위 관리자 화면**에서 들어갑니다.

## 🔄 질문 하나가 추천이 되기까지

```mermaid
flowchart LR
    A[수집<br/>사람인 API · 잡코리아] --> B[파싱<br/>텍스트 추출 · OCR]
    B --> C[정제<br/>LLM 구조화 · 중복 제거]
    C --> D[색인<br/>청크 · 임베딩]
    D --> E[(PostgreSQL<br/>+ pgvector)]
    Q[사용자 질문] --> R{오케스트레이터}
    R -->|추천| S[조건 추출 → 키워드 + 벡터 검색 → RRF]
    R -->|안내| F[FAQ 답변]
    E --> S
    S --> K[추천 카드 + 원문 링크]
```

1. **수집:** 서울 지역의 IT·영상·디자인·영업·교육·회계·마케팅·인사 피드를 사이트별로 최대 3페이지씩 순회합니다. 사람인은 공식 API로 수집하고, 크롤링할 때는 robots.txt와 요청 간격 규칙을 지킵니다.
2. **파싱과 정제:** 상세 페이지의 텍스트를 추출하고, 이미지 공고는 OCR로 읽습니다. LLM이 공고를 정해진 스키마로 구조화하고, 같은 공고는 내용 해시로 걸러 냅니다.
3. **검색:** 질문에서 지역·경력 같은 조건을 뽑아 필터로 적용합니다. 키워드 검색과 벡터 검색의 순위는 **Reciprocal Rank Fusion**으로 합칩니다.
4. **근거 제시:** 사용자는 원문을 직접 확인하고, 운영자는 처리 과정 전체를 관제 화면에서 봅니다.

## 🏗 배포 구조

```mermaid
flowchart LR
    U[사용자 브라우저] --> W[Cloudflare Worker]
    W --> S[Next.js 정적 화면]
    W --> D[(D1<br/>계정·세션·대화)]
    W -->|VPC Tunnel| A[FastAPI<br/>추천·관제 API]
    A --> P[(PostgreSQL + pgvector)]
    C[Docker 수집 스케줄러<br/>08~18시, 2시간 간격] --> P
```

- **보안 경계:** 원본 API는 `127.0.0.1`에만 바인딩하고 Cloudflare Tunnel로만 연결합니다. 관리자 API는 Worker가 로그인을 확인한 뒤 서버 측 토큰을 붙여서 호출합니다.
- **남용 방지:** 인증 시도와 비회원 질문은 IP 단위 rate limit을 적용합니다. LLM 호출에는 일일 예산 상한(`DAILY_LLM_BUDGET_USD`)이 있습니다.
- **비밀 관리:** API 키와 관리자 비밀번호는 `.env`와 Wrangler secret에만 저장하며 저장소에 커밋하지 않습니다.

## 🧰 기술 스택

| 영역 | 사용 기술 |
| --- | --- |
| Backend | Python 3.12, FastAPI, SQLAlchemy 2, Alembic, uv, ruff, mypy |
| 검색·AI | PostgreSQL + pgvector, 하이브리드 검색(RRF), OpenAI 구조화 출력, LLM 라우터, OCR(EasyOCR/PaddleOCR) |
| 수집 | 사람인 공식 API, Selenium, robots.txt 준수 정책, 페이지 캐시 |
| Frontend | Next.js 16, React 19, TypeScript strict, ESLint |
| Infra | Cloudflare Workers · D1 · Tunnel, Docker Compose |

## 🚀 로컬에서 실행하기

Docker Desktop과 Node.js 22.12 이상이 필요합니다. 아래 예시는 **합성 공고**로 동작하므로 실제 사이트에 접속하지 않고, 유료 모델 키도 필요 없습니다.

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

http://localhost:3000 에서 확인합니다. 로그인, D1 세션, 관리자 접근 제어는 운영 환경의 Cloudflare Worker가 담당합니다.

## ✅ 테스트

```powershell
cd backend; uv run pytest -m "not live"; uv run ruff check .; uv run mypy src
cd web; npm test; npm run lint; npm run build
```

DB 통합 테스트를 돌리려면 별도 PostgreSQL을 가리키는 `TEST_DATABASE_URL`이 필요합니다.

## 📂 코드 둘러보기

| 관심사 | 시작 파일 |
| --- | --- |
| 수집 대상과 사이트별 규칙 | [`backend/seeds/sites.json`](backend/seeds/sites.json) |
| 파이프라인 | [`pipeline/cli.py`](backend/src/jobda/pipeline/cli.py) · [`pipeline/steps.py`](backend/src/jobda/pipeline/steps.py) |
| 대화와 검색 | [`chat/service.py`](backend/src/jobda/chat/service.py) · [`search/hybrid.py`](backend/src/jobda/search/hybrid.py) |
| 사용자·운영 화면 | [`web/app/page.tsx`](web/app/page.tsx) · [`web/app/admin/page.tsx`](web/app/admin/page.tsx) |
| 인증과 저장 | [`cloudflare/worker.js`](cloudflare/worker.js) · [`cloudflare/migrations/`](cloudflare/migrations/) |
| 운영 절차 | [`HANDOFF.md`](HANDOFF.md) |

---

<sub>저장소에는 개발용 합성 데이터와 수집 규칙만 들어 있습니다. 운영 계정, 사용자 대화, 수집한 원문은 배포 환경에서 따로 관리합니다. 채용 정보 출처는 사람인과 잡코리아입니다.</sub>
