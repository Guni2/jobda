# 2026-11-07 Q — 관제 깔때기·크롤링 단계 URL 중복 스킵·여러 페이지·매일 수집 (Claude 직접 구현)

사용자 결정: 관제는 "수집 N → 파싱/OCR N → LLM 정제 N → 임베딩·DB 저장 N"으로 같은 공고 기준이어야 하고, 중복은 크롤링에서 상세 페이지 URL이 같으면 스킵한다. 데이터는 B(지금 확충) + A(매일 쌓기).

- **관제 깔때기:** 노드 숫자를 "그날 처음 수집된 공고"가 각 단계에서 어디까지 갔는지로 센다(`postings_funnel`). 재처리(재정제·재색인)는 숫자를 부풀리지 않는다. 오늘: 수집 34 → 파싱 34 → 정제 34 → 저장 34 (이전 표시: 103 → 41 … 223). 실행별 상세(/runs/{id})는 기존처럼 실행 기록 숫자를 보여준다.
- **중복:** 이미 저장된 상세 URL(source_id)은 열지 않고 건너뛴다(요청 0). 링크가 이미 있는 공고로 리다이렉트되면 브라우저가 실제로 도착한 URL로 판별해 저장하지 않는다. 이전에 실패한 공고는 다시 시도한다. 판단: 내용 변경 재수집(해시 비교)은 사용자 규칙에 따라 없앴고, 본문 해시 기반 `dedup` 단계는 파이프라인·관제에서 뺐다(코드는 남김). 비용: 마감 연장 등 공고 수정은 반영되지 않는다.
- **B 여러 페이지:** `jobda crawl --max-pages N`(최대 5, 목록 패턴 `page_param`)을 만들었지만 잡코리아는 `Page=2` 주소를 무시하고 1페이지를 그대로 보여줬다(스크립트 요청 방식). 새 공고가 없는 페이지에서 멈추는 안전장치로 0건에서 끝났고 비용은 없었다. 페이지 조각 주소 `/recruit/_GI_List?Page=N`(robots 허용)도 GET으로는 공고가 나오지 않았다. **데이터 확충은 미완.**
- **A 매일 수집:** compose `scheduler` 서비스(매일 06:00 KST run-all, 첫 페이지, 실패해도 다음 날 재시도, `restart: unless-stopped`).
- **검증:** 백엔드 253 passed / 4 deselected, ruff·mypy 통과. 프론트 Vitest 25 passed, ESLint·build 통과.

---

# 2026-11-07 P — 이어지는 질문 처리 (Claude 직접 구현)

사용자 대화 기록(세션 91a04ef3, chat_logs 44~46) 검토에서 찾은 문제 3건을 고쳤다.

1. **"방금 보여준 공고 제외하고 다른 공고"가 같은 공고를 다시 보여줌** → 화면이 이번 대화에서 보여준 공고 ID를 `seen_job_ids`(최대 200)로 보낸다. 조건 추출 LLM이 `exclude_shown`(제외 요청 여부)을 함께 판단하고, true일 때만 그 공고를 검색 결과에서 뺀다. 남은 공고가 없으면 "이번 조건에서 아직 보여드리지 않은 공고는 없어요"라고 답하고 답변 LLM을 부르지 않는다.
2. **"풀스택으로 보여줘"에서 직무가 안 바뀜** → 조건 추출에 직전 대화(최근 6턴)를 넘기고, 조건을 바꾸는 표현이면 새 값을 반환하게 했다. 기술·경력 등 나머지 조건은 유지.
3. **답변 글의 건수와 카드 수가 다름** → 기술이 맞는 공고를 `must_include_ids`로 답변 LLM에 미리 알리고, 글머리표 수·순서를 job_ids·jobs와 같게 하도록 했다.
- 추가: 3인칭 호칭·관심사 추측·요청하지 않은 조건 언급 금지, "세부 조건은 원문에서 확인" 한 번만, 마지막 제안 질문 뒤 덧붙임 금지.
- **검증:** 백엔드 242 passed / 4 deselected, ruff·mypy 통과. 프론트 Vitest 25 passed, ESLint·build 통과. 실제 API로 같은 3턴 대화 재현: ① Java·Python 3건 ② slots.job_category=풀스택 ③ 새 공고 5건(이전 3건 제외), 풀스택 일치 공고가 없음을 밝힘.
- **남은 것:** LLM 문장 편차로 '사용자가 요청한' 같은 표현이 가끔 남는다. 기술 제거("자바 말고")는 아직 누적만 된다. Java·Python 공고가 3건뿐이라 데이터 확충이 필요하다.

---

# 2026-11-07 O — 스트리밍 답변·마크다운 렌더링 (Claude 직접 구현)

Codex 사용량 한도 중이라 Claude가 직접 구현했다. 사용자 요청: 답변이 끝난 뒤 한 번에 나오지 말고 글자 단위로 흘러나오게, ChatGPT처럼 굵은 글씨·문단·글머리표로 꾸며진 답변.

