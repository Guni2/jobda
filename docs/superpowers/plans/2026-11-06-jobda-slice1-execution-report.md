# 잡다 실제 수집 실행 보고서 — 2026-11-06 A~E

브랜치: `feat/jobda-slice1`. 아래가 **이번 실행의 최종 상태**다. 하단의 이전 보고서는 과거 Task 1~21 기록이다.

**결과:** iframe·이미지 도메인·패턴 CLI·개발 UX·관제 개선을 구현하고 두 실사이트 시드를 활성화했다. 잡코리아의 실제 첫 페이지 → 상세·iframe → 파싱·중복 판별을 실행했다. **사람인 실제 DOM 확보 및 두 사이트 본문 90% 기준은 미달/미검증이다. 두 사이트 모두 실데이터 동작 완료라고 주장하지 않는다.**

## 이번 커밋

| 작업 | 커밋 | 내용 |
| --- | --- | --- |
| A | `7ad4017` | iframe 저장·추출, `0003`, 이미지 호스트와 robots, 관리자 편집 |
| B | `9d73b8e` | 첫 페이지 전체 `pattern-test`, 표·요약·선택적 `--save` |
| C | `502ada5` | 실제 DOM 시드·활성화, 사이트 오류 격리, CLI `--steps`, 경로 호환 |
| D | `e77f7d2` | 로컬 공개 환경값, 한국어 연결 오류, 변경 없음과 통과율 |
| E | 이 보고서를 포함한 최종 커밋 | 전체 검토 수정·브라우저 자동 다운로드 차단·최종 검증·보고서. 해시는 Git 및 최종 답변으로 제공 |

## 실제 pattern-test

로그인·차단·캡차 우회, 프록시, UA 로테이션 없이 실행했다. 목록은 첫 페이지뿐이다. 기본 간격 3초·사이트별 실행당 최대 100요청·캐시 24시간을 유지했다. `--save` 결과는 활성 상세 패턴의 `crawl_patterns.last_test`에 저장했다. 원본·파싱·실행 테이블에는 pattern-test가 쓰지 않는다.

| 사이트 | 목록/검사 | company | title | posted_at | deadline | body 텍스트 | body_images XPath | 전체 필드 성공 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 사람인 | 정상 목록 DOM 미확보 / 0건 | 미측정 | 미측정 | 미측정 | 미측정 | 미측정 | 미측정 | 미측정 |
| 잡코리아 | 23 / 23 | 23/23 100% | 23/23 100% | 23/23 100% | 23/23 100% | 17/23 73.91% | 21/23 91.30% | 15/23 65.22% |

- 잡코리아 검사 저장 시각: 2026-11-06 20:45:23 KST. 필수 company/title 100%는 충족했다. body는 **추출 텍스트가 있는지**로 계산하며, 이미지 URL 매칭을 본문 텍스트 성공으로 대체하지 않았다. body_images가 없는 텍스트 공고 2건도 해당 필드 실패로 그대로 표시한다.
- 텍스트가 비어 있는 6건은 본문 이미지가 있다. 이미지형 공고 때문에 텍스트 body 90% 기준은 미달이다. 이미지 URL의 존재는 이미지 다운로드·OCR 성공과 다르다.
- 잡코리아 실제 iframe `//*[@id='details-section']//iframe[contains(@src, '/Recruit/GI_Read_Comt_Ifrm')]`의 상대 src를 절대 URL로 해석한다. iframe 문서의 `#detail-content`에서 body/body_images를 추출한다. iframe 변경도 raw_hash에 반영한다.
- 사람인 저장 시각: 2026-11-06 20:47:07 KST. Windows Chrome은 목록과 공개 canonical 상세에서 타임아웃 후 `data:,` 및 `net::ERR_ABORTED`, Docker Chromium 공개 상세는 `net::ERR_EMPTY_RESPONSE`를 보였다. CLI는 목록 URL의 최종 도메인 검증에서 `DomainNotAllowed`를 기록했다. 이 값은 외부 사이트를 수집했다는 뜻이 아니라 정상 URL로 이동하지 못했다는 뜻이다. 0/0을 성공률 0% 또는 100%의 실측값으로 해석하지 않는다.
- 사람인 `.user_content`의 렌더링을 `wait_for`로 기다리도록 설정했다. 이전 공개 canonical DOM에는 본문이 있고 relay DOM은 동적 `view-ajax` 구조였으나, **이번 정상 브라우저 DOM을 확보하지 못해 이 설정의 실제 성공은 검증하지 못했다.** 이전 HTTP 스냅샷이나 합성 픽스처를 이번 실측으로 사용하지 않았다.

