# 잡다 — Job을 잡다

공개 채용공고를 수집·정제·검색하고 대화로 추천하는 개인 포트폴리오입니다. 사용자 화면과 파이프라인 관제 화면을 로컬에서 실행합니다.

개인 포트폴리오·학습 목적이며 수집 데이터를 재배포하지 않습니다. 원본 HTML·이미지·비밀값은 Git에 넣지 않습니다.

## 로컬 실행 (PowerShell)

Python 3.12와 uv, Node.js 22.12 이상, Docker Desktop이 필요합니다. 저장소 루트에서 실행하세요. 기존 `.env`가 있으면 덮어쓰지 마세요. 처음 설치할 때만 `Copy-Item .env.example .env`로 Fake 설정을 만듭니다. 실제 API 키는 이 검수에 필요하지 않습니다.

```powershell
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

- 사용자: http://localhost:3000 — “강남 백엔드 신입 공고 추천해줘” → 합성 공고 카드 3개.
- 관리자: http://localhost:3000/admin — 5단계 수치, 단계 선택, 실패 재시도, 지금 실행.
- 반응: http://localhost:3000/admin/reactions — 카드 노출·원문 클릭·피드백 집계.
- 사이트: http://localhost:3000/admin/sites — 설정 편집, 활성 XPath 읽기 전용.
- 상태: http://localhost:8000/api/health

`web/.env.development`가 로컬 API 주소 `http://localhost:8000`과 관리자 토큰 `dev-admin`을 제공합니다. 별도 환경변수 설정 없이 `npm run dev`로 시작합니다. 관리자 토큰은 로컬 검수용 기본값입니다. `NEXT_PUBLIC_ADMIN_TOKEN`은 브라우저에 노출되므로 공개 배포에 사용하지 않습니다. production 빌드에는 개발 환경 파일이 적용되지 않으므로 빌드할 때 로컬 검수용 환경변수를 별도로 지정하세요. 배포는 이번 범위에 포함하지 않습니다.

`seed --fixtures`는 별도 합성 시드와 저장된 HTML을 선택하고 `data/.fixture-mode`로 후속 CLI·관리자 실행에서도 Fake 브라우저를 유지합니다. 이 모드의 실행은 실사이트를 요청하지 않습니다. 캐시도 실제 수집용 `data/raw/`와 분리됩니다.

`jobda seed`는 실제 시드를 적용하고 fixture 모드를 해제합니다. **잡코리아는 크롤링, 사람인은 공식 API 수집(본문 없음, 메타데이터 기반)으로 활성화됩니다.** `SARAMIN_API_KEY`가 없으면 사람인만 `ApiKeyMissing`으로 기록하고 다른 사이트는 계속 수집합니다. XPath·이미지 호스트 설정은 보존합니다. 기본 3초 간격·사이트별 실행당 100요청 한도를 유지합니다. 워커는 `manual` 프로필이므로 `docker compose up -d`는 DB·API만 시작하고, 수집은 명시적인 `docker compose run --rm worker ...`에서 실행합니다.

```powershell
cd backend
uv run jobda seed
uv run jobda pattern-test --site jobkorea --save
uv run jobda crawl --site all
uv run jobda run --steps parse,dedup
```

`pattern-test`는 첫 페이지 전체의 공고별·필드별 표와 요약을 출력합니다. 원본·파싱·실행 테이블에는 쓰지 않고 캐시만 사용합니다. `--save`를 붙이면 활성 상세 패턴의 `last_test`에 요약만 저장합니다. 수집과 테스트는 브라우저 하나로 순서대로 실행하세요. 실제 이미지 OCR에는 `OCR_ENGINE=easyocr`와 `ml` extra가 필요합니다. `parse,dedup`은 OpenAI 정제를 호출하지 않습니다.

## 실제 OpenAI 키를 넣고 실행하는 방법

