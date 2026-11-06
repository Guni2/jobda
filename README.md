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

`jobda seed`는 실제 시드를 적용하고 fixture 모드를 해제합니다. **실제 두 사이트는 `enabled=true`입니다.** 기본 3초 간격·사이트별 실행당 100요청 한도를 유지합니다.

```powershell
cd backend
uv run jobda seed
uv run jobda pattern-test --site saramin --save
uv run jobda pattern-test --site jobkorea --save
uv run jobda crawl --site all
uv run jobda run --steps parse,dedup
```

`pattern-test`는 첫 페이지 전체의 공고별·필드별 표와 요약을 출력합니다. 원본·파싱·실행 테이블에는 쓰지 않고 캐시만 사용합니다. `--save`를 붙이면 활성 상세 패턴의 `last_test`에 요약만 저장합니다. 수집과 테스트는 브라우저 하나로 순서대로 실행하세요. 실제 이미지 OCR에는 `OCR_ENGINE=easyocr`와 `ml` extra가 필요합니다. `parse,dedup`은 OpenAI 정제를 호출하지 않습니다.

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

- 사람인: 본문 `.user_content` 렌더링 대기와 `www.saraminimage.co.kr` 이미지 허용 목록을 설정했습니다. 이번 실제 브라우저는 `ERR_ABORTED`/`ERR_EMPTY_RESPONSE`로 정상 DOM을 받지 못해 전체 성공률을 측정하지 못했습니다. 우회하지 않았습니다.
- 잡코리아: 실제 첫 페이지 23건의 회사·제목·접수기간 100%, 본문 텍스트 73.91%, 이미지 XPath 91.30%. iframe 문서에 본문 XPath를 적용합니다. 이미지형 본문 6건 때문에 텍스트 90% 기준은 미달입니다. `file1`·`file2.jobkorea.co.kr`의 robots `Disallow: /`를 지켜 이미지를 건너뜁니다.
- 실제 수집 raw 23건·parsed 23건·duplicate 0건. 기존 합성 데이터와 별도 집계했습니다. EasyOCR 실행도 확인했으며 OpenAI 정제는 실행하지 않았습니다.
- 두 사이트의 `posted_at` XPath는 현재 화면의 **접수 시작일**입니다. 게시 등록일과 같은 의미인지 검토가 필요합니다.
- 실제 OpenAI 키·bge-m3를 사용한 실사이트 `run-all`은 실행하지 않았습니다.
- 지역 별칭 50개는 검토용 초안이며, FAQ 예시 5개 검토와 나머지 15~25개 작성이 필요합니다.
- 비용 가드는 저장된 일일 비용을 기준으로 답변 생성을 제한합니다. 라우팅·조건 추출과 동시 요청까지 포함한 엄격한 비용 예약은 이번 구현에 포함하지 않습니다.

완료 커밋, Task별 검증, 판단·TODO·robots 결과는 [실행 보고서](docs/superpowers/plans/2026-11-06-jobda-slice1-execution-report.md)에 있습니다.