## 실제 수집·파싱

실행 명령: `uv run jobda seed`, 두 사이트 `pattern-test --site ... --save`, `uv run jobda crawl --site all`, `jobda run --steps parse,dedup`.

| 실행 | 결과 | 입력 → 출력 | 실패 / 건너뜀 |
| --- | --- | --- | --- |
| run=6 crawl all | partial | 잡코리아 23 → raw 23 | 사람인 목록 오류 1 / 0 |
| run=7 parse (Docker, EasyOCR) | success | raw 23 → parsed 23 | 0 / 0 |
| run=7 dedup | success | 23 → 23 | 0 / duplicate 0 |
| run=8 crawl jobkorea (캐시 재검증) | success | 23 → 신규/변경 0 | 0 / 0, **변경 없음 23** |

이번 실제 수집분: **사람인 raw 0·parsed 0·duplicate 0 / 잡코리아 raw 23·parsed 23·duplicate 0**. 상세 HTML·iframe HTML 각 23건, 다운로드 이미지 1건. 기존 합성 raw 6·parsed 6·duplicate 3과 구분했다. 따라서 전체 DB에는 raw 29·parsed 29·duplicate 3이 있다. 원본 `data/`는 Git에 추가하지 않았다.

실제 본문에서 확인한 호스트만 이미지 허용 목록으로 등록했다: 사람인 `www.saraminimage.co.kr`; 잡코리아 `file1.jobkorea.co.kr`, `file2.jobkorea.co.kr`, `jrsfile.jobkorea.co.kr`. 이미지 전용 허용이며 iframe/상세 이동 도메인을 넓히지 않는다.

`file1.jobkorea.co.kr/robots.txt`와 `file2.jobkorea.co.kr/robots.txt`는 `User-agent: * / Disallow: /`다. 명시적 이미지 수집기는 해당 이미지를 요청하지 않았다. 인라인 data URL 등도 네트워크 이미지 허용 대상이 아니므로 건너뛴다. run=6의 `meta.skipped_images=43`, 저장 이미지 1건이다. EasyOCR은 실제 저장 이미지에 실행됐고 OCR 결과는 22자였다. **parsed 23건은 필수 메타데이터 파싱 성공 건수이며, 23건의 이미지 본문을 모두 읽었다는 뜻이 아니다.** 6개 이미지형 공고의 본문 내용은 robots 제약 때문에 확보하지 못했다.

최종 검토에서 Chrome의 기존 자동 iframe·이미지 로드 경로를 확인해 CDP Fetch 차단을 추가했다. 이제 자동 하위 프레임·이미지·object/embed를 거부하고 명시적인 정책 검사 후 `open`/`fetch_bytes`만 허용한다. 로컬 HTTP 서버의 실제 요청 목록으로 자동 iframe·이미지 요청 0건과 명시적 요청 도착을 검증했다. **초기 실측 당시 자동 하위 리소스 네트워크 전체를 기록하지 않았으므로 그 실행의 Chrome 자동 요청까지 robots를 준수했다고 보증하지 않는다.** 렌더링용 script/style 등 다른 자동 하위 리소스까지 전부 애플리케이션의 100요청 예산에 합산하는 기능은 기존 구조에 없으며 이번에도 구현하지 않았다.

403/429·캡차 응답은 이번 실제 수집에서 확인되지 않았다. 발생 시 해당 사이트 중단은 합성 회귀 테스트로 검증했다. OpenAI 키를 사용하지 않았고 refine/index/run-all은 실행하지 않았다. 실제 파싱은 Windows Selenium이 저장한 캐시를 Docker 워커의 EasyOCR로 읽었으며 `LLM_PROVIDER=fake`, `EMBEDDER=fake`를 명시했다.

