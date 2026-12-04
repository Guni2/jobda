# 잡다 운영·개발 인수인계

잡다는 서울 채용공고를 수집해 대화로 추천하는 포트폴리오다. 운영자는 아침에 Windows PC를 켜고 “잡다 기동” 또는 “잡다 재기동”을 요청하는 방식으로 운영한다. 작업 위치는 `C:\포토폴리오\jobda`, 셸은 PowerShell, 운영 시각은 한국 시간이다.

## 마지막으로 확인한 상태

2026-12-04 07:44 KST에 꺼져 있던 Docker Desktop을 시작했다. `db`, `api`, `scheduler`, `tunnel` 모두 실행 중이었고 PostgreSQL은 healthy였다. 공개 홈, 관리자 화면, 당일 관제 API와 사이트 목록 API에서 HTTP 200을 확인했다. 공개 `/api/health` 응답은 `{"ok":true,"db":true}`였다. 스케줄러 로그에 다음 실행이 `2026-12-04T08:00:00+09:00`로 찍혔다. 이 점검은 8시 수집 시작 전까지의 상태다.

당시 브랜치는 `feat/jobda-slice1`이었다. Worker, D1 마이그레이션, 일부 사용자·관리자 화면을 포함해 수정 파일과 미추적 파일이 많다. 작업 인수 시 `git status --short --branch`로 현재 작업 트리를 확인한다. 다른 PC에서 Git을 새로 체크아웃하면 미커밋 파일은 따라오지 않는다.

## 아침 기동 절차

저장소 루트에서 실행한다. Docker가 꺼져 있으면 Linux 엔진의 named pipe를 찾지 못한다는 오류가 나온다. 이때 Docker Desktop을 시작하고 `docker info`가 성공할 때까지 기다린다.

```powershell
Set-Location 'C:\포토폴리오\jobda'
Start-Process -FilePath 'C:\Program Files\Docker\Docker\Docker Desktop.exe' -WindowStyle Hidden
docker info --format '{{.ServerVersion}}'
docker compose up -d db api scheduler tunnel
docker compose --profile cloudflare ps
docker compose logs --since 5m --tail 20 scheduler
```

이미 가동 중인 서비스의 **재시작**을 요청받으면 먼저 관제의 최근 실행 상태를 확인한다. 수집 도중 스케줄러를 재시작하면 해당 작업이 끊길 수 있다. 실행 중인 수집이 없고 설정 변경 없이 프로세스만 다시 띄울 때는 `docker compose restart db api scheduler tunnel`을 사용한다. Docker 자체가 꺼져 있었다면 위 기동 절차로 네 프로세스가 새로 시작된다. 일반 기동에 볼륨 삭제나 데이터 초기화는 필요 없다.

공개 경로를 아래와 같이 검증한다. 페이지 응답에 더해 health의 두 값까지 true인지 확인해야 터널을 통한 API와 DB 연결을 확인할 수 있다.

```powershell
$base = 'https://jobda-portfolio.hollow-helm.workers.dev'
(Invoke-WebRequest -UseBasicParsing "$base/").StatusCode
Invoke-RestMethod "$base/api/health"
curl.exe -s -o NUL -w "%{http_code}" "$base/admin"
curl.exe -s -o NUL -w "%{http_code}" "$base/api/admin/overview"
```

## 서비스와 데이터 위치

| 구성 요소 | 역할과 기준 파일 |
| --- | --- |
| Cloudflare Worker | `cloudflare/worker.js`와 `wrangler.jsonc`. Next.js 정적 결과물 `web/out`을 배포하고 계정, 게스트 제한, 관리자 접근을 처리한다. 채팅·공고·관제 요청은 `JOBDA_API` 바인딩으로 원본 API에 전달한다. |
| Cloudflare Tunnel | 로컬 `tunnel` 컨테이너가 Cloudflare와 Compose 내부 `api:8000`을 연결한다. 로컬 API의 Windows 포트는 점검 당시 `127.0.0.1:18080`이었다. 실제 매핑은 `docker compose port api 8000`으로 확인한다. |
| FastAPI와 PostgreSQL | `backend/src/jobda/api/`, `db/models.py`. 채용공고, 수집 실행·단계, 검색 벡터, 질문 로그 등을 처리한다. PostgreSQL 16 + pgvector 데이터는 Compose의 `jobda_db` 볼륨에 있다. |
| 수집기 | 상시 `scheduler`와 일회성 `worker`가 Python 파이프라인을 사용한다. 실행 명령·시간대·마운트는 `docker-compose.yml`에 있다. `data/`는 호스트 마운트이며 모델 캐시는 별도 볼륨이다. |
| Cloudflare D1 | `ACCOUNTS` 바인딩. 계정·세션·최근 대화·질문 사용량·게스트 활동을 관리한다. 스키마 이력은 `cloudflare/migrations/`, 계정 처리는 `cloudflare/accounts.js`에 있다. PostgreSQL 스키마 이력은 별도로 `backend/alembic/`에 있다. |
| 가용성 점검 | `cloudflare/monitor/`는 홈과 health를 5분마다 확인하도록 구성한 별도 Worker다. 오늘 점검 범위는 메인 서비스이며 모니터 배포·알림 수신 상태는 확인하지 않았다. |