- **API:** `POST /api/chat/stream`(SSE) 추가. `delta`(답변 조각) 이벤트를 보내고 마지막에 `done`(기존 `/api/chat`과 같은 응답: 카드·조건·chat_log_id) 하나를 보낸다. 오류는 `error` 이벤트. 기존 `/api/chat`은 유지(spec Phase 7: 스트리밍/완성 응답 둘 다).
- **LLM:** `OpenAIClient.structured_stream`이 structured output을 스트리밍한다. 판단: SDK의 부분 파싱(`event.parsed`)은 문자열이 닫힐 때까지 비어 있어(실측 29개 delta 모두 `{}`), 원문 스냅샷에서 `answer_text` 값을 직접 디코딩하는 `partial_string`을 썼다. 끊긴 이스케이프(`\`, `\u00`)는 완성될 때까지 보류한다. 비스트리밍 클라이언트(Fake)는 같은 경로에서 완성 텍스트를 조각으로 보낸다(`structured_streaming`).
- **답변 형식:** 마크다운(첫 문단 요약 + 핵심어 굵게, 공고별 글머리표 한 줄, 마지막 제안 질문). 제목·표·코드블록 금지. 서버는 제목 기호와 3줄 이상 빈 줄만 정리한다.
- **화면:** `react-markdown@9.0.1`로 렌더링. 첫 조각이 오면 로딩 표시를 내리고 깜박이는 커서와 함께 글자를 이어 붙인다. 완료 시 카드 표시.
- **검증:** 백엔드 235 passed / 4 deselected, ruff·mypy 통과. 프론트 Vitest 24 passed(SSE 청크 경계 분할·오류 이벤트·마크다운·스트리밍 중 로딩 숨김), ESLint·build 통과. 실제 API 스트림: "판교 개발자 공고" 답변 192개 delta + done 1개. 헤드리스 Chrome 스크린샷으로 스트리밍 중 화면과 완료 화면을 확인했다.

---

# 2026-11-07 N — 기술 OR 조건·대화형 답변·로딩 표시 (Claude 직접 구현)

Codex 사용량 한도 중이라 Claude가 직접 구현했다. 사용자 피드백: 자바·파이썬을 AND로 해석해 1건만 추천, 답변이 마크다운·필드 나열이라 AI 서비스답지 않음, 로딩 애니메이션 없음, 마지막에 말로 다음 질문을 유도할 것.

- **원인(1건 추천):** 검색은 이미 스킬 OR(`overlap`)로 Java·Python 공고를 찾았다(chat_logs 28: retrieved 30·49·40). 답변 LLM이 "두 언어 모두"로 해석해 job_ids를 1건만 골랐다. 데이터도 적다: 57건 중 Java 3·Python 3, 스킬 없음 43(대기업 공채·이미지 본문).
- **수정:** 답변 프롬프트에 기술 OR 기준을 명시하고, 요청 기술 중 하나라도 가진 검색 결과는 LLM이 빼도 카드에 남긴다(검색 순서 유지, 최대 5). 기술 일치 표시는 대소문자 무시.
- **답변:** 2~3문장 요약, 카드와 중복 금지, 마크다운·목록 금지(서버에서 `clean_answer`로 한 번 더 제거), 한국어만. 마지막 문장은 이미 말한 조건을 되묻지 않고 '~도 찾아드릴까요?' 형태의 맞춤 제안 질문. 공고별 이유는 카드에 한 문장.
- **판단:** 처음엔 추천 질문 버튼(follow_ups)을 넣었으나 사용자가 "구두로 질문 유도"를 원해 버튼을 제거했다. 프롬프트 예시 문장을 그대로 베껴 이미 말한 연차를 되묻는 현상이 있어 고정 예시를 빼고 규칙으로 바꿨다.
- **조건 추출:** '개발자'·'엔지니어' 같은 넓은 직무 표현을 job_category로 받게 했다("구로 경력 개발자"가 되묻기로 빠지던 문제).
- **화면:** 로딩 시 회전 스피너 + 단계 문구(질문 이해 → 공고 검색 → 추천 이유 정리).
- **검증:** 백엔드 231 passed / 4 deselected, ruff·mypy 통과. 프론트 Vitest 20 passed, ESLint·build 통과. 새 테스트는 실패 확인 후 구현.

| 실제 질문 | 추천 수 | 답변 끝 문장 |
| --- | ---: | --- |
| 4년차 자바·파이썬 백엔드 | 3 (Python 2, Java 1) | 지역을 더 좁혀 볼까요, 아니면 채용 분야를 넓혀 볼까요? |
| 구로 경력 개발자 | 3 | 기술 스택이나 다른 분야의 개발자 공고도 찾아드릴까요? |
| 판교 개발자 공고 | 5 | 다른 분야나 지역도 찾아드릴까요? |

---

# 2026-11-07 M — 지역 단독 표기·상위 시 필터 (Claude 직접 구현)

Codex가 사용량 한도로 시작 직후 중단되어(오후 6:03 재개), 사용자 지시대로 Claude가 직접 구현했다.

- **현상:** "경기도 성남 개발자 공고 추천해줘" → slots.location="성남"인데 "요청하신 지역을 확인하지 못했어요".
- **원인:** `RegionNormalizer`가 "시도 + 시군구 전체명"만 인식했고, 필터가 `location_sigungu` 완전 일치라 "성남시"가 "성남시 분당구"를 못 잡았다.
- **수정:** 단독 시군구 표기(전체명, 시·군·구를 뗀 이름, 시+구의 구 이름)를 인식한다. 여러 시도에 같은 이름이 있으면 시도가 함께 있을 때만 정하고, 없으면 정하지 않는다(예: "중구"). 시도 이름과 같은 이름("광주")은 시도로 본다. 일반 단어와 겹치는 이름(예산·부여·동해 등)은 시도나 접미사가 있어야 인정한다. 뒤에 붙는 조사(에서·쪽·지역 등)는 허용하되 이/가는 빼서 "고양이"를 고양시로 읽지 않는다. 필터는 상위 시가 하위 구를 포함한다(`= '성남시' OR LIKE '성남시 %'`).
- **판단:** 기존 테스트의 "화성(행성)"을 지키려고 "화성" 단독 표기는 인정하지 않는다("화성시", "동탄"은 인식). 비용: "화성 공고"는 지역 미상으로 처리된다.
- **판단:** 기존 jobs 재정규화는 OpenAI 재호출 없이 파싱된 지역 텍스트로 dry-run했다. 7건이 채워질 수 있었지만 5건은 "서울전지역, 종로구, 용산구…" 같은 다중 지역이라 구 하나를 임의로 고르면 틀린 값이 된다. 단일 지역 2건(id18 이천시, id21 강남구)만 반영했다. 재정제 비용 $0.
- **테스트:** 새 정규화 20건 + 상위 시 필터 DB 테스트 1건, 실패 확인(10 failed) 후 구현. 백엔드 **226 passed / 4 deselected**, ruff·mypy(55 files) 통과. 프론트 변경 없음.

| 실제 질문 | 인식 지역 | 추천 수 | 결과 |
| --- | --- | ---: | --- |
| 경기도 성남 개발자 공고 추천해줘 | 경기 성남시 | 1 | 소만사 C++ 개발자(성남시 수정구) |
| 성남 백엔드 공고 | 경기 성남시 | 2 | 백엔드 명시 공고가 없다고 밝히고 근접 공고 2건(수정구·분당구) |
| 구로 경력 개발자 | 서울 구로구 | 2 | 위쉬정보기술 Java 2건(구로구, 경력 1년·5년 이상) |
| 판교 개발자 공고 | 경기 성남시 분당구 | 5 | 소만사·안랩·NC 등 분당구 5건 |

남은 TODO: 다중 지역 공고의 지역 표현(여러 구를 배열로 저장), "화성" 단독 표기.

---

# 2026-11-07 L

브랜치 `feat/jobda-slice1`. 이번 L 작업의 최종 기록이다. 아래 검수 수정/J~K/F~I/A~E 기록은 각 실행 당시의 결과다. 새 크롤링 요청 없이 저장된 잡코리아 HTML·iframe·이미지만 사용했으며, 사람인 설정·데이터는 변경하지 않았다. 비밀값과 `data/` 원문은 커밋하지 않았다.

## 커밋과 검증

| 작업 | 커밋 | 내용 |
| --- | --- | --- |
| L1 | `0c2a473` | `fix(crawl): jobkorea detail location xpath` |
| L2 | `790f21c` | `fix(chat): ground answer conditions in job data` |
| L3 | `10e27bf` | `fix(chat): router fallback reason and service smalltalk` |

각 작업은 실패 테스트를 먼저 실행했다. L1: location/날짜/iframe 3실패, 캐시 전용 1실패, 붙어 있는 `전지역` 정규화 1실패를 확인했다. L2: 필터·조건 안내·지역 미상 라벨 4실패를 확인했다. L3: 사유·저장·집계·서비스 안내 9실패와 criteria 경계 1실패, 프론트 사유 집계 1실패를 확인했다. 수정 후 각 커밋 전에 전체 검사를 통과했다.

| 검사 | L1 커밋 전 | L2 커밋 전 | L3 최종 |
| --- | --- | --- | --- |
| `uv run pytest` | 192 passed, 4 deselected | 195 passed, 4 deselected | **205 passed, 4 deselected** |
| `uv run ruff check .` | 통과 | 통과 | 통과 |
| `uv run mypy src` | 55 files 통과 | 55 files 통과 | 55 files 통과 |
| `npx vitest run` | 18 passed | 18 passed | **19 passed** |
| `npm run lint` | 통과 | 통과 | 통과 |
| `npm run build` | 통과 | 통과 | 통과 |

백엔드 테스트 프로세스에만 `LLM_PROVIDER=fake EMBEDDER=fake OCR_ENGINE=fake ROUTER=llm`과 `TEST_DATABASE_URL=postgresql+psycopg://jobda:jobda@localhost:5432/jobda_test`를 지정했다. 실제 정제·색인·채팅은 운영 설정 OpenAI/gpt-4o·bge-m3·Jev를 사용했다. 테스트 DB와 운영 DB에 Alembic `0006`을 적용했다. `docker compose up -d --build api`로 최종 API를 기동하고 DB 포함 health와 관리자 반응 API를 확인했다.

## L1: 상세 패턴·기존 공고 재처리

원인: 활성 상세 패턴에 `location`이 없었다. 실제 상세 HTML의 `근무지역` span이 있는 요약 DOM은 iframe 바깥에 있으며, 레이블 부모의 다음 형제 div/span에서 지역을 추출한다. 본문 iframe에만 지역이 있는 형태도 저장된 iframe으로 fallback할 수 있게 했다. 날짜 실패 5건(`50315470`, `50309107`, `50309013`, `50309225`, `50291954`)은 `application-section`이 없었지만 저장된 `JobPosting` JSON-LD의 `datePosted`/`validThrough`에 정확한 날짜가 있었다. XPath 값이 없을 때만 그 값을 사용하며 `~1/4` 같은 표시에서 연도를 추측하지 않는다.

`uv run jobda pattern-test --site jobkorea --save --cache-only` 실행 결과를 상세 패턴 버전 3의 `last_test`에 저장했다. 캐시 TTL과 관계없이 기존 파일만 읽고 누락 파일은 요청 없이 실패한다. 브라우저를 생성하지 않으며 이미지 검사도 저장 DOM의 URL 추출만 수행한다.

| 필드 | J~K 전 | L 후 |
| --- | --- | --- |
| location | 0/40 (0%) | **40/40 (100%)** |
| posted_at | 35/40 (87.5%) | **40/40 (100%)** |
| deadline | 35/40 (87.5%) | **40/40 (100%)** |
| company / title | 각각 40/40 (100%) | 각각 40/40 (100%) |
| body / body_images | 28/40 (70%) / 33/40 (82.5%) | 동일 |
| 모든 필드 | 0/40 | 21/40 (52.5%) |

| 실행 | 처리 | 입력 → 출력 | 실패 | 비용 |
| --- | --- | --- | --- | --- |
| run17 | 캐시 parse (EasyOCR) | 57 → 57 | 0 | 외부 OCR API $0 |
| run17 | 실제 OpenAI refine | 57 → 57 | 0 | **$0.331635**, 평균 호출 1587ms |
| run17 | 실제 bge-m3 index | 57 → 57, 92청크 | 0 | 외부 임베딩 API $0 |
| run18 | 전지역 표기 정규화 후 실제 bge-m3 재색인 | 57 → 57, 92청크 | 0 | 외부 임베딩 API $0 |

공고 ID **4~60의 57개 전부 보존**했다. 기존 duplicate 3건도 보존했다. 최종 잡코리아는 indexed 57, 시도 56/57, 시군구 39/57, bge-m3 청크 92개다. 미국 인디애나주 1건은 국내 지역 컬럼을 비웠고, 전지역·복수 지역 등에서 확인되지 않는 시군구는 만들지 않았다. 파싱 본문 상태는 text 41 / image_blocked 16이다. 차단된 이미지를 새로 요청하거나 우회하지 않았다.

## L2: 공고 값에 근거한 답변

답변 입력에 `location_sido/sigungu`, `career_type/min/max`, `deadline`, `employment_type`, `body_status`와 누적 요청 조건을 전달한다. `answer_text`와 `reasons` 모두 공고에 없는 조건을 만들지 않고 누락·불일치를 밝히도록 시스템 프롬프트에 명시했다. 한국어 지역명을 그대로 추출하고, 이미 영문으로 들어온 알려진 지명도 정규화한다.

요청 지역은 SQL 검색에서 일치값만 허용한다. 지역 미상·다른 지역은 일치 공고에 섞지 않는다. 지역을 정규화하지 못하면 지역을 확인해 달라고 안내하며 지역 필터 없이 검색하지 않는다. 검색 결과가 없으면 요청 지역과 함께 일치 공고가 없음을 밝힌다. 카드 지역이 없으면 **지역 정보 없음**, 스킬 강조는 실제 공고 스킬과 요청 스킬의 교집합만 사용한다. 실제 DB 검색과 Fake LLM/주입 어댑터 테스트로 지역 미상·타 지역 제외, 필드 전달, 없는 스킬 강조 방지를 확인했다. 기존 검색 결과 ID guard도 유지한다.

## L3: fallback 진단·서비스 안내

`chat_logs.router_meta jsonb`를 Alembic `0006`으로 추가했다. Jev 성공/낮은 신뢰도에는 선택·신뢰도를, 실패에는 안전한 분류만 남긴다. 저장 필드는 `{jev_choice, jev_confidence, fallback_reason}`이며 사유는 `low_confidence|error|timeout|invalid_response`다. 오류 본문·예외 문자열·요청 헤더·키는 저장하지 않는다. 관리자 반응 API/화면에서 사유별 건수를 보여주며 기존 미기록 fallback은 `unknown`/과거 기록으로 표시한다. 최종 운영 API 집계는 과거 미기록 1건, 낮은 신뢰도 1건이었다.

같은 질문 **“안녕! 너는 뭘 할 수 있어?”**을 기존 criteria로 실제 POST했다. chat log **17**은 Jev `smalltalk`, confidence **0.39**, fallback **low_confidence**, 최종 `jev→llm`, 비용 **$0.001345980**였다. 과거 id15의 사유를 역으로 추정해서 채우지는 않았다.

[TypeSafe 공식 Choice 문서](https://docs.typesafe.ai/primitives/choice)와 [System One API](https://docs.typesafe.ai/api/system-one)를 다시 확인했다. 현재 `state/model/questions`, criteria의 옵션→설명 맵 형식은 맞았다. 공식 문서가 설명 간 경계를 분명히 쓰도록 안내하므로, `smalltalk`에 자기소개·능력 소개와 질문 예시를 포함하고 `faq`는 구체적 이용 방법·추천 원리·출처 질문으로 구분했다. **설명 중복이 낮은 신뢰도에 기여했을 가능성은 추론**이며, 아래 한 건의 재실행에서 1.0으로 오른 것은 관측값이다. 임계값 0.7과 비용 합산 방식은 유지한다.

smalltalk는 채용공고 추천 서비스 잡다라는 정체성, 지역·직무·경력·기술 기반 추천과 서비스 안내를 짧게 말하도록 프롬프트를 고쳤다. out_of_scope도 같은 서비스 범위를 직접 안내한다.

## 실제 API 최종 5건

질문마다 새 UUID 세션, history=[], slots=null로 실제 `/api/chat`에 요청하고 ChatLog와 대조했다. 추천 수는 응답 카드 수다. 비용은 **OpenAI+Jev 합계**이며 응답 usage·설정 단가 기준으로, 청구서 대조값은 아니다. 로컬 bge-m3 외부 API 비용은 $0다.

| 질문 | log ID | 추천 수 | 답변 요약 | 라우터 / Jev 신뢰도 / fallback 사유 | 비용 USD |
| --- | --- | ---: | --- | --- | ---: |
| 강남 백엔드 신입 공고 추천해줘 | 18 | 0 | 제공 공고 중 백엔드 신입 조건 일치 없음 | jev / 1.00 / 없음 | 0.003359908 |
| 서울 자바 백엔드 경력 공고 | 19 | 3 | 서울 Java 경력 공고 3개, 실제 지역·최소 경력·스킬 안내 | jev / 0.96 / 없음 | 0.007067282 |
| 데이터 엔지니어 공고 있어? | 20 | 0 | 직접 일치 직무 없음; 유사 직무도 조건 충족이라고 단정하지 않음 | jev / 0.99 / 없음 | 0.005369824 |
| 안녕! 너는 뭘 할 수 있어? | 21 | 0 | 잡다 소개, 지역·직무·경력·기술로 추천 및 서비스 안내 | jev / 1.00 / 없음 | 0.000989866 |
| 오늘 날씨 어때? | 22 | 0 | 잡다의 공고 추천·서비스 안내 범위 안내 | jev / 0.99 / 없음 | 0.000019656 |
| 합계 | | 3 | | 최종 5건 fallback 0/5 | **0.016806536** |

서울 Java 추천 ID는 40/42/54다. 카드 지역은 서울 구로구/서울 구로구/서울, 최소 경력은 1/5/5년이며 강조 스킬은 세 공고 모두 실제 요구 스킬인 Java다. 진단 인사 1건까지 합친 L 채팅 비용은 **$0.018152516**, 재정제까지 합친 이번 기록 비용은 **$0.349787516**다.

## 판단: 무엇을 왜 / 남은 TODO

1. 사용자 지정 checkout/브랜치를 그대로 사용했다. 캐시 전용 `--cache-only` 옵션은 TTL 만료나 파일 누락 시 신규 크롤링 요청이 발생하지 않도록 하는 최소 추가다. 날짜는 저장된 구조화 데이터의 정확한 값으로만 보완했다.
2. 재처리는 기존 Job과 연결된 잡코리아 raw 57건만 대상으로 했다. 중복 판별을 다시 실행해 기존 ID나 중복 관계가 바뀌지 않도록 parse→refine→index를 실행했다. 첫 경로 사전 검사는 Windows 구분자 때문에 중단됐으며 DB 변경·LLM 호출 전에 실패했다. 파서와 동일한 구분자 해석으로 재개했다.
3. 실제 정제 후 `서울전지역` 같은 붙은 표기 14건이 미정규화된 것을 확인했다. `전지역` 경계만 보완해 저장 원문에서 재정규화하고 실제 bge-m3로 다시 색인했다. OpenAI 정제를 중복 호출하지 않았다. 국내 시군구를 확정할 수 없는 값과 해외 지역은 추측해 채우지 않는다.
4. 동일 저장소에서 별도 세션이 테스트 격리 `ef981b8`과 답변 필드 근거화 `416619a`를 커밋했다. 변경을 보존하고 해당 구현 위에 L2의 검색 조건·안내 보완을 추가했다. 공백 없는 전지역 정규화 한 줄도 시점상 `416619a`에 포함됐다. 커밋 기록은 재작성하지 않았다. 동시 변경 중 일시적 테스트 실패는 최종 전체 검사에서 모두 해소됐다.
5. 별도 읽기 전용 리뷰에서 Critical/Important 없음. 리뷰의 경미한 후속 제안: 공용 DocumentFetcher의 cache_only를 향후 이미지 다운로드 경로에도 일반화할 것. 현재 유일한 CLI 사용 경로는 `images=False`이므로 이번 작업에서 이미지 요청이 발생하지 않는다. 이 범위 확장은 보류했다. 실제 패턴 성공률·57개 ID 보존·실제 API 결과는 검토자 추정이 아니라 위 실행과 최종 DB/API 대조로 확인했다.
6. 남은 데이터 TODO: 이미지 본문 확보 한계(16/57), 다중 근무지역을 단일 시도/시군구 컬럼으로 표현하는 한계, 강남 백엔드 신입·데이터 엔지니어의 현재 추천 0건은 남아 있다. 이번에는 수집 범위를 늘리거나 조건을 지어내서 추천 수를 채우지 않았다. 사람인 복구·추가 수집·평가 라벨 작성은 수행하지 않았다.

---


# 2026-11-07 검수 수정

브랜치 `feat/jobda-slice1`에서 J·K 검수 두 건을 각각 실패 테스트 → 수정 → 전체 통과 순서로 처리했다. 기존 `.env`를 변경하거나 내용을 출력하지 않았고, 비밀값을 파일·로그·보고서에 기록하지 않았다. 이 작업에서는 크롤링을 실행하지 않았다.

## 1. 테스트 설정·네트워크 격리

- 커밋: `ef981b8` — `fix(test): isolate tests from local env`.
- `tests/conftest.py`의 `pytest_configure`가 테스트 수집 전에 `.env` 로딩을 끄고, autouse 세션/테스트 fixture가 격리 수명과 캐시 초기화를 관리한다. `LLM_PROVIDER=fake`, `EMBEDDER=fake`, `ROUTER=llm`, `OCR_ENGINE=fake`, OpenAI/Jev 키 빈 값을 강제한다. DB 기본 설정도 전용 `TEST_DATABASE_URL`로 연결해 개발 DB 사용을 막는다.
- 일반 테스트는 실제 HTTP transport와 OpenAI 동기/비동기 클라이언트 생성을 즉시 실패시킨다. TestClient의 ASGI 및 Jev MockTransport 검증은 유지된다. `live` 마커 테스트만 원래 환경·dotenv 설정을 복원하며 전후 캐시를 비운다.
- 새 회귀 테스트 **3 failed → passed**: 기본 설정 격리, 합성 dotenv/오염된 캐시를 가진 별도 pytest 프로세스의 offline → live → offline 복원, 유료 클라이언트·네트워크 가드를 둔 기본 ChatService 구성/호출. 실제 키는 회귀 테스트에 사용하지 않는다.
- 이 수정 커밋 전 전체 검증: **pytest 179 passed / 4 live deselected**, ruff 통과, mypy **55 source files** 통과. 추가 4건은 작업 중 다른 세션에서 생긴 상세 추출·캐시 테스트이며 이 커밋에는 포함하지 않았다.

## 2. 공고 필드에 근거한 추천 답변

- 커밋 메시지: `fix(chat): ground answers in posting fields`.
- 슬롯 프롬프트와 `SlotsLLM.location` 스키마 설명에 **사용자가 쓴 한국어 지명 그대로**, 영문 번역 금지를 명시했다. RegionNormalizer는 Seoul/Gangnam/Gangnam-gu/Pangyo 등 흔한 영문 표기와 대소문자를 처리한다. Seoulish/GangnamStyle 같은 부분 일치는 제외한다. 지역이 정규화되면 기존 검색 필터가 적용되어 지역 null 공고를 조건 충족으로 추천하지 않는다.
- 답변 입력에 공고별 `location_sido`, `location_sigungu`, `career_type`, `career_min/max`, `employment_type`, `deadline`(ISO 날짜 또는 null), `body_status`를 추가했다. 미기재 정보를 사용자 조건으로 채우지 않는다.
- 시스템 프롬프트는 답변과 추천 사유 모두에서 데이터에 없는 지역·경력·마감 조건을 말하지 못하게 하고, 사용자 조건은 공고의 사실이 아님을 명시한다. 지역 정보 없음, 경력·마감 null, 본문 정보 부족을 그대로 밝히도록 지시한다. null 마감을 상시 채용으로 추정하지 않는다.
- 프론트 카드의 기존 `job.location || "지역 미기재"` 표시를 확인했다. API 카드도 지역이 비었을 때 **지역 미기재**를 반환한다.
- 수정 전 **10 failed / 3 passed → 13 passed** 확인: 실제 OpenAI 어댑터의 SDK 경계에서 슬롯 프롬프트/스키마와 답변 JSON·규칙을 검사한다. 지역·경력·마감 null이 그대로 전송되는 경우와 값이 있는 경우를 모두 포함하며 Fake LLM의 생성 문구에 기대지 않는다. 영문 지명과 카드 미기재 표시도 검증한다.

### 실제 API 재확인

`docker compose up -d --build api` 완료 후 `/api/health`의 DB 정상 상태를 확인하고, 기존 실제 **OpenAI / bge-m3 / Jev** 설정으로 새 세션에서 `POST /api/chat`을 실행했다. 키 값은 출력·저장하지 않았다.

- 질문: **강남 백엔드 신입 공고 추천해줘**
- HTTP **200**, ChatLog **16**, router **jev**, confidence **1.0**.
- 슬롯: `job_category="백엔드"`, `location="강남"`, `career_years=0`, `skills=[]`, `employment_type=null`.
- 답변 원문: **“조건에 맞는 공고를 찾지 못했어요. 지역이나 경력 조건을 조금 넓혀 볼까요?”**
- 검색 ID·추천 카드 **0개**. 지역 미상 코그니텀 공고를 강남 공고라고 소개하지 않았고, 근거 없는 지역 주장이 없었다.
- 라우팅 247ms, 슬롯 1061ms, 검색 1120ms, 전체 2440ms. 기록 비용 **$0.001246022(OpenAI+Jev 합계)**. usage와 설정 단가 기반 기록이며 계정 청구 대조는 아니다.
- 한계: 실제 DB에서 조건에 맞는 공고가 없어 이번 호출에서는 **답변 생성 LLM 단계가 실행되지 않았다**. 따라서 생성 답변의 지역 null 처리에 대한 근거는 위 요청 조립·프롬프트 회귀 테스트이며, 실호출에서 해당 생성 경로까지 검증했다고 주장하지 않는다.
- 비밀값 없는 로컬 원문 근거는 git 제외 `data/review_20261107_chat_results.json`에 보관한다.

### 전체 검증·판단·남은 TODO

- backend에서 공급자/키 환경변수 덮어쓰기 없이, 전용 `TEST_DATABASE_URL`만 지정해 `uv run pytest`: **191 passed / 4 live deselected**. 실제 저장소 `.env`는 그대로 두었다.
- `uv run ruff check .` 통과, `uv run mypy src` **55 source files** 통과.
- web: `npx vitest run` **18 passed(7 files)**, `npm run lint` 통과, `npm run build` 통과.
- 판단: 일반 테스트의 실제 공급자 노출과 영문 지역명으로 인한 강남 필터 누락은 회귀 테스트 및 실호출 결과로 수정 확인했다. 추천 답변은 누락 필드를 전달하고 추측 금지 규칙을 적용했지만, 프롬프트만으로 모든 생성 오류를 보장하지는 않는다.
- TODO: 결과 공고가 있는 조건에서 실제 생성 답변·추천 사유를 추가 확인하고, 기존 지역/날짜/본문 데이터 누락과 추천 직무 적합성 개선은 별도 작업으로 유지한다. 이번 작업은 재크롤링하지 않았다.
- 별도 읽기 전용 코드 리뷰에서 검토 범위 내 수정 필요 지적은 없었다. 잔여 한계: HTTP/OpenAI 가드는 테스트 함수 fixture 구간에 적용되며, 수집 단계에는 fake 공급자·빈 키·dotenv 비활성화를 먼저 적용한다.
- **작업 트리 정리 미완료:** 작업 중 다른 세션 변경으로 추정되는 파일이 계속 추가·수정되어 출처를 사용자에게 확인 요청했다. 아래 파일은 이번 두 수정에 포함하지 않고 보존했다. 임의 reset/stash/커밋은 하지 않았다: `backend/seeds/sites.json`, `backend/src/jobda/crawl/documents.py`, `backend/src/jobda/crawl/pattern_test.py`, `backend/src/jobda/parse/extractor.py`, `backend/src/jobda/pipeline/cli.py`, `backend/tests/test_pattern_test.py`, `backend/tests/test_jobkorea_detail.py`, `web/tests/ReactionLists.test.tsx`. 따라서 저장소 전체의 clean 상태는 다른 세션 변경 정리가 필요하다.

---

# 2026-11-07 J~K

브랜치 `feat/jobda-slice1`. 최신 실행 기록이며 아래 F~I/A~E는 과거 기록이다.

## J: Jev 라우터

- 커밋: `16a07b8` — `feat(chat): jev router with llm fallback`.
- `chat/router/` 패키지로 분리하고 기존 import를 export로 유지했다. 기본 Jev, confidence <0.7·오류·타임아웃이면 LLM fallback. 키 없음은 시작 경고·LLM 직행이며 LLM 1차에는 fallback이 없다.
- 실제 결정 경로 `jev`, `jev→llm`, `llm`을 ChatLog에 기록한다. RouteDecision이 라우터 비용을 전달하고 서비스의 조건 추출·답변 비용에 한 번만 합산한다. 낮은 신뢰도와 응답 검증 실패에서도 확인된 Jev usage 비용을 보존한다.
- 관리자 반응 API/화면: 기간 내 라우터별 처리 건수·평균 라우팅 지연(ms), fallback/(Jev 성공+fallback) 비율. LLM 직행은 분모에서 제외한다.

### 공식 문서 확인 (2026-11-07)

| 항목 | 결과·근거 |
| --- | --- |
| endpoint·인증 | 확인됨: `POST https://api.typesafe.ai/v1/systemone`, `Authorization: Bearer <token>`, JSON. [공식 API](https://docs.typesafe.ai/api/system-one) |
| 요청·응답 | 확인됨: model/state/questions, `type=choice`, `criteria` 옵션명→설명 맵. answers의 질문 ID 아래 choice/confidence/probabilities, usage.input_tokens/output_tokens. [Choice](https://docs.typesafe.ai/primitives/choice) |
| 모델·가격 | 확인됨: `jev-1.14.0`, 입력 $0.042/Mtok·출력 무료. config 단가로 반영. [모델](https://docs.typesafe.ai/models) |
| 오류 | 확인됨: 400/401/413/415/422/429/529 및 JSON 오류 본문. 429/529 backoff 권고. [오류 문서](https://docs.typesafe.ai/api/errors) |
| Python SDK | 확인됨: `typesafe-sdk`, TypeSafeClient/AsyncTypeSafeClient, SDK 기본 환경명 TYPESAFE_API_KEY. [공식 SDK](https://docs.typesafe.ai/sdk/python) |
| TODO(verify-docs) | 핵심 wire 사양·단가의 미확인 항목 없음. 실제 계정의 모델 접근 권한·청구 대조는 live/실행 결과와 별도로 확인 필요 |

### J 검증

실패 먼저: 새 백엔드 24실패(미구현 package/config/API 필드), 프론트 1실패(통계 표시 없음) 확인 후 구현했다. 최종 `uv run pytest`: **169 passed, 4 deselected**, `ruff check .` 통과, `mypy src` **55 files** 통과. `npx vitest run` **18 passed**, ESLint·Next production build 통과. DB URL은 지정 jobda_test를 사용했다. 실제 호출 테스트 하나를 live 마커로 추가했고 기본 제외했다.

첫 전체 검증은 로컬 .env의 bge-m3를 읽어 호스트 ML 미설치로 10실패했다. .env를 바꾸지 않고 테스트 프로세스에 `LLM_PROVIDER=fake EMBEDDER=fake OCR_ENGINE=fake ROUTER=llm`을 지정해 네트워크·키 없이 통과했다. 이후 테스트 헬퍼가 ROUTER 프로세스 설정의 영향을 받던 2실패도 테스트 내부 router 기본값을 명시해 해결했다. 별도 읽기 전용 리뷰에서 수정 필요 지적 없음.

### 판단: 무엇을 왜

1. 사용자 지정 checkout/브랜치에서 계속한다. 추가 설계 승인·별도 worktree로 중단하지 않았다. 실행 계획은 `2026-11-07-jobda-jk.md`에 남긴다.
2. 공식 SDK가 있지만 이미 설치된 httpx로 어댑터를 작성했다. 채팅 지연을 제한하려고 10초 timeout의 단일 시도 후 LLM fallback하며 SDK 재시도 의존성을 추가하지 않았다. 오류 본문·키·질문은 로그에 출력하지 않는다.
3. 모델 alias의 추후 단가 변경을 피하려고 문서에 확인된 버전 `jev-1.14.0`을 기본으로 고정했다.
4. .env에 누락된 ROUTER=jev만 추가했다. JEV_API_KEY는 기존 항목이 있어 변경하지 않았고 값은 읽어 출력하거나 보고하지 않았다. LLM_PROVIDER=openai·EMBEDDER=bge-m3는 유지한다.

## K: 진행 기록

새 목록: `https://www.jobkorea.co.kr/Recruit/JobList?dutyCtgr=10031&menucode=duty`.
검색어 대신 IT·개발 상위 직무 카테고리를 사용한다. 공개 HTTP 200과 응답 내 `condition.dutyCtgr=10031`, `dutyCtgrSelect=[10031]`, `Page=1`을 확인했다. Selenium 저장 DOM의 `duty_10031` 레이블도 **AI·개발·데이터**다. 일반 목록 `dev-gi-list` 안의 `td.tplTit strong/a`에서 GI_Read 링크만 추출한다. 광고·헤드헌팅 별도 영역·회사명 중복 링크·다음 페이지를 제외하고 첫 페이지 40개 고유 공고를 확인했다. 카테고리 공채는 여러 직무를 함께 모집할 수 있어 제목에 일반 공채가 남을 수 있다.

[robots.txt](https://www.jobkorea.co.kr/robots.txt)는 HTTP 200이며 일반 브라우저 UA와 프로젝트 정책의 `*` 그룹에서 새 목록 경로가 허용된다. `/Recruit/JobList/SpaceClick` 금지는 유지하며 그 경로를 요청하지 않는다. 로그인·캡차·차단 우회·UA 변경·프록시를 추가하지 않았다. 사람인 시드·사이트·패턴을 변경하지 않았다.

기존 잡코리아 23 indexed 및 duplicate 3건을 보존한다. production seed 중 잡코리아 항목만 선택해 `load_seed_sites`로 DB에 반영했다. 목록 패턴 버전 3이며 상세 패턴은 유지했다. 간격 3.0초, 최대100요청, 캐시24시간 기본값을 유지한다.

K의 URL·XPath 테스트 **2 failed → passed**를 확인한 뒤 전체 백엔드 **171 passed / 4 deselected**, ruff/mypy(55 files) 통과. 프론트 **18 passed**, ESLint·production build 통과. 별도 K 읽기 전용 리뷰도 수정 필요 지적 없음.

### K 실수집·파싱

`docker compose run --rm -T worker uv run --extra ml jobda pattern-test --site jobkorea --save`로 첫 페이지40건을 검사·저장했다. 차단·오류·예산 소진 없음, 실제40건 전부 검사했다.

| 패턴 필드 | 성공 / 전체 | 비율 |
| --- | ---: | ---: |
| company / title | 각각 40 / 40 | 100% |
| location | 0 / 40 | 0% |
| posted_at / deadline | 각각 35 / 40 | 87.5% |
| body | 28 / 40 | 70% |
| body_images | 33 / 40 | 82.5% |
| 모든 필드 | 0 / 40 | 0% |

목록 XPath는 정상이며 상세 패턴의 근무지역 미등록과 날짜 없는 신규 형태5건은 기존 한계로 남긴다. 본문 일부가 `입사 지원하기` 같은 짧은 문장인 경우도 text로 분류되므로 70%는 충분한 본문 확보·정제 정확도 보증이 아니다. 차단된 이미지를 우회하지 않는다.

| 실행 | 단계 | 입력 → 출력 | 실패 / 중복·건너뜀 | 비고 |
| --- | --- | ---: | ---: | --- |
| run13 | crawl | 40 → 40 | 0 / 0 | 신규 raw34 + 기존 raw6 갱신, skipped_images94, blocked 없음, 예산 소진 없음 |
| run14 | parse | 40 → 40 | 0 / 0 | EasyOCR, 저장 이미지1건 처리. text28 / image_blocked12 / ocr0 / empty0 |
| run14 | dedup | 40 → 40 | 0 / 0 | 기존 duplicate3건 보존, 새 중복 없음 |
| run15 | refine | 40 → 40 | 0 / 0 | 실제 OpenAI gpt-4o, $0.2272325, 평균 호출지연1681ms |
| run16 | index | 40 → 40 | 0 / 0 | 실제 bge-m3, 67청크, 외부 임베딩 API 비용 $0 |

실제 crawl은 `jobda crawl --site jobkorea`, parse/dedup은 `jobda run --steps parse,dedup`으로 worker에서 실행했다. crawl·parse에는 사용하지 않는 LLM/임베더만 프로세스에서 Fake로 지정했으며 실제 수집 브라우저·파싱·OCR을 사용했다. 정제는 기존 .env의 실제 OpenAI를 사용하고 색인은 bge-m3를 사용한다. 기존 23개 Job ID(4~26)는 삭제하지 않는다.

판단: 모델4.3GB 캐시의 Windows 복사는 심볼릭 링크 권한 오류로 실패했다. 불완전한 복사본만 절대 경로 확인 후 제거하고 공개 모델 캐시를 Linux Docker 볼륨 `jobda_jk_hf`로 스트리밍 복사해 재사용한다. 비밀값이나 원본 공고를 커밋하지 않는다. 모델 준비와 병렬로 정제를 진행하기 위해 refine/index를 별도 실행으로 나눈다. 정제에서도 사용하지 않는 임베더만 프로세스에서 Fake로 지정하며 실제 정제 모델을 바꾸지 않는다.

최종 DB: 잡코리아57공고, bge-m3 청크93개, 기존 Job ID4~26의23개 전부 보존. index는 Linux 캐시를 mount하고 HF/Transformers offline 모드에서 실행해 모델 파일 재다운로드 없이 처리했다. OpenAI 비용은 응답 usage와 설정 단가로 계산한 기록값이며 계정 청구서 대조값은 아니다.

`docker compose up -d --build api` 실행 완료. 최신 API에서 `/api/health`는 DB 포함 정상, 관리자 반응 API는 routers/router_fallback_rate를 정상 반환한다.

판단: 새 API에4.3GB 캐시를 다시 tar 복사하는 작업도 지연됐고 호스트 여유 메모리가 약1GB로 줄었다. 해당 복사·du 확인 프로세스만 종료하고, Compose의 API/worker에 공용 `hf_cache:/root/.cache/huggingface`를 추가했다. 볼륨명은 이미 정상 이전된 `jobda_jk_hf`이며 이후 재빌드에도 재사용한다. 기존 볼륨은 Compose 미생성 경고가 나오지만 정상 마운트되며 새 환경에는 Compose가 자동 생성한다. DB·data·수집 정책·worker manual 프로필은 유지한다. 모델 디스크 중복과 재다운로드를 막기 위한 최소 운영 변경이다.

Compose 회귀 테스트는 캐시 마운트 누락으로 **1 failed → passed**를 확인했다. 최초 subprocess 검사에서 Windows CP949 디코딩 오류가 발생해, Docker/.env를 읽지 않고 기존 방식대로 YAML을 검사하도록 테스트를 수정한 뒤 의도한 실패를 재확인했다. 최종 전체 검증은 **pytest172 passed / 4 live deselected, ruff 통과, mypy55 files 통과, Vitest18 passed, ESLint·build 통과**다. 지정 jobda_test DB를 사용하며 테스트 프로세스만 Fake 설정으로 실행했다.

### 실제 POST /api/chat 3건

최신 API의 실제 OpenAI/bge-m3/Jev를 사용했다. 질문마다 별도 UUID 세션, history=[]/slots=null로 요청했고 저장된 ChatLog의 질문·세션·라우터·비용을 대조했다. 아래 비용은 **Jev+OpenAI 합계**이며 OpenAI 단독 비용이라고 표시하지 않는다. 신규 Jev 라우팅3건 평균234ms, fallback0/3이다. 키는 출력하지 않았다.

| 질문 | HTTP / log ID | 추천 수 | 답변 요약·관찰 | 라우터 / 신뢰도 | 비용 USD |
| --- | --- | ---: | --- | --- | ---: |
| 강남 백엔드 신입 공고 추천해줘 | 200 / 12 | 1 | 코그니텀 AIOps 엔지니어(id50). **공고 지역은 빈 값인데 답변은 강남이라고 소개했다. 지역 조건 충족 검증 실패** | jev / 1.0 | 0.004001022 |
| 자바 파이썬 백엔드 4년차 경력 공고 추천해줘 | 200 / 13 | 3 | 인투에듀 Python 풀스택(id30), 위쉬정보기술 Java(id40), 자비스 운영SW(id49) 추천. Java/Python 스킬·경력4년 슬롯 추출 | jev / 1.0 | 0.004706358 |
| 데이터 엔지니어 공고 있어? | 200 / 14 | 1 | 피엠인터내셔널코리아 시니어 AI 및 데이터 분석 전문가(id47) 추천. **정확한 데이터 엔지니어 직무 일치는 아님** | jev / 0.99 | 0.004015938 |

채팅 비용 합계 **$0.012723318**. 이번 정제비용 **$0.2272325(OpenAI)**와 합친 관측 총비용은 **$0.239955818(OpenAI+Jev)**다. 실제 Jev 모델/API 접근·선택·신뢰도·로그 기록을 확인했다. 유료 live 테스트는 별도로 실행하지 않았으며 기본4개 live 제외를 유지했다.

### 판단·남은 TODO·사용자 확인

1. J 커밋은 `16a07b8` (`feat(chat): jev router with llm fallback`), K 커밋은 `2b35017` (`feat(crawl): jobkorea it category list`)이다. 이 확정 해시를 기재하는 문서 커밋을 별도로 남긴다. 브랜치 `feat/jobda-slice1`에 보존하고 push/merge하지 않는다.
2. 별도 읽기 전용 리뷰는 J, K 목록, Compose 캐시 변경에서 수정 필요 지적 없음이었다. 최종 테스트·lint 성공은 위 실측 추천 품질 문제의 해결을 뜻하지 않는다.
3. 첫 질문의 LLM 조건 추출이 location=`Gangnam`, job_category=`Backend`를 반환했다. 현재 지역 사전에서 영어 별칭을 인식하지 못해 강남 필터가 적용되지 않고 지역 미상 공고가 추천됐다. 답변의 강남 주장은 근거 부족이다. **TODO: 슬롯 지역을 사전의 정규화 값으로 제한하고, 알 수 없는 지역 조건을 조용히 해제하지 않으며, 답변에서도 미상 지역을 확정하지 않도록 회귀 테스트·수정 필요.** 이번 J/K 라우터·목록 범위에서 검색 동작을 추가 변경하지 않고 관찰을 공개한다.
4. **TODO: 상세 패턴 근무지역0/40, 날짜5건 누락, 본문 이미지 차단12건·짧은 text 본문의 충분성, 추천 직무 적합성**을 후속 검수해야 한다. 공채·광고성 또는 복수 직무 공고가 상위 카테고리에 남으므로 IT 전용 제목만 보장하지 않는다. 사용자 확인은 추천 공고 원문·조건의 실제 일치 여부이며 우회 수집은 하지 않는다.
5. **TODO: §0-5 라우터3종 정량 비교·라벨 평가셋과 confidence0.7 튜닝**은 후속 Phase10이다. 이번은 Jev 구현·fallback 동작 검증이며 비교 평가 완료가 아니다.
6. `TODO(verify-docs)`로 남길 Jev 핵심 API·가격 미확인 항목은 없다. 계정별 청구와 usage 기반 비용 대조는 사용자 콘솔 확인이 필요하다. 실제 키를 다시 입력하거나 추가 승인을 기다려야 하는 구현 항목은 없다.

최종 검증 명령: backend에서 지정 TEST_DATABASE_URL 및 테스트용 프로세스 Fake 설정으로 `uv run pytest`, `uv run ruff check .`, `uv run mypy src`; web에서 `npx vitest run`, `npm run lint`, `npm run build`. API 재빌드·health·관리자 통계·실제3채팅을 확인했다. data/·원본·비밀값은 커밋 대상에서 제외한다.

---

# 잡다 slice1 마무리 — 2026-11-07 F~I

브랜치: `feat/jobda-slice1`. 이 섹션이 최신 상태이며 아래 A~E 및 Task 1~21은 과거 기록이다.

**결과:** 사람인 비활성 사유·관리 화면, robots 네트워크 요청 집계, 예산 소진 partial, 본문 상태 및 null 보호를 구현했다. 기존 잡코리아 실데이터 23건을 Fake refine/index로 처리했다. 실제 OpenAI 키와 bge-m3는 사용하지 않았다. 원본·비밀값은 커밋하지 않았다.

**실행 중 지시 위반/제약:** 첫 `docker compose up -d`가 구버전 워커의 기본 `run-all`까지 자동 시작했다. 이를 사전에 확인하지 못했다. run=9에 사람인 `DomainNotAllowed` 1건(접속 시도), 잡코리아 목록 23건 중 변경 없음 22건·재처리 1건, 신규 raw 0건이 기록됐다. 사람인 재시도 금지 및 새 크롤링 금지 조건을 전체 세션에서 충족했다고 주장하지 않는다. 우회는 하지 않았다. 이미 종료된 실행과 결과를 삭제하지 않았고 이후에는 수집을 실행하지 않았다. 재발 방지로 worker를 `manual` 프로필로 옮겼다. 실패 테스트 → 프로필 추가 → `docker compose config --services`가 db/api만 출력함을 확인했다.

## F~I 커밋

| 작업 | 커밋 | 내용 |
| --- | --- | --- |
| F | `7c8fd83` | 사람인 enabled=false, disabled_reason·0004, 시드 upsert·사이트 편집·관제 비활성 구분 |
| G | `995832b` | 캐시 robots 슬롯/간격 제외, 실제 요청만 계산, budget_exhausted=true·partial, 자동 font/media 차단 |
| H | `6598c8e` | parsed.meta.body_status·0005, 본문 필드 null, 카드/상세 API 안내, 관제 상태별 합계 |
| I | 이 섹션을 포함한 `docs: slice1 wrap-up report` 최종 커밋 | 기존 23건 Fake 검증, README 실행 안내, 워커 자동 수집 방지, 최종 리뷰 호환성 수정·회귀 테스트. 해시는 Git 및 최종 답변에 기재 |

## 실데이터 Fake 실행

대상은 site_id=2, 기존 run_id=6/9의 raw 23건이다. 합성 공고 6건을 제외했다. 시작 시 구버전 run=9가 이미 Fake 정제·적재했으므로 이 23건만 `parsed`로 되돌려 H 규칙으로 다시 정제했다. 공고 ID와 청크의 job_id 연결, HTML·OCR 텍스트·정규화 해시를 보존했다. 재색인 시 해당 공고의 청크는 교체된다.

```powershell
# backend, 이번 검증은 프로세스 환경변수로만 지정
$env:LLM_PROVIDER='fake'
$env:EMBEDDER='fake'
$env:OCR_ENGINE='fake'
uv run jobda run --steps refine,index
```

| 실행 | 단계 | 입력 → 출력 | 실패 / 건너뜀 | 비고 |
| --- | --- | --- | --- | --- |
| 과거 run=6 | crawl | 23 → 23 | 사람인 1 / 0 | 11-06 수집 기록, 이번 의도한 I 실행에서 재수집하지 않음 |
| 과거 run=7 | parse / dedup | 각각 23 → 23 | 각각 0 / 0 | EasyOCR 저장 결과 재사용 |
| run=10 | 본문 상태 보정(parse 기록) | 23 → 23 | 0 / 0 | 저장 HTML·OCR만 조회, 재파싱·OCR·네트워크 요청 없음; meta.cached_body_status_only=true |
| run=11 | refine | 23 → 23 | 0 / 0 | Fake, 비용 $0 |
| run=11 | index | 23 → 23 | 0 / 0 | Fake, 57청크 |

| body_status | parsed | jobs |
| --- | ---: | ---: |
| text | 17 | 17 |
| ocr | 0 | 0 |
| image_blocked | 6 | 6 |
| empty | 0 | 0 |

`text`는 본문 텍스트가 있는 경우의 우선 상태다. OCR을 일부 보조 사용한 텍스트 공고도 text로 센다. 따라서 ocr=0이 과거 EasyOCR 미실행을 뜻하지 않는다. image_blocked 6건은 원문 메타데이터만 유지하고 직무·경력·학력·고용형태·급여·필수/우대 스킬·업무·자격·우대 문장을 모두 SQL NULL로 저장했다. 실데이터 Fake는 처리 경로 검증이며 정제 정확도나 추천 품질의 실측이 아니다.

관제는 날짜별 실행량 합계이므로 run=9/10/11 재처리를 포함한 일일 refine/index 합계는 각각 46건이며 고유 실공고 수는 23건이다. run=10의 parse 수치는 본문 상태 보정 23건으로 OCR 신규 처리량과 구분한다. run=9의 실패도 삭제하지 않았으므로 오늘 crawl은 partial로 표시되며, 현재 비활성 사람인은 별도 비활성 사유로 보인다. 과거 실패는 비활성화만으로 소급 삭제하지 않는다.

## 검증

| 작업 | 백엔드 pytest | 프론트 Vitest | ruff / mypy / ESLint / build |
| --- | --- | --- | --- |
| F | 121 통과 / 0 실패 | 13 통과 / 0 실패 | 모두 통과 |
| G | 127 통과 / 0 실패 | 14 통과 / 0 실패 | 모두 통과 |
| H | 136 통과 / 0 실패 | 17 통과 / 0 실패 | 모두 통과 |
| I 최종 | 145 통과 / 0 실패 | 17 통과 / 0 실패 | 모두 통과 (mypy 51 소스 파일) |

지정 `TEST_DATABASE_URL=postgresql+psycopg://jobda:jobda@localhost:5432/jobda_test`로 실행했다. 기본 live 3개는 deselected이며 외부 사이트 live 재검증은 하지 않는다. 각 기능은 실패를 먼저 확인했다(F 백엔드 3/프론트 2, G 백엔드 4, H 백엔드 9/프론트 3). 기존 동작 유지 검증인 비활성 사이트 건너뛰기와 partial UI는 통과 테스트로 확인했다. I의 워커 자동 실행 회귀 테스트도 `profiles` 누락으로 실패한 뒤 통과했다. Alembic 0004·0005를 개발/테스트 DB에 정상 적용했다.

읽기 전용 최종 리뷰의 중요 지적 2건을 수정했다. 과거 budget_exhausted dict와 신규 bool 혼합 집계가 API 예외/잘못된 형식을 만들던 문제를 순서·true/false 조합 8개 실패 테스트로 재현한 뒤 boolean OR·별도 사이트별 OR로 정규화했다. 호스트 Compose 설정 테스트가 backend-only 이미지에서 파일 미존재로 실패하는 문제도 실제 Docker에서 재현하고 호스트 파일이 없는 이미지에서만 명시적으로 skip하게 했다(호스트 검증은 통과). 보류한 minor는 없다.

API·worker 이미지를 갱신하고 API만 재시작했다. 실제 로컬 HTTP overview와 `/api/jobs/10`에서 5단계가 모두 waiting 이외 상태이고, 비활성 사유·image_blocked·빈 스킬 목록·원문 URL이 응답되는 것을 확인했다. image_blocked 6건 모두 본문 기반 필드 SQL NULL임을 DB 조회로 확인했다. 호스트 테스트는 skip 0, live 3 deselected; backend-only 이미지의 호스트 Compose 테스트는 1 skipped / 0 failed다.

## 판단: 무엇을 왜

1. 사용자 지정 checkout·브랜치에서 계속했다. 별도 worktree·재승인으로 중단하지 않았다.
2. step 상태는 기존 pipeline_step_runs.meta.status에 success/partial로 남기고 실행 상태·API·UI에 반영했다. 별도 상태 컬럼 마이그레이션을 늘리지 않았다. 과거 budget_exhausted 사이트별 dict도 API가 해석한다. 새 기록은 boolean과 budget_exhausted_by_site를 분리한다.
3. 자동 font/media는 렌더링에 필요 없어 CDP Fetch에서 차단한다. script/stylesheet/xhr/fetch는 공개 DOM 렌더링에 필요해 허용하며 명시적 수집 요청 100회 예산에는 넣지 않는다. 이 한도는 브라우저 전체 네트워크 요청 수가 아니다. 사용자 지시의 예외 범위이며 향후 모든 자동 요청에 robots·예산을 적용하는 과제와 구분한다.
4. 기존 본문·스킬 컬럼은 NOT NULL이라 “알 수 없음”을 정확히 저장할 수 없었다. 0005로 nullable로 변경하고 parsed.meta 및 jobs.body_status를 추가했다. 검색·청킹·카드가 null을 안전하게 처리한다. 불명 값을 임의 문자열로 바꾸지 않으므로 NULL 데이터가 있는 0005 downgrade는 PostgreSQL이 거부한다.
5. body_status는 텍스트→OCR→소스 이미지는 있으나 저장 이미지 없음(image_blocked)→empty 순서로 분류한다. 실제 6건은 이전에 확인한 CDN robots·허용 목록 제약과 일치한다. 이미지 다운로드 오류를 세분화한 원인 이력은 현재 raw에 없으므로 상태는 본문 확보 여부를 나타내며 개별 이미지의 HTTP 오류 원인 분류를 대신하지 않는다.
6. 저장된 23건을 OCR 재실행 없이 보정했다. Docker `/app/data` 경로와 Windows 저장 경로를 로컬 data로 해석해 읽었고 HTML·OCR·해시를 덮어쓰지 않았다. run=10 메타데이터에 보정 작업임을 명시했다.
7. 자동 run-all 사고의 원인은 Compose 기본 서비스에 부작용 있는 일회성 worker가 포함된 점이다. worker manual 프로필로 최소 변경했고 `compose run worker`는 계속 지원한다. run=9를 보존해 의도하지 않은 시도를 숨기지 않는다.
8. README의 DAILY_LLM_BUDGET_USD는 실제 코드가 제공하는 채팅 답변 제한 범위를 설명한다. 배치 refine의 엄격한 강제 지출 한도를 구현했다고 주장하지 않는다. 실제 키·단가·모델 검증은 사용자 단계로 남긴다.
9. 최종 리뷰에서 검토 후 유지한 동작: empty에도 사용자가 지정한 동일 이미지 본문 안내 문구를 사용한다. 텍스트 우선 상태 정의를 유지하며 경력 등 알 수 없는 값은 필터 조건을 충족한다고 추측하지 않는다. NULL 본문 필드는 검색·청킹·카드에서 안전하게 처리한다. 사람인 패턴·호스트 보존과 브라우저 생성 전 비활성 제외를 유지한다. 리뷰는 읽기 전용이므로 실키/bge-m3·외부 사이트·DB 실측 자체는 별도로 보증하지 않으며 위 실제 DB/HTTP/테스트 증거는 구현자가 확인했다.
10. 중요 리뷰 수정은 최종 I 커밋에 포함한다. 새 형식만 처리하는 대신 과거 실행도 정상 조회하게 하며 집계 meta.status도 주 상태와 일치시킨다. Compose 회귀 테스트는 호스트 checkout에서만 설정 파일을 읽고 backend-only 이미지에는 설정 파일을 추가 복사하지 않는다. 필요 없는 배포 파일을 이미지에 넣지 않으면서 테스트 이식성을 지킨다.

## 남은 TODO·사용자 확인

- 실제 OpenAI 키로 정제 결과를 검수하고 bge-m3로 재색인·FAQ 임베딩·추천 품질을 확인해야 한다. Fake indexed 상태의 실제 잡코리아 공고만 되돌리는 SQL과 실행 명령을 README에 제공했다. 키 입력·실제 과금 실행은 이번 범위에서 수행하지 않았다.
- 잡코리아 이미지형 본문 6건은 원문 링크로 확인해야 한다. robots를 완화해 OCR 자료를 받지 않는다. 본문 텍스트 73.91% 및 전체 OCR 충실도 미검증은 유지한다.
- 사람인은 비활성으로 유지한다. 이번 세션의 의도치 않은 run=9 접속 시도는 위 제약 항목으로 명시하며 향후 재시도·우회를 작업에 포함하지 않는다.
- `posted_at=접수 시작일` 의미, 지역 별칭 초안 50개, FAQ 추가 작성 및 평가 라벨은 사용자 검토/작성 항목이다.
- 배치 refine 비용 가드·동시 비용 예약, 자동 렌더링 리소스 전반의 네트워크 정책, 공개 인증·배포 검수는 후속 범위다. 이번에 공개 배포·push/merge는 하지 않았다.

---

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