## 이번 검증

| 항목 | 통과 | 실패 | 기타 |
| --- | ---: | ---: | --- |
| 백엔드 `uv run pytest` | 119 | 0 | live 3 deselected, 지정 PostgreSQL 테스트 DB 사용 |
| `uv run ruff check .` | 1 실행 | 0 | 전체 백엔드 |
| `uv run mypy src` | 51 소스 파일 | 0 | strict |
| 프론트 `npx vitest run` | 12 | 0 | 6개 파일 |
| `npm run lint` | 1 실행 | 0 | ESLint |
| `npm run build` | 1 실행 | 0 | 정적 빌드 |
| 실제 Selenium live 점검 | 2 | 0 | about:blank, 로컬 HTTP iframe·이미지 차단 |

A 시작 기준은 백엔드 90·프론트 6개였다. A 102/7, B 105/7, C 108/7, D 111/12개 통과 후 각 커밋했다. 기능의 합성 실패 테스트를 먼저 확인하고 구현했다. iframe 추출·프레임 변경·robots·간격·예산, 이미지 허용/비허용, 403/429 중단, 전체 패턴 검사와 무기록/선택 저장, 한국어 연결 오류, 변경 없음 집계·분모 0의 100%를 포함한다.

읽기 전용 최종 리뷰의 중요 지적 2건을 실패 테스트로 재현하고 수정했다: `wait_for=False`인 불완전 DOM은 캐시하지 않고 실패로 처리한다. 상세 중간 오류는 공고별 실패를 집계하고 앞서 저장한 건수와 관제 수치를 보존한다. 추가로 이미지 허용 목록 변경 후 이미지 경로가 달라지면 같은 HTML이어도 다시 파싱하도록 했다. 최종 전체 검증은 119/12개 통과다.

## 판단: 무엇을 왜

1. 사용자 지정 `feat/jobda-slice1`에서 이어서 작업했다. 별도 worktree나 재승인 없이 명시된 A~E 순서를 따랐다.
2. 상세 문서 수집을 `DocumentFetcher`로 공통화했다. 수집과 패턴 테스트가 동일한 iframe·정책·추출 경로를 사용하게 했다. 이미지 호스트는 이미지에만 적용하고 호스트별 robots를 확인한다.
3. 사람인은 네트워크 오류를 우회하거나 기존 HTTP 스냅샷으로 실측을 대체하지 않았다. 본문 렌더링은 미검증으로 남겼다. 활성화는 사용자 지시에 따라 유지하되 오류는 사이트별로 기록해 다른 사이트 결과가 롤백되지 않게 했다.
4. 이미지형 공고를 임의 텍스트로 채워 body 90%를 맞추지 않았다. CDN robots 금지를 지킨 결과와 미달 수치를 그대로 공개한다. 다른 URL·호스트로 같은 이미지를 요청하지 않았다.
5. Chrome의 네트워크 오류 화면이 정상 HTML로 캐시되지 않도록 검사를 추가했다. 브라우저 타임아웃 후 DOM이 준비돼 있는 경우에는 지정 XPath를 기다리고 차단 여부를 검사한다.
6. 기존 `run` 명령은 steps를 위치 인수로 받아 요청한 `--steps`가 실패했다. 회귀 테스트를 먼저 추가하고 옵션으로 수정했다.
7. 테스트 DB는 Alembic 이력 없이 기존 `create_all` 스키마를 갖고 있었다. 현재 모델과의 컬럼 차이가 신규 두 컬럼뿐임을 확인하고 `0002` stamp 후 `0003`을 적용했다. 운영 DB는 정상 `0002 → 0003` 업그레이드했다. 데이터 삭제는 하지 않았다.
8. Windows 수집 캐시를 기존 Docker OCR 워커에서 읽기 위해 새 경로는 POSIX 구분자로 저장하고 기존 역슬래시도 파싱 시 해석한다. 별도 OCR 엔진이나 로컬 ML 환경을 추가하지 않았다.
9. `web/.env.development`는 사용자가 지정한 공개 로컬 기본값만 담아 커밋했다. 비밀값이나 다른 프로젝트의 환경 파일은 읽거나 저장하지 않았다.
10. 변경 없음은 새 실행부터 `meta.unchanged`로 기록한다. 과거 실행에 섞여 있는 건너뜀 수치는 근거 없이 다시 쓰지 않는다. 통과율은 API와 UI 모두 `out / (in - unchanged)`, 분모 0은 100%다.
11. 브라우저 자동 iframe·이미지 로드를 막아 명시적 정책 검사를 앞서지 않도록 했다. BiDi 인터셉트는 실제 로컬 Chrome에서 `Invalid InterceptionId`로 실패해 유지하지 않았고, 설치된 Selenium의 CDP Fetch 방식으로 교체해 실제 테스트를 통과했다. iframe src와 이미지 XPath는 DOM에 남는다. 일반 렌더링용 script/style의 전체 네트워크 예산 적용은 별도 과제로 남긴다.
12. 최종 리뷰의 minor는 보류했다: 캐시된 robots도 요청 슬롯과 간격을 소비하는 보수적 집계다. 실제 네트워크 요청이 한도를 넘지는 않지만 조기에 예산이 소진되거나 불필요하게 기다릴 수 있다. 리뷰가 보류한 예산 소진 시 success 상태 문제도 기존 동작으로 남겼다. CLI pattern-test는 예산 소진 시 실패 종료하고, crawl은 `meta.budget_exhausted`를 확인해야 한다.

