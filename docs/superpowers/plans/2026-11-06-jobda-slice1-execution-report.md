# 잡다 slice1 실행 보고서 — 2026-11-06 이어서 실행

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
