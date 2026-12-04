# 잡다 · Jobda

**“강남에서 신입이 지원할 만한 백엔드 공고 있어?”**

잡다는 서울 채용공고를 모아 자연어로 찾아주는 채용 검색 포트폴리오입니다. 추천 카드에서 원문 공고를 확인하고, 대화 중에 지역이나 직무 조건을 바꿔 다시 찾을 수 있습니다.

**[잡다에서 첫 질문하기 →](https://jobda-portfolio.hollow-helm.workers.dev/)**

## 질문 하나가 추천이 되기까지

1. **공고를 모읍니다.** 사람인과 잡코리아에서 서울 지역의 IT·영상·디자인·영업·교육·회계·마케팅·인사 목록을 순회합니다. 사이트별 8개 피드에서 각각 최대 3페이지를 읽고 중복 공고를 걸러냅니다.
2. **검색할 수 있는 형태로 정리합니다.** 상세 페이지의 텍스트를 추출하고 이미지 공고에는 OCR 경로를 사용합니다. 정제한 공고와 검색용 청크·임베딩을 PostgreSQL에 저장합니다.
3. **질문에 맞는 공고를 찾습니다.** 오케스트레이터가 추천 요청과 서비스 안내를 구분합니다. 추천 경로에서는 지역·경력 등 조건을 적용하고 키워드 검색과 벡터 검색의 순위를 RRF로 합칩니다.
4. **결과의 근거를 보여줍니다.** 사용자는 추천 카드에서 원문을 열 수 있고, 운영자는 수집 단계별 처리 결과와 질문별 답변·처리 경로를 확인할 수 있습니다.

## 화면에서 해볼 수 있는 일

| 사용자 | 운영자 |
| --- | --- |
| 추천 질문을 누르거나 자유롭게 첫 질문 보내기 | 수집·파싱·정제·적재 단계의 입력, 출력, 실패 원인 확인 |
| 첫 답변 뒤 로그인하고 계정별 최근 대화 이어가기 | 최근 질문 추이, 인기 키워드, 회원·비회원 사용량 비교 |
| 공고 원문을 열어 자격 요건과 마감일 확인 | 계정별 질문 원문, 실제 답변, 오케스트레이터 판단 열람 |

비회원은 브라우저당 첫 질문 1회, 회원은 계정당 무료 질문 5회를 사용할 수 있습니다. 정기권 모달은 가격 안내까지 구현되어 있습니다. 관리자 관제는 사용자 화면의 **로그인 · 회원가입 → 관리자로 로그인 → 홈 오른쪽 위 관리자 화면**에서 들어갑니다.

## 배포 구조

```mermaid
flowchart LR
    U[사용자 브라우저] --> W[Cloudflare Worker]
    W --> S[Next.js 정적 화면]
    W --> D[(D1 계정·세션·대화)]
    W --> T[Cloudflare Tunnel]
    T --> A[FastAPI 추천·관제]
    A --> P[(PostgreSQL + pgvector)]
    C[Docker 수집 스케줄러] --> J[사람인 · 잡코리아]
    C --> P
```

웹 화면과 인증은 Cloudflare에서 제공합니다. 원본 API, PostgreSQL과 수집기는 운영 PC의 Docker에서 실행하므로 PC 가동 시간에 검색·수집이 가능합니다. 수집 일정은 한국 시간 **08시부터 18시까지 두 시간마다**입니다.

## 로컬에서 실행하기

Docker Desktop, Node.js 22.12 이상과 npm이 필요합니다. 아래 명령은 **새 개발용 복제본**에서 합성 공고로 파이프라인을 실행하는 예입니다. 실제 사이트 접근이나 유료 모델 키 없이 흐름을 확인할 수 있습니다.

```powershell
Copy-Item .env.example .env
docker compose up -d db
docker compose build worker api
docker compose run --rm worker uv run --extra ml alembic upgrade head
docker compose run --rm worker uv run --extra ml jobda seed --fixtures
docker compose run --rm worker uv run --extra ml jobda run-all --site all
docker compose run --rm worker uv run --extra ml jobda faq load
docker compose up -d api
cd web
npm ci
npm run dev
```

브라우저에서 [로컬 홈](http://localhost:3000)을 엽니다. 로컬 Next 개발 서버는 UI·추천 개발용입니다. 운영의 로그인·D1 세션·관리자 접근 제어는 Cloudflare Worker에서 처리합니다.

## 코드 둘러보기

| 관심사 | 시작 파일 |
| --- | --- |
| 실제 수집 대상과 사이트별 규칙 | [서울 직종별 피드](backend/seeds/sites.json) |
| 파이프라인의 실행 순서 | [CLI](backend/src/jobda/pipeline/cli.py) · [단계 구현](backend/src/jobda/pipeline/steps.py) |
| 대화와 검색 | [채팅 서비스](backend/src/jobda/chat/service.py) · [하이브리드 검색](backend/src/jobda/search/hybrid.py) |
| 사용자·운영 화면 | [사용자 홈](web/app/page.tsx) · [관리자 관제](web/app/admin/page.tsx) |
| 인증과 저장 | [Worker 진입점](cloudflare/worker.js) · [D1 마이그레이션](cloudflare/migrations/) |
| 운영 절차 | [기동·검증·배포 인수인계](HANDOFF.md) |

## 검증

웹은 `web/`에서 `npm test`와 `npm run build`를 실행합니다. 백엔드는 Python 3.12와 uv를 사용하며 `backend/`에서 `uv run pytest -m "not live"`로 오프라인 테스트를 실행합니다. DB 통합 테스트에는 별도의 PostgreSQL 테스트 DB를 가리키는 `TEST_DATABASE_URL`이 필요합니다.

저장소에는 개발용 합성 데이터와 수집 규칙을 포함합니다. 운영 계정 정보, 사용자 대화, 수집한 원문과 운영 데이터베이스는 배포 환경에서 별도로 관리합니다.