## 남은 TODO·사용자 확인

- **미완료:** 사람인 정상 공개 목록·relay 상세를 받을 수 있는 환경에서 첫 페이지 전체를 재검증한다. 현재 환경에서는 수집 0건이다. 로그인을 요구하거나 차단·캡차가 나오면 중단해야 한다.
- **미달:** 잡코리아 body 텍스트 73.91%. 이미지형 공고 6건의 본문과 전체 OCR 충실도는 확보하지 못했다. robots가 허용하지 않는 이미지를 받도록 정책을 완화하지 않는다.
- `posted_at`은 두 사이트 모두 접수 시작일이다. 실제 게시 등록일과 의미가 다르므로 사용자 검토가 필요하다.
- script/style 등 브라우저 자동 하위 리소스 전체를 정책 예산·robots에 편입하는 네트워크 제어, 캐시 robots 요청 슬롯 보정, crawl 예산 소진 상태 개선이 남아 있다.
- 최종 전체 변경 리뷰의 중요 지적 2건 수정 완료. 로컬 API·worker 이미지를 최신 소스로 갱신했다. API의 사이트 이미지 호스트 및 변경 없음 통과율 응답은 아래 최종 확인 기록에 남긴다.
- 이전 보고서의 지역 별칭·FAQ·공개 인증·실제 키·bge-m3 검수 TODO는 유지한다. 이번 요청에서 별도 사용자 승인 때문에 멈춘 항목은 없다.

---

# 이전 slice1 실행 보고서 — 이번 실제 수집 작업 이전 상태

브랜치: `feat/jobda-slice1`. Task 1~7은 기존 검수·커밋을 유지했다.

**완료:** Task 8~20. Task 21은 요청한 Step 1~2 범위에서 실제 목록·메타데이터 XPath 및 robots 확인을 수행했다. Step 1의 잡코리아 iframe 본문·이미지는 계획에서 허용한 TODO로 남겼고, 사람인 브라우저 relay 렌더링은 미검증이다. 실사이트 연결 전체가 완료됐다고 간주하지 않는다. 실제 OpenAI 키·bge-m3 run-all과 실데이터 시연은 실행하지 않았다.

이 보고서는 이전의 “Task 8 중단” 보고서를 대체한다. 과거 검수 완료 커밋은 아래 표에 함께 남겼다.

## 커밋