현재 구성은 PC의 전원·네트워크·Docker가 유지되는 동안 원본 API와 수집기를 제공한다. PC를 끄면 Cloudflare의 정적 화면이 열릴 수 있어도 로컬 공고 검색·파이프라인은 중단된다. 운영 환경 파일은 `.env`, `.env.tunnel`이며 Cloudflare 측에도 시크릿이 있다. 비밀번호·토큰·실제 환경 파일 내용은 문서와 로그 공유에서 제외한다.

## 크롤링과 파이프라인 관제

- 매일 **08:00, 10:00, 12:00, 14:00, 16:00, 18:00 KST**에 시작한다. `backend/src/jobda/pipeline/schedule.py`는 현재보다 뒤에 있는 가장 가까운 시각을 고른다. PC가 꺼진 동안 놓친 회차는 시작 시 자동 보충하지 않는다. 작업은 순차 실행되므로 장시간 실행 후에도 끝난 시각을 기준으로 다음 회차를 고른다.
- `backend/seeds/sites.json`에 사람인과 잡코리아 두 사이트가 있고, 각각 IT·영상·디자인·영업·교육·회계·마케팅·인사 서울 피드가 있다. 사이트 관리에 두 행이 보이는 구성이며 내부적으로 16개 목록을 순회한다. 운영 수집은 웹 목록과 상세 페이지를 읽는다. 기존 사람인 API 모듈과 과거 API 오류 기록도 저장소에 남아 있다.
- 스케줄러는 피드당 최대 3페이지를 요청한다. 페이지 수는 신규 공고 수를 보장하지 않는다. 중복 공고, 캐시, 요청 예산, 차단, 상세 조회 실패에 따라 결과가 달라진다. 확인할 코드는 `crawl/crawler.py`, `crawl/saramin_html.py`, `pipeline/steps.py`다(모두 `backend/src/jobda/` 아래).
- 처리 순서는 상세 수집 → 파싱·OCR → 정제 → 임베딩·적재다. 관리자 `/admin`에서 한국 날짜를 선택한 뒤 최근 실행 상태와 단계별 입력·출력·실패를 본다. 실행 초기에 단계 집계가 아직 0일 수 있다. 단계 실패 합계와 현재 실패 상태인 공고 수는 다른 지표다. 원인 조사 시 단계 메타데이터의 피드별 결과·요청 예산·오류와 같은 시간대 스케줄러 로그를 함께 확인한다.
- 운영자가 누락 회차의 실제 수집까지 요청했고 다른 실행이 없을 때 사용할 일회 명령은 `docker compose run --rm worker uv run --extra ml jobda run-all --site all --max-pages 3`이다. 원본 사이트 요청 및 정제 비용이 발생할 수 있다. 단순 가동 확인에는 위의 읽기 전용 점검으로 충분하다.
- `jobda seed --fixtures`는 공유 데이터 경로에 `.fixture-mode`를 만들고 테스트용 사이트를 등록한다. README의 fixture 예시는 격리된 개발 환경용이다. 운영 설정과 테스트 데이터를 구분한다.

## 사용자 기능과 관리자 접근