저장소 루트의 Git 제외 `.env`를 로컬에서 편집하세요. `OPENAI_API_KEY`에 본인 키를 입력합니다. 아래에는 키 값을 싣지 않았습니다. 키는 백엔드에서만 사용하며 `web/`이나 `NEXT_PUBLIC_*`에 넣지 않습니다. 환경변수 사용은 [OpenAI 공식 Quickstart](https://developers.openai.com/api/docs/quickstart/)를 참고하세요.

```dotenv
OPENAI_API_KEY=
LLM_PROVIDER=openai
EMBEDDER=bge-m3
DAILY_LLM_BUDGET_USD=2.0
```

기본 모델은 `config.py`의 `gpt-4o`이며 `OPENAI_MODEL`로 변경할 수 있습니다. 사용 가능한 모델과 실제 단가를 확인한 뒤 `OPENAI_PRICE_IN_PER_MTOK`, `OPENAI_PRICE_OUT_PER_MTOK`를 맞추세요. 예상 정제 비용은 `(입력 토큰 × 입력 단가 + 출력 토큰 × 출력 단가) / 1,000,000`이고 검증 재시도도 추가 호출입니다. `DAILY_LLM_BUDGET_USD`는 현재 저장된 일일 비용에 따라 **채팅 답변 생성**을 제한합니다. 라우팅·조건 추출·배치 refine 및 동시 요청의 비용 예약/강제 중단은 아직 지원하지 않으므로 파이프라인의 엄격한 지출 한도로 간주하지 마세요. 이번 Fake 실행 비용은 $0이며 실제 예상 비용을 측정한 결과는 아닙니다.

이미 `parsed` 상태인 실제 공고는 아래 명령으로 정제·적재합니다. 새로 크롤링하지 않습니다. 로컬 bge-m3는 첫 실행 시 모델 다운로드와 CPU/RAM·디스크가 필요하며 이 환경의 실모델 검증은 남아 있습니다.

```powershell
# 저장소 루트. 위 .env 편집을 먼저 완료하세요.
docker compose build worker api
docker compose run --rm worker uv run --extra ml alembic upgrade head
docker compose run --rm worker uv run --extra ml jobda run --steps refine,index
docker compose run --rm worker uv run --extra ml jobda faq load
docker compose up -d api
```

이번 DB의 실제 잡코리아 23건은 Fake로 이미 `indexed` 상태라 위 정제 명령의 입력이 0건일 수 있습니다. 실모델로 다시 검수할 때만 다음 SQL로 **해당 사이트의 실제 숫자 ID 공고 중 Fake 정제분**을 `parsed`로 되돌린 뒤 위 `refine,index`를 실행하세요. HTML·OCR·해시·공고 ID는 보존하며 정제 결과·청크는 다음 실행에서 갱신됩니다. 다른 임베딩과의 혼합을 피하려면 FAQ도 위 명령으로 다시 임베딩하세요.

```powershell
@'
UPDATE raw_postings
SET status = 'parsed'
WHERE status = 'indexed'
  AND site_id = (SELECT id FROM sites WHERE base_domain = 'www.jobkorea.co.kr')
  AND source_id ~ '^[0-9]{8,}$'
  AND id IN (SELECT raw_id FROM jobs WHERE refine_model = 'fake');
'@ | docker compose exec -T db psql -U jobda -d jobda
```

2026-11-07 실데이터 Fake 검증: 기존 잡코리아 23건 → refine 23건 → index 23건(57청크), 실패 0건. 본문 상태는 `text=17`, `ocr=0`, `image_blocked=6`, `empty=0`입니다. 이미지 차단 6건은 회사·제목·지역·마감 메타데이터만 사용하고 본문 기반 필드를 null로 저장합니다. Fake 결과는 처리 경로 검증용이며 정제 품질·추천 정확도 평가가 아닙니다.

## 검증

저장소 루트의 별도 PowerShell에서 실행합니다.

```powershell
cd backend
uv sync --locked
$env:TEST_DATABASE_URL = 'postgresql+psycopg://jobda:jobda@localhost:5432/jobda_test'
uv run pytest -m 'not live'
uv run ruff check .
uv run mypy src
cd ../web
npm test
npm run lint
npm run build
```

`npm run build`는 `web/out/`에 정적 파일을 생성합니다. `output: "export"`이므로 정적 배포에는 `next start`를 사용하지 않습니다.

선택한 OCR 엔진의 합성 한국어 이미지 live 검증:

```powershell
docker compose run --rm -e OCR_ENGINE=easyocr worker uv run --extra ml pytest tests/test_ocr_live.py -m live -v
```

첫 OCR 실행은 모델 다운로드가 필요합니다. 최종 `ml` extra는 EasyOCR와 sentence-transformers 및 CPU PyTorch를 설치합니다. 기본 실행값은 Fake OCR·Fake LLM·Fake 임베딩입니다. Paddle 어댑터는 보존했지만 최종 extra에 Paddle 패키지는 포함하지 않습니다.

## 실사이트 확인 범위와 제한

2026-11-06에 두 robots.txt의 `User-agent: *` 기준으로 공개 검색 목록·상세 경로가 허용됨을 확인했습니다. 로그인·계정 경로 및 별도 AI 봇 차단 규칙도 있으므로 허용을 사이트 전체 또는 다른 UA에 일반화하지 않습니다. 403/429·캡차·차단 우회는 구현하지 않았습니다.

- 사람인: 2026-11-07 사용자 결정으로 공식 채용 API를 사용합니다. 본문 대신 직무·근무지·경력·급여·키워드를 합성해 기존 정제·색인 단계에 전달하며 `body_status=api`로 구분합니다. 상세 페이지는 요청하지 않습니다. 기존 패턴과 이미지 호스트는 보존하며 robots/pattern-test 대상에서 제외합니다. 원문 링크와 사람인 출처를 표시합니다. TODO(verify-docs): 출처 표기와 저장 제한은 공식 제공자에게 확인해야 합니다. 키 발급 후 실제 `--max-pages 3` QA는 Claude가 별도로 수행합니다.
- 잡코리아: 실제 첫 페이지 23건의 회사·제목·접수기간 100%, 본문 텍스트 73.91%, 이미지 XPath 91.30%. iframe 문서에 본문 XPath를 적용합니다. 이미지형 본문 6건 때문에 텍스트 90% 기준은 미달입니다. `file1`·`file2.jobkorea.co.kr`의 robots `Disallow: /`를 지켜 이미지를 건너뜁니다.
- 실제 수집 raw 23건·parsed 23건·duplicate 0건. 기존 합성 데이터와 별도 집계했습니다. EasyOCR 실행 및 실데이터 Fake refine/index를 확인했으며 실제 OpenAI 정제는 실행하지 않았습니다. 캐시 robots는 요청 예산·간격을 소비하지 않고, 예산 소진은 partial로 기록합니다. 자동 font/media는 차단하며 script/style/xhr/fetch는 렌더링에 사용하고 명시적 수집 예산에서 제외합니다.
- 두 사이트의 `posted_at` XPath는 현재 화면의 **접수 시작일**입니다. 게시 등록일과 같은 의미인지 검토가 필요합니다.
- 실제 OpenAI 키·bge-m3를 사용한 실사이트 `run-all`은 실행하지 않았습니다.
- 지역 별칭 50개는 검토용 초안이며, FAQ 예시 5개 검토와 나머지 15~25개 작성이 필요합니다.
- 비용 가드는 저장된 일일 비용을 기준으로 답변 생성을 제한합니다. 라우팅·조건 추출과 동시 요청까지 포함한 엄격한 비용 예약은 이번 구현에 포함하지 않습니다.

완료 커밋, Task별 검증, 판단·TODO·robots 결과는 [실행 보고서](docs/superpowers/plans/2026-11-06-jobda-slice1-execution-report.md)에 있습니다.
# Jev 의도 라우터

TypeSafe [콘솔](https://console.typesafe.ai)에서 키를 발급받아 로컬 `.env`의
`JEV_API_KEY=`에 입력한다. 키는 커밋하거나 실행 로그에 출력하지 않는다.
기본 `ROUTER=jev`이며 키가 비어 있으면 시작 경고 후 LLM 라우터로 동작한다.
`ROUTER=llm`으로 LLM만 선택할 수 있다. Jev의 confidence가
`ROUTER_CONFIDENCE_THRESHOLD=0.7` 미만이거나 호출이 실패하면 LLM으로 전환한다.
변경 후 `docker compose up -d --build api`로 환경을 다시 적용한다.

[공식 API](https://docs.typesafe.ai/api/system-one)의 Choice를 httpx로 호출한다.
모델은 `JEV_MODEL=jev-1.14.0`, 기본 URL은 `https://api.typesafe.ai/v1`이다.
[공식 가격](https://docs.typesafe.ai/models)은 입력 $0.042/백만 토큰·출력 무료이며
`JEV_PRICE_IN_PER_MTOK`로 바꿀 수 있다. 비용은 LLM 비용과 함께 chat_logs에 합산된다.
관리자 반응 화면은 라우터별 처리 건수·라우팅 평균 지연과 Jev 시도 중 fallback 비율을 표시한다.
실제 호출 테스트는 `uv run pytest -m live tests/test_jev_router.py`로만 실행하며 기본 테스트에서는 제외한다.