| Task | 커밋 | 결과 |
| --- | --- | --- |
| 1 저장소 기반·설정 | c2a855d | 기존 검수 완료 |
| 2 DB 모델·마이그레이션 | 6509bac | 기존 검수 완료 |
| 3 크롤링 규칙·캐시 | b5e8598 | 기존 검수 완료 |
| 4 XPath·ID | 89fb7c8 | 기존 검수 완료 |
| 5 브라우저·워커 | 994acc2 | 기존 검수 완료 |
| 6 첫 페이지 크롤러 | ef1d24a | 기존 검수 완료 |
| 7 runner·CLI | 4c345ba | 기존 검수 완료 |
| 8 파싱·OCR | 7121a32 | EasyOCR live 성공 |
| 9 중복·지역 | 65763ea | 법정동 기반 시도·시군구 256행, 별칭 50개 |
| 10 LLM 클라이언트 | afd6570 | Fake·주입 클라이언트 검증 |
| 11 정제 | 50190a8 | strict 스키마·재시도·upsert |
| 12 인덱싱 | f7bba11 | HNSW·청킹·Fake run-all |
| 13 검색 | 17acc93 | 필터·벡터·키워드·RRF |
| 14 라우터·조건·FAQ | eed94ec | FAQ 예시 5개 |
| 15 대화·가드·예산 | e43f041 | 되묻기·0건·허위 ID·예산 |
| 16 공개 API | 8f4bd3f | Docker health 확인 |
| 17 관리자 API | fb9612f | 인증·집계·재시도·버전 |
| 18 웹 기반 | fa6baee | 토큰·폰트·정적 export |
| 19 사용자 화면 | 2b01a29 | 브라우저·모바일 확인 |
| 20 관리자 화면 | 955d1f5 | 관제·반응·사이트 확인 |
| 21 Step 1~2·최종 보고 | 이 보고서를 포함한 HEAD | `git log -1 --oneline`으로 해시 확인 |

마지막 커밋 메시지는 계획의 `chore: real site patterns and local demo readme`를 사용한다. 자기 자신의 해시를 파일에 기록하면 해시가 다시 바뀌므로 마지막 해시는 Git 및 최종 답변으로 제공한다.

## 검증 결과

최종 소스 기준:

| 항목 | 통과 | 실패 | 제외·기타 |
| --- | ---: | ---: | --- |
| 백엔드 전체 비라이브 pytest | 90 | 0 | live 2개 deselected, DB 테스트 포함 |
| Ruff | 통과 | 0 | `ruff check .` |
| mypy | 통과 | 0 | 49개 소스 파일 |
| 프론트 Vitest | 6 | 0 | 4개 테스트 파일 |
| ESLint | 통과 | 0 | 경고 0 |
| Next.js 정적 빌드 | 통과 | 0 | 사용자·관리자 3경로·icon 등 정적 생성, 빌드 경고 0 |
| 선택 엔진 EasyOCR 한국어 live | 1 | 0 | 워커의 “백엔드 개발자” 이미지 |
| 실제 브라우저 시나리오 | 2 | 0 | 사용자·관리자, 모바일 포함 |

모든 Task에서 미구현/동작 실패 테스트를 확인한 뒤 구현·전체 비라이브 테스트·lint를 거쳐 커밋했다. 기존 Task 8 테스트 위에 oneDNN 옵션·EasyOCR 어댑터·robots skip 검증을 추가했다. 프론트가 만들어진 Task 18 이후에는 Task 종료 시 백엔드와 프론트 검증을 함께 실행했다.

Task 종료 시 전체 백엔드 통과 수: 8=37, 9=40, 10=45, 11=51, 12=54, 13=60, 14=63, 15=69, 16=76, 17=83, 18~20=83, 최종=90. 프론트는 18=1, 19=4, 20·최종=6개 통과했다.

Task 12에서 실제 Alembic `0002` 적용과 Fake CLI `run-all`의 `success`를 확인했다. 최종 워커·API 이미지 빌드, 컨테이너 Fake run-all(run=5, success), 최신 API health 및 FAQ 매칭도 확인했다. 로컬 데모 DB에는 합성 원본 6건, 중복 제외 3건, 공고 3건, 청크 9개, FAQ 5개가 있다. 외부 LLM 호출 비용은 발생하지 않았다.