| 화면 | 현재 동작 |
| --- | --- |
| 홈 `/` | 비회원도 자유 질문 또는 추천 질문으로 브라우저당 첫 답변을 받을 수 있다. 첫 답변이 표시된 뒤 로그인 모달이 열린다. 닫아도 답변은 남고 후속 질문에 로그인이 필요하다. 게스트에게 최근 대화 목록은 표시하지 않는다. |
| 계정 `/account` | 회원가입·로그인·로그아웃, 회원별 최근 대화 저장을 지원한다. 회원 무료 질문은 계정당 5개다. 한도 안내에는 월 1,000원, 연 10,000원, 연간 2,000원 절약이 표시된다. 이는 가격 안내이며 실제 결제 연동을 전제하지 않는다. |
| 파이프라인·사이트 | 사용자 홈 → 로그인 · 회원가입 → 관리자로 로그인 → 홈 우측 상단 **관리자 화면**에서 조회한다. 사이트 관리는 읽기 전용이다. 관리자 세션 없이 접근하면 화면은 홈으로 이동(303), 관제 API는 401을 반환한다. |
| 통계·사용자 집계 | `/admin/members`는 질문 건수·서비스 이용·키워드 등 통계, `/admin/users`는 계정별·비회원 질문 집계다. 질문 원문·답변·오케스트레이터 판단을 조회하는 상세 API에는 관리자 인증이 필요하다. |

채팅 UI는 `web/app/page.tsx`, 공통 인증 폼은 `web/components/user/AccountForm.tsx`, 질문 한도·접근 권한은 `cloudflare/worker.js`가 기준이다. 추천 및 지역 해석은 `backend/src/jobda/chat/`와 `refine/regions.py`를 본다. 서비스는 서울 수집을 우선하며 타 지역 질문의 응답 문구도 확인 대상이다. 운영자가 실제 사용자 통계에서 테스트 질문을 제외하길 원하므로 UI 검증은 로컬 또는 모의 응답으로 한다.

## 변경·검증·배포

1. 프런트엔드는 `web`에서 `npm.cmd test`, `npm.cmd run build`로 검증한다. 빌드 결과는 `web/out`이다. 정적 UI만 수정해도 공개 사이트에 반영하려면 Worker 자산을 다시 배포해야 한다.
2. Python 변경은 `backend`에서 `uv run pytest -m "not live"`로 확인한다. DB 통합 검증은 별도 PostgreSQL + pgvector 테스트 DB를 `TEST_DATABASE_URL`에 지정한다. 설정이 없으면 DB 테스트가 건너뛰어진다. 운영 DB를 테스트 대상으로 지정하지 않는다.
3. Worker 배포는 인증된 Wrangler로 **저장소 루트**에서 실행한다. D1 스키마를 변경한 경우 `npx.cmd wrangler d1 migrations list ACCOUNTS --remote --config wrangler.jsonc`로 대상을 확인하고 `npx.cmd wrangler d1 migrations apply ACCOUNTS --remote --config wrangler.jsonc` 후 `npx.cmd wrangler deploy --config wrangler.jsonc`로 앱을 배포한다. 코드만 바꿨다면 필요한 빌드와 배포만 진행한다. 배포 후 공개 health와 변경한 화면의 실제 동작을 확인한다.
4. Python 서비스와 스케줄러 변경은 로컬 Docker에 반영한다. Compose가 일부 소스를 configs로 마운트하므로 대상 파일과 서비스를 확인한다. 이미지·의존성 변경까지 반영할 때는 수집 상태를 확인하고 `docker compose up -d --build api scheduler`를 사용한다. PostgreSQL 마이그레이션은 Alembic으로 관리한다.

## 장애별 첫 확인

| 증상 | 확인 순서 |
| --- | --- |
| 홈은 열리지만 질문이나 관제가 실패한다 | 공개 `/api/health` → 실제 로컬 API 포트의 `/api/health` → `docker compose logs --since 15m --tail 80 api tunnel`. 로컬만 정상이면 터널 연결과 Worker 바인딩을 본다. Worker 예외라면 발생 시각과 Cloudflare Ray ID로 Worker 로그를 대조한다. |
| 정각이 지났는데 화면이 0건이다 | 한국 날짜·부팅 시각 → 스케줄러의 `next scheduled run` → 당일 overview의 `last_run` → 스케줄러 로그와 단계 메타데이터 순서로 본다. 시작 여부와 적재 완료를 구분한다. |
| 로그인이나 한도 동작만 실패한다 | Worker 응답 코드와 D1 마이그레이션을 본다. 게스트 첫 질문 처리 중 중복 요청은 409, 사용 후 후속 질문은 401, 회원 5건 소진은 402, 요청 빈도 제한은 429다. |
| API가 뜨지 않는다 | `docker compose --profile cloudflare ps`에서 DB health를 확인하고 `docker compose logs --since 15m --tail 80 db api`로 원인을 좁힌다. 데이터 볼륨을 유지한 채 복구한다. |