### OCR

1. 설치 PaddleOCR 3.7.0/PaddlePaddle 3.3.1과 공식 문서에서 `enable_mkldnn=False`를 확인·적용했다.
2. oneDNN의 NotImplementedError는 사라졌지만 “백엔드”를 “4엔드”로 읽어 live 1 failed였다.
3. 결정해 주신 순서대로 `EasyOCREngine`과 `fake | paddle | easyocr` 설정을 추가했다.
4. `OCR_ENGINE=easyocr`로 같은 워커 합성 이미지 live 1 passed였다. PyTorch/EasyOCR의 사용 중단 예정 경고 6개는 있었다.
5. 중복 extra를 제거하고 `ml` 하나에 최종 엔진 EasyOCR, sentence-transformers, CPU torch/torchvision, Pillow를 모았다. 워커·API 이미지가 해당 extra를 설치한다. Paddle 어댑터는 보존했고, Paddle 패키지는 최종 extra에 넣지 않았다.

### 브라우저 검수

- 사용자: 첫 화면 → 강남 백엔드 신입 질문 → 카드 3개, 저장·좋아요·원문 클릭, 새 대화·최근 대화 복원, 폭 390px 메뉴·저장 목록, 가로 넘침 없음.
- 해당 세션의 실제 events: impression 6회(최초·복원 각 3), click_source 1회, feedback_up 1회, save 1회.
- 관리자: 6개 노드, 단계 선택, 실제 파싱 실패 표시 → 재시도 200, 지금 실행 202, 반응 7/30일, 사이트 설정 저장 200.
- 숨김 탭에서 5.5초 동안 overview 요청이 추가되지 않았고, 복귀 시 재개됐다. reduced-motion에서 연결선 animationName이 none이었다.
- 두 시나리오 모두 브라우저 pageerror 0. 화면 캡처를 열어 레이아웃도 확인했다.
- 검증용 실패 원본 1건과 그 테스트 실행 2개는 정확한 ID로 정리했다. 사용자 이벤트는 합성 데모 반응으로 남겼다.
- Git 제외 캡처: `.superpowers/user-home.png`, `user-chat.png`, `user-mobile.png`, `admin-pipeline.png`, `admin-reactions.png`, `admin-sites.png`, `admin-mobile.png`.

## robots.txt·실제 XPath

확인일: 2026-11-06, 로그인·캡차·차단 우회 없이 공개 페이지를 확인했다. 목록 다음 페이지는 요청하지 않았다.

| 사이트 | robots | 목록 | 상세 | 시드 |
| --- | --- | --- | --- | --- |
| 사람인 | HTTP 200 | `/zf_user/search?searchword=개발자` 허용 | relay/view 및 공개 canonical jobs/view 허용 | enabled=false |
| 잡코리아 | HTTP 200 | `/Search/?stext=개발자` 허용 | `/Recruit/GI_Read/50309869` 허용 | enabled=false |

판정은 계획에 명시된 `urllib.robotparser`·UA `*` 기준이다. robots 허용을 모든 경로나 UA의 허용으로 해석하지 않는다. 두 사이트에는 GPTBot 등 별도 AI 봇 차단 규칙이 있으며, 잡코리아는 로그인·User·계정 등 경로를 금지한다.

- 사람인: 실제 목록 HTML에서 제목 링크 44개 매칭. 페이지가 명시한 공개 canonical 상세에서 company/title/posted_at/deadline/body 각 1개, 이미지 URL 5개 매칭. ID 규칙 `rec_idx=55467126` 확인.
- 사람인 브라우저 목록 렌더링은 타임아웃으로 완료하지 못했다. 동일 공개 목록의 HTTP 200 및 canonical HTML을 대체 근거로 썼다. relay 상세는 동적 view-ajax로 본문을 그리는 구조라 Selenium에서의 최종 필드 검증은 남았다.
- 이미지 URL 5개는 `www.saraminimage.co.kr`이다. 등록 도메인 밖이라 이미지 요청은 하지 않았고 허용 목록을 넓히는 코드도 넣지 않았다.
- 잡코리아: 실제 브라우저 목록 링크 23개와 상세 company/title/접수 시작·마감 각 1개 매칭. ID `/Recruit/GI_Read/50309869` 확인.
- 잡코리아 상세의 `#details-section`에는 `data-sentry-component="IframeViewer"`가 있다. 내부 iframe 본문·이미지는 미검증이며, 현재 body/body_images 매칭은 0이다. 계획의 iframe TODO 예외에 따라 후속 작업으로 남긴다.
- 두 사이트 `posted_at`은 현재 화면에서 확인 가능한 접수 시작일을 선택했다. 게시 등록일과의 의미 차이를 보고하고 별도 검토 항목으로 남긴다.

원본 HTML·robots 스냅샷·DOM 점검 결과는 Git 제외 `.superpowers/`에만 보관했다. 확인 링크: [사람인 robots](https://www.saramin.co.kr/robots.txt), [잡코리아 robots](https://www.jobkorea.co.kr/robots.txt).

## 판단: 계획과 달리 최소 조정한 부분

1. **OCR 선택:** oneDNN 비활성화 후 인식 기준 실패로 EasyOCR을 선택했다. 사용자의 검토 결정을 그대로 적용했다.
2. **CPU 의존성:** GPU 없는 로컬 워커에서 불필요한 CUDA 패키지 수 GB를 피하도록 torch/torchvision의 공식 CPU 휠을 지정했다.
3. **fixture 모드 지속:** `seed --fixtures` 다음의 별도 CLI·관리자 요청에서도 Fake를 유지하도록 Git 제외 marker를 사용했다. Settings 공개 필드를 늘리지 않았고 실제 시드와 fixture 시드·캐시를 분리했다.
4. **검색 부족 재시도:** 후보를 k*10으로 늘리는 한 차례 재시도에서 정확 정렬을 사용했다. 구버전 pgvector의 iterative_scan 미지원 및 강한 필터에서 후보 누락을 피한다. 200개 중 하위 3개 테스트로 확인했다.
5. **API 실행 환경:** 관리자 API의 백그라운드 runner가 Chromium·ML 어댑터를 실행해야 하므로 API 이미지에도 워커와 같은 의존성을 설치했다. Docker 빌드의 uv 캐시를 재사용한다.
6. **시안 접근 불가:** 시안 링크를 읽을 수 없어 문서의 화면 명세·색 토큰·Noto Sans KR와 자체 과녁 로고로 구현했다. 기본 Next 로고·favicon·개발 표시를 제거했다.
7. **Next.js 설치 버전:** 16.4.5 생성기와 설치된 AGENTS/문서의 안내를 적용했다. Tailwind Turbopack loader를 명시하고 Node 22에 맞는 @types/node로 정렬했다.
8. **실사이트 HTML 확인:** 사람인 브라우저 타임아웃 때문에 같은 공개 URL과 페이지가 안내한 canonical HTML의 DOM을 사용했다. 차단 응답·로그인·캡차 우회는 없었다.
9. **실사이트 비활성:** robots가 허용하더라도 사람인 relay 렌더링·외부 CDN 이미지 및 잡코리아 iframe 본문이 검증되지 않았으므로 실제 시드 두 곳을 비활성으로 저장했다. Fake 데모는 계속 동작한다.
10. **시드 upsert:** 기존 시드 DB에 실제 URL·enabled·XPath가 적용되지 않는 기존 로더를 최소 수정했다. 활성 패턴의 내용이 바뀌면 새 버전을 만들고, 이전 버전은 파싱 재현을 위해 보존한다. 합성 테스트는 fixtures.json을 읽도록 경로만 바꿨다.
11. **robots 줄바꿈:** 잡코리아 응답에 반복 CR/빈 줄이 있어 urllib가 /User 금지를 놓치는 것을 확인했다. parser에 전달하기 전 빈 줄을 보수적으로 정리하고 금지 경로 회귀 테스트를 추가했다. 기존 정책 인터페이스는 그대로다.
12. **접수 시작일:** 두 사이트의 실제 게시 등록일을 확인하지 못해 posted_at에 접수 시작일 XPath를 두고 의미 차이를 TODO로 명시했다.
13. **Fake FAQ:** 최종 UI 예시 점검에서 “추천 기준”, “신입 지원 서류”가 추천으로 잘못 분류되는 것을 발견했다. 실패 테스트 2개를 확인한 뒤 Fake 전용 응답의 FAQ 판정 순서만 고쳤고 인사·범위 밖 경로까지 API 회귀 테스트를 추가했다.

## TODO(verify-docs)·사용자 검토

코드에 남은 TODO는 3곳이다.

| 위치 | 내용 |
| --- | --- |
| backend/src/jobda/config.py | 실제 키 사용 전 gpt-4o 입력·출력 토큰 단가 확인 |
| backend/src/jobda/crawl/xpath.py | 잡코리아 IframeViewer 내부 본문·이미지 XPath 확인 |
| backend/src/jobda/crawl/xpath.py | 접수 시작일과 실제 게시 등록일의 의미 차이 확인 |

추가 검토가 필요한 항목:

- 지역 별칭 50개 초안, 특히 서울역·동탄 등 경계/행정구역이 모호한 별칭.
- FAQ 예시 5개 검토 후 나머지 15~25개 직접 작성.
- 사람인 relay 렌더링과 CDN 이미지 처리 방침, 잡코리아 본문 iframe 처리. 현재 도메인 제한을 임의로 완화하지 않았다.
- 실제 사이트 활성화 및 실제 OpenAI·bge-m3 검수는 별도 승인 범위에서 진행.
- 관리자 인증은 로컬 X-Admin-Token 단일 의존성이다. 공개 배포 전에 Access JWT 방식으로 교체해야 한다.
- 비용 가드는 DB에 저장된 당일 비용을 기준으로 답변 생성 여부를 판단한다. 라우팅·조건 추출 및 동시에 시작한 요청의 엄격한 비용 예약은 구현하지 않아 소액 초과 가능성이 있다.
- npm audit: moderate 8개, high/critical 0개. eslint-config-next·typescript-eslint·minimatch 개발 의존성 체인이다. 제안된 자동 수정은 eslint-config-next 메이저 변경/하향을 요구하므로 강제 변경하지 않았다.

미완료·미실행 범위를 구분한다: Task 8~20의 요청 구현은 마쳤다. Task 21은 실제 metadata XPath·robots 확인까지 했고 위 본문/렌더링 제약을 남겼다. 실제 키·bge-m3 run-all, 실수집 건수·실정제 비용 시연은 사용자 지정 범위 밖이라 하지 않았다.

## 근거 문서

- [PaddleOCR enable_mkldnn·predict](https://www.paddleocr.ai/v3.6.0/en/version3.x/pipeline_usage/OCR.html)
- [EasyOCR Reader·readtext](https://www.jaided.ai/easyocr/documentation/)
- [OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=chat) — OpenAI Docs 스킬 적용 및 설치 SDK 3.46.0의 Completions.parse 시그니처 확인. 실제 호출 없음.
- [SentenceTransformer](https://sbert.net/docs/package_reference/sentence_transformer/model.html)
- [행정표준코드 법정동 조회](https://www.code.go.kr/stdcode/regCodeL.do?menuNo=101010100010) — 공식 전체자료의 현존 시도·시군구(시도 단독 행 포함)를 추출, 2026-11-06 다운로드 기준.

## 로컬 확인

[저장소 README](../../../README.md)의 Docker Fake 실행 및 테스트 명령을 사용한다.

현재 작업 환경에서는 http://localhost:3000 과 http://localhost:8000 이 실행 중이다. 사용자 화면에서 “강남 백엔드 신입 공고 추천해줘”, 관리자에서 단계 선택·지금 실행·반응·사이트 편집을 확인할 수 있다. 실사이트 시드는 비활성이고 실제 키는 사용하지 않았다.
