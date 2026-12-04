<p align="center">
  <img src="docs/images/hero.svg" alt="잡다 Jobda — 채용공고, 검색하지 말고 물어보세요" width="100%" />
</p>

<p align="center">
  <a href="https://jobda-portfolio.hollow-helm.workers.dev/"><img src="https://img.shields.io/badge/Live_Demo-바로_써보기-3B82F6?style=for-the-badge&logo=cloudflare&logoColor=white" alt="Live Demo" /></a>
</p>

<p align="center">
  <img src="https://img.shields.io/badge/tests-315_passed-22C55E?logo=pytest&logoColor=white" alt="backend tests" />
  <img src="https://img.shields.io/badge/web_tests-37_passed-22C55E?logo=vitest&logoColor=white" alt="web tests" />
  <img src="https://img.shields.io/badge/mypy-strict-2A6DB2" alt="mypy" />
  <img src="https://img.shields.io/badge/ruff-passing-D7FF64?logo=ruff&logoColor=black" alt="ruff" />
</p>

<p align="center">
  <img src="https://img.shields.io/badge/-Python_3.12-3776AB?logo=python&logoColor=white" alt="Python" />
  <img src="https://img.shields.io/badge/-FastAPI-009688?logo=fastapi&logoColor=white" alt="FastAPI" />
  <img src="https://img.shields.io/badge/-PostgreSQL_+_pgvector-4169E1?logo=postgresql&logoColor=white" alt="PostgreSQL" />
  <img src="https://img.shields.io/badge/-Next.js_16-000000?logo=nextdotjs&logoColor=white" alt="Next.js" />
  <img src="https://img.shields.io/badge/-TypeScript-3178C6?logo=typescript&logoColor=white" alt="TypeScript" />
  <img src="https://img.shields.io/badge/-Cloudflare-F38020?logo=cloudflare&logoColor=white" alt="Cloudflare" />
  <img src="https://img.shields.io/badge/-Docker-2496ED?logo=docker&logoColor=white" alt="Docker" />
</p>

<div align="center">

<sub><strong>Powered by</strong></sub>

<table aria-label="잡다를 움직이는 AI와 인프라">
<tr>
<td width="25%" align="center">
  <a href="https://typesafe.ai"><img src="docs/images/logos/typesafe.png" height="48" alt="Typesafe" /></a><br />
  <strong>Jev</strong><br />
  <sub>의도 라우팅<br /><code>jev-1.14.0</code></sub>
</td>
<td width="25%" align="center">
  <a href="https://platform.openai.com"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/logos/openai-dark.svg" /><img src="docs/images/logos/openai-light.svg" height="48" alt="OpenAI" /></picture></a><br />
  <strong>GPT</strong><br />
  <sub>정제 · 조건 추출 · 답변<br /><code>gpt-4o</code></sub>
</td>
<td width="25%" align="center">
  <a href="https://huggingface.co/BAAI/bge-m3"><picture><source media="(prefers-color-scheme: dark)" srcset="docs/images/logos/bge-dark.svg" /><img src="docs/images/logos/bge-light.svg" height="48" alt="BAAI" /></picture></a><br />
  <strong>bge-m3</strong><br />
  <sub>로컬 임베딩<br /><code>BAAI/bge-m3</code></sub>
</td>
<td width="25%" align="center">
  <a href="https://workers.cloudflare.com"><img src="docs/images/logos/cloudflare.svg" height="48" alt="Cloudflare" /></a><br />
  <strong>Cloudflare</strong><br />
  <sub>Workers · D1 · Tunnel<br />배포 · 인증</sub>
</td>
</tr>
</table>

</div>

<p align="center"><a href="#로컬에서-실행하기">로컬 실행 ↓</a> · <a href="#ai는-어떻게-동작하나">AI 동작 방식 ↓</a> · <a href="HANDOFF.md">운영 인수인계</a></p>

# 잡다 · Jobda

서울 채용공고를 매일 모아 정제하고, 자연어 질문에 맞는 공고를 **원문 링크와 함께** 추천하는 서비스입니다. 수집, OCR, LLM 정제, 하이브리드 검색, 대화형 추천, 운영 관제까지 혼자 설계하고 구현해서 실제로 배포했습니다.

```text
수집 → 파싱 → GPT 정제 → bge-m3 임베딩 → ┐
                                          ├→ 하이브리드 검색(RRF) → GPT 답변 → 추천 카드
사용자 질문 → Jev 의도 라우팅 → 조건 추출 → ┘
```

> 빠른 판단은 작은 모델(Jev)에 맡기고, 생성은 큰 모델(GPT)에 맡깁니다. 근거는 언제나 원문입니다.

| 지표 (2026-12-04 운영 기준) | 값 | 의미 |
| --- | --: | --- |
| 누적 수집 공고 | **8,286건** | 하루 6회(08~18시, 2시간 간격) 자동 수집 |
| 검색 가능 공고 | **7,825건** | 정제와 임베딩을 마치고 pgvector에 들어간 공고 |
| 하루 처리량 | **1,444건** | 상세 수집, 파싱, 정제, 적재 4단계 모두 통과율 100% |
| 중복 스킵 | **4,301건** | 내용 해시로 GPT 호출 전에 걸러 냄 |
| 정제 비용 | **≈ $0.004/건** | 1,444건에 $5.47 (gpt-4o 구조화 출력) |
| Jev 단독 라우팅 비율 | **89%** | 41/46 질문을 GPT 없이 분류, 평균 205ms |
| 테스트 | **315 + 37** | 백엔드 pytest와 웹 Vitest, DB 통합 테스트 포함 |

### 💬 잡다에 바로 질문해 보기

아래 링크를 누르면 시연 사이트가 열리면서 그 질문이 바로 전송됩니다. 로그인 없이 1번, 가입하면 5번까지 질문할 수 있어요.

| 질문 | 확인할 수 있는 것 |
| --- | --- |
| [**서울 강서구 자바 백엔드 공고 찾아줘** ↗](https://jobda-portfolio.hollow-helm.workers.dev/?q=%EC%84%9C%EC%9A%B8%20%EA%B0%95%EC%84%9C%EA%B5%AC%20%EC%9E%90%EB%B0%94%20%EB%B0%B1%EC%97%94%EB%93%9C%20%EA%B3%B5%EA%B3%A0%20%EC%B0%BE%EC%95%84%EC%A4%98) | 지역·기술 조건 추출, 하이브리드 검색, 카드별 추천 이유 |
| [**강남 신입 프론트엔드 공고 있어?** ↗](https://jobda-portfolio.hollow-helm.workers.dev/?q=%EA%B0%95%EB%82%A8%20%EC%8B%A0%EC%9E%85%20%ED%94%84%EB%A1%A0%ED%8A%B8%EC%97%94%EB%93%9C%20%EA%B3%B5%EA%B3%A0%20%EC%9E%88%EC%96%B4%3F) | 별칭 지역(강남 → 강남구)과 신입 조건 필터 |
| [**경력 3년 데이터 분석가 공고 추천해줘** ↗](https://jobda-portfolio.hollow-helm.workers.dev/?q=%EA%B2%BD%EB%A0%A5%203%EB%85%84%20%EB%8D%B0%EC%9D%B4%ED%84%B0%20%EB%B6%84%EC%84%9D%EA%B0%80%20%EA%B3%B5%EA%B3%A0%20%EC%B6%94%EC%B2%9C%ED%95%B4%EC%A4%98) | 경력 연차 조건과 직무 매칭 |
| [**잡다는 어떤 공고를 모아요?** ↗](https://jobda-portfolio.hollow-helm.workers.dev/?q=%EC%9E%A1%EB%8B%A4%EB%8A%94%20%EC%96%B4%EB%96%A4%20%EA%B3%B5%EA%B3%A0%EB%A5%BC%20%EB%AA%A8%EC%95%84%EC%9A%94%3F) | FAQ로 분류된 서비스 안내 질문은 GPT 답변 생성 없이 바로 답합니다 |
<table>
<tr>
<td width="50%"><img src="docs/images/home.png" alt="잡다 사용자 홈 화면: 자연어 입력창, 대상별 추천 질문, 이번 주 많이 찾은 공고 카드" /></td>
<td width="50%"><img src="docs/images/chat.png" alt="잡다 대화 화면: 서울 강서구 자바 백엔드 질문에 추천 카드 2개, 요약, 카드별 추천 이유, 제안 질문이 이어서 표시됨" /></td>
</tr>
<tr>
<td align="center"><sub>홈. 질문을 입력하거나 대상별 추천 질문을 고릅니다.</sub></td>
<td align="center"><sub>답변. 카드 → 요약 → 카드별 추천 이유 → 다음 제안 순서로 나옵니다.</sub></td>
</tr>
</table>

## 목차

- [AI는 어떻게 동작하나](#ai는-어떻게-동작하나)
  - [1단계 · Jev 의도 라우팅](#1단계--jev-의도-라우팅)
  - [2단계 · GPT가 하는 일](#2단계--gpt가-하는-일)
  - [환각을 막는 장치](#환각을-막는-장치)
- [수집 파이프라인](#수집-파이프라인)
- [주요 기능](#주요-기능)
- [운영 관제](#운영-관제)
- [배포 구조와 보안](#배포-구조와-보안)
- [로컬에서 실행하기](#로컬에서-실행하기)
- [자주 묻는 질문](#자주-묻는-질문)

## AI는 어떻게 동작하나

질문 하나는 아래 순서로 처리됩니다. **분류는 Jev**, **이해와 생성은 GPT**, **검색은 bge-m3와 PostgreSQL**이 맡습니다.

```mermaid
sequenceDiagram
    autonumber
    participant U as 사용자
    participant S as ChatService
    participant J as Jev (Typesafe)
    participant G as GPT-4o
    participant DB as PostgreSQL + pgvector

    U->>S: "강남 신입 백엔드 공고 있어?"
    S->>J: POST /systemone · choice 4지선다
    J-->>S: recommend (confidence 0.98)
    alt confidence < 0.7 또는 오류·타임아웃
        S->>G: LLM 라우터로 재분류
        G-->>S: route (router = jev→llm)
    end
    S->>G: 조건(슬롯) 추출 · 이전 조건과 병합
    G-->>S: {location: 강남, career: 0, job: 백엔드}
    S->>DB: 키워드 검색 + 벡터 검색 → RRF
    DB-->>S: 후보 공고 5건
    S->>G: 후보만 근거로 답변 생성 (스트리밍)
    G-->>U: 답변 토큰 스트리밍
    S-->>U: 검증된 공고 ID만 카드로 표시
```

### 1단계 · Jev 의도 라우팅

<img src="docs/images/logos/typesafe.png" height="20" alt="" /> [Typesafe](https://typesafe.ai)의 **Jev**는 정해진 선택지 중 하나를 고르는 데 특화된 작은 모델입니다. 잡다는 매 질문을 GPT에 보내기 전에 Jev의 `choice` 프리미티브로 의도를 먼저 분류합니다.

| 라우트 | 기준 | 이후 처리 |
| --- | --- | --- |
| `recommend` | 직무·기술·지역·경력 조건 검색, 이전 추천 조건 변경 | 조건 추출 → 하이브리드 검색 → GPT 답변 |
| `faq` | 이용 방법, 추천 원리, 데이터 출처 같은 서비스 질문 | FAQ 임베딩 검색 (GPT 호출 없음) |
| `smalltalk` | 인사, 자기소개, 할 수 있는 일 문의 | GPT가 짧게 소개 |
| `out_of_scope` | 채용과 무관한 요청 | 고정 안내 문구 (GPT 호출 없음) |

```jsonc
// POST {JEV_BASE_URL}/systemone  — backend/src/jobda/chat/router/jev.py
{
  "model": "jev-1.14.0",
  "state": { "message": "강남 신입 백엔드 공고 있어?", "history": [ ... ] },
  "questions": {
    "route": {
      "type": "choice",
      "instructions": "사용자의 현재 질문 의도를 대화 맥락에 따라 분류하세요.",
      "criteria": { "recommend": "...", "faq": "...", "smalltalk": "...", "out_of_scope": "..." }
    }
  }
}
// ← { "answers": { "route": { "choice": "recommend", "confidence": 0.98, "probabilities": {...} } } }
```

**안전하게 GPT로 넘기는 폴백**: `FallbackRouter`가 Jev 결과를 그대로 믿지 않습니다.

- **응답 검증:** 확률 분포가 4개 라우트를 모두 덮는지, 합이 1인지, 고른 라우트가 최댓값인지 Pydantic으로 확인합니다. 하나라도 어긋나면 `invalid_response`로 처리합니다.
- **신뢰도 미달:** `confidence < 0.7`(`ROUTER_CONFIDENCE_THRESHOLD`)이면 GPT 라우터가 다시 분류합니다. 이때 `low_confidence`로 남깁니다.
- **오류와 타임아웃:** 10초 안에 한 번만 시도하고 재시도하지 않습니다. 실패하면 바로 GPT로 넘겨 채팅 지연을 막고, `timeout` 또는 `error`로 남깁니다.
- **키가 없을 때:** 시작할 때 경고를 남기고 GPT 라우터만 씁니다.
- **기록:** 모든 결정은 `router_name`(`jev`, `jev→llm`, `llm`)과 폴백 사유, 비용, 지연 시간과 함께 `chat_logs`에 남아 관리자 화면에서 볼 수 있습니다. 질문 원문, 응답 본문, 헤더는 로그에 남기지 않습니다.

**실측 (운영 질문 로그 46건)**

| 라우터 | 건수 | 평균 신뢰도 | 평균 라우팅 지연 |
| --- | --: | --: | --: |
| `jev` 단독 | 41 (89%) | 0.97 | **205ms** |
| `jev→llm` 폴백 (low_confidence) | 2 (4%) | 0.90 | 1,503ms |
| `region_choice` (지역 되묻기 응답, 라우팅 생략) | 3 (7%) | 1.00 | 0ms |

GPT로 넘어간 경우는 라우팅이 약 7배 느렸습니다. Jev가 대부분의 질문을 GPT보다 빠르고 싸게 분류합니다(입력 $0.042/1M 토큰, 출력 무료).

### 2단계 · GPT가 하는 일

<img src="docs/images/logos/openai-light.svg" height="18" alt="" /> GPT는 모든 호출에서 **Structured Outputs**(`chat.completions.parse`, Pydantic 스키마)를 씁니다. 자유 텍스트를 파싱하지 않고 스키마에 맞는 JSON만 받습니다. 거절(refusal)과 파싱 실패는 예외로 처리합니다.

| 역할 | 언제 | 입력 → 출력 스키마 | 코드 |
| --- | --- | --- | --- |
| **공고 정제** | 수집 파이프라인 | 공고 본문 → `JobPostingLLM`(회사, 직무, 지역, 경력 유형·연수, 학력, 고용 형태, 급여, 필수·우대 기술, 마감일 …) | [`refine/`](backend/src/jobda/refine/) |
| **조건 추출** | `recommend` 질문마다 | 질문, 이전 조건, 최근 대화 6턴 → `SlotsLLM`(직무, 지역, 경력, 기술, 고용 형태) | [`chat/slots.py`](backend/src/jobda/chat/slots.py) |
| **추천 답변** | 검색 후 | 질문, 요청 조건, 후보 공고 ≤5건 → `AnswerOut`(answer_text, job_ids, reasons, no_match) | [`chat/service.py`](backend/src/jobda/chat/service.py) |
| **스몰토크** | `smalltalk` | 질문 → `SmalltalkOut` | 〃 |
| **폴백 라우터** | Jev가 불확실할 때 | 질문, 대화 → `RouteOut`(route, confidence) | [`chat/router/llm.py`](backend/src/jobda/chat/router/llm.py) |

- **조건 병합:** “마포로 바꿔줘”라고 하면 지역만 바꾸고 직무와 기술 조건은 유지합니다. “다른 공고도 보여줘”라고 하면 이미 보여 준 공고를 빼고 다시 찾습니다.
- **스트리밍:** 답변은 구조화 출력을 스트리밍으로 받습니다. 아직 닫히지 않은 JSON에서도 `answer_text` 필드를 부분적으로 해석해 토큰 단위로 화면에 흘려보냅니다([`partial_string`](backend/src/jobda/llm/openai_client.py)).
- **비용 상한:** 오늘 쓴 비용(채팅 + 파이프라인)이 `DAILY_LLM_BUDGET_USD`를 넘으면 GPT 답변 생성을 멈추고 **간단 모드**(검색 결과 카드만)로 응답합니다.
- **교체 가능:** LLM, 임베딩, OCR은 모두 어댑터 인터페이스 뒤에 있습니다. `LLM_PROVIDER=fake`, `EMBEDDER=fake`로 바꾸면 키 없이 전체 흐름을 테스트할 수 있습니다.

### 환각을 막는 장치

| 장치 | 동작 |
| --- | --- |
| 근거 제한 | 프롬프트에 후보 공고 ≤5건만 넣고, 공고 데이터에 없는 지역·경력·마감·업무는 말하지 않게 합니다. |
| ID 화이트리스트 | GPT가 돌려준 `job_ids` 중 이번 후보에 실제로 있는 ID만 카드로 만듭니다([`filter_answer_ids`](backend/src/jobda/chat/guard.py)). |
| 일치 없음 처리 | 맞는 공고가 없으면 `no_match=true`로 받고, 관련 없는 공고를 대안으로 띄우지 않습니다. |
| 기술 OR 보정 | 요청 기술이 하나라도 겹치는 공고는 GPT가 “모든 기술 필수”로 잘못 읽어도 카드에 남깁니다. |
| 원문 링크 | 모든 카드는 사람인·잡코리아 원문으로 연결됩니다. |

## 수집 파이프라인

```mermaid
flowchart LR
    A[상세 수집<br/>사람인 · 잡코리아] --> B[파싱<br/>본문 추출 · OCR 경로]
    B --> C[GPT 정제<br/>JobPostingLLM · 해시 중복 제거]
    C --> D[색인<br/>청크 · bge-m3 임베딩]
    D --> E[(PostgreSQL<br/>+ pgvector)]
```

1. **수집:** 서울 지역의 IT, 영상, 디자인, 영업, 교육, 회계, 마케팅, 인사 피드를 사이트마다 최대 3페이지씩 돕니다. robots.txt를 확인하고 요청 간격 3초, 실행당 요청 수 상한을 지킵니다. 캡차를 만나면 우회하지 않고 해당 피드를 건너뛴 뒤 기록합니다. 사람인 공식 Open API 수집 경로도 구현했습니다(`SARAMIN_API_KEY`).
2. **파싱:** 상세 페이지 본문을 추출합니다. 이미지로만 된 공고를 위한 OCR 어댑터(EasyOCR, PaddleOCR)를 구현했습니다. 현재 운영에서는 OCR을 끄고, 그런 공고는 “원문에서 확인”으로 안내합니다.
3. **정제:** 내용 해시가 같은 공고는 GPT 호출 전에 걸러 냅니다. 남은 공고만 `JobPostingLLM` 스키마로 구조화하고, 지역명은 별칭 사전으로 표준화합니다.
4. **색인:** 공고를 청크로 나눠 **BAAI/bge-m3**(로컬, sentence-transformers)로 임베딩하고 pgvector에 저장합니다.
5. **검색:** 키워드 검색과 벡터 검색 순위를 **Reciprocal Rank Fusion**으로 합칩니다. 지역, 경력, 고용 형태는 필터로 겁니다.

## 주요 기능

| 사용자 | 운영자 |
| --- | --- |
| 자연어 질문 또는 추천 질문으로 시작 | 수집, 파싱, 정제, 적재 단계별 입력, 출력, 실패 원인 |
| 지역·경력 칩으로 조건 좁히기 | 최근 7일 적재 추이와 사이트별 수집량 |
| 대화 중에 조건 바꾸기 (“마포로 바꿔줘”) | 질문 추이, 인기 키워드, 회원과 비회원의 사용량 비교 |
| 추천 카드(회사, 지역, 마감 D-day) → 원문 | 질문 원문, 답변, **라우터 판단(Jev/폴백)** 열람 |
| 회원 가입 후 최근 대화 이어 가기 | 사이트별 수집 규칙과 robots.txt 확인 시각 |

비회원은 브라우저당 질문 1회, 회원은 계정당 무료 질문 5회를 쓸 수 있습니다. 관리자 화면은 **로그인 · 회원가입 → 관리자로 로그인 → 홈 오른쪽 위 관리자 화면**에서 들어갑니다.

## 운영 관제

<p align="center">
  <img src="docs/images/admin.png" alt="잡다 관리자 파이프라인 관제 화면: KPI 카드와 4단계 데이터 파이프라인 통과율" width="860" />
</p>

<p align="center"><sub>파이프라인 관제. 단계별 처리량과 통과율, 중복 스킵, GPT 정제 비용, 차단 기록을 날짜별로 봅니다. 5초마다 갱신됩니다.</sub></p>

## 배포 구조와 보안

```mermaid
flowchart LR
    U[사용자 브라우저] --> W[Cloudflare Worker]
    W --> S[Next.js 정적 화면]
    W --> D[(D1<br/>계정 · 세션 · 대화)]
    W -->|Cloudflare Tunnel| A[FastAPI<br/>추천 · 관제 API]
    A --> J[Jev API]
    A --> G[OpenAI API]
    A --> P[(PostgreSQL + pgvector)]
    C[수집 스케줄러<br/>Docker] --> P
```

| 항목 | 처리 방식 |
| --- | --- |
| 원본 API 노출 | 운영 PC의 `127.0.0.1`에만 바인딩하고 Cloudflare Tunnel로만 연결합니다. 외부에서 직접 접근할 수 없습니다. |
| 관리자 API | Worker가 D1 세션으로 관리자 로그인을 확인한 뒤에만 서버 측 토큰을 붙여 호출합니다. 브라우저에는 토큰이 내려가지 않습니다. |
| 남용 방지 | 로그인 시도와 비회원 질문에 IP 단위 rate limit을 겁니다. 회원 질문 횟수는 D1에서 차감합니다. |
| 비용 통제 | 일일 LLM 예산을 넘으면 GPT 답변 없이 검색 결과만 보여 주는 간단 모드로 전환합니다. |
| 비밀 관리 | API 키, 관리자 비밀번호, 내부 토큰은 `.env`와 Wrangler secret에만 둡니다. 저장소에는 빈 값의 `.env.example`만 올립니다. |
| 로그 위생 | Jev와 OpenAI 오류는 예외 종류와 상태 코드만 남기고, 요청·응답 본문과 헤더는 남기지 않습니다. |

## 로컬에서 실행하기

Docker Desktop과 Node.js 22.12 이상이 필요합니다. 아래 예시는 **합성 공고**와 **fake LLM**으로 동작합니다. 실제 사이트에 접속하지 않고 API 키도 필요 없습니다.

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

http://localhost:3000 을 엽니다. 실제 모델을 쓰려면 `.env`에 아래 값을 채웁니다.

| 변수 | 예시 | 설명 |
| --- | --- | --- |
| `LLM_PROVIDER` | `openai` | `fake`면 키 없이 동작 |
| `OPENAI_API_KEY` / `OPENAI_MODEL` | `sk-…` / `gpt-4o` | 정제, 조건 추출, 답변 |
| `ROUTER` | `jev` | `llm`으로 두면 GPT만으로 라우팅 |
| `JEV_API_KEY` / `JEV_MODEL` | `…` / `jev-1.14.0` | 의도 라우팅 |
| `ROUTER_CONFIDENCE_THRESHOLD` | `0.7` | 이 값 미만이면 GPT 폴백 |
| `EMBEDDER` | `bge-m3` | `fake`면 모델 다운로드 없이 동작 |
| `DAILY_LLM_BUDGET_USD` | `2.0` | 넘으면 간단 모드 |

### 테스트

```powershell
cd backend; uv run pytest -m "not live"; uv run ruff check .; uv run mypy src
cd web; npm test; npm run lint; npm run build
```

DB 통합 테스트는 별도 PostgreSQL을 가리키는 `TEST_DATABASE_URL`이 있을 때 실행됩니다. Jev 라우터 테스트는 `httpx` 가짜 전송 계층으로 정상 응답, 저신뢰도, 타임아웃, 잘못된 분포를 모두 검증합니다.

## 자주 묻는 질문

**Q. 왜 GPT 하나로 다 하지 않고 Jev를 따로 쓰나요?**
의도 분류는 정해진 4개 선택지 중 하나를 고르는 일입니다. 선택 전용 모델이 더 빠르고(평균 205ms) 싸며, 확률 분포까지 돌려줘서 “확신이 없으면 GPT에 넘긴다”는 규칙을 숫자로 걸 수 있습니다. GPT는 이해와 생성이 필요한 곳에만 씁니다.

**Q. 시연 페이지에서 답변이 오지 않아요.**
화면과 로그인은 Cloudflare에서 항상 동작합니다. 추천 검색은 운영 PC의 Docker에서 실행되는 API와 DB를 거치므로, PC가 꺼져 있으면 응답하지 않을 수 있습니다.

**Q. 답변이 짧고 카드만 나와요.**
그날 LLM 비용이 일일 예산을 넘어 간단 모드로 전환된 상태입니다. 검색과 카드는 그대로 동작합니다.

**Q. 잡코리아 공고는 왜 적나요?**
잡코리아 일부 피드는 캡차로 막힙니다. 잡다는 차단을 우회하지 않고, 해당 피드를 건너뛴 뒤 관제 화면에 `captcha`로 기록합니다.

## 코드 둘러보기

| 관심사 | 시작 파일 |
| --- | --- |
| Jev 라우터와 폴백 | [`chat/router/jev.py`](backend/src/jobda/chat/router/jev.py) · [`chat/router/fallback.py`](backend/src/jobda/chat/router/fallback.py) |
| GPT 클라이언트 (구조화 출력, 스트리밍) | [`llm/openai_client.py`](backend/src/jobda/llm/openai_client.py) |
| 대화 흐름 | [`chat/service.py`](backend/src/jobda/chat/service.py) · [`chat/slots.py`](backend/src/jobda/chat/slots.py) |
| 하이브리드 검색 | [`search/hybrid.py`](backend/src/jobda/search/hybrid.py) |
| 파이프라인 | [`pipeline/cli.py`](backend/src/jobda/pipeline/cli.py) · [`pipeline/steps.py`](backend/src/jobda/pipeline/steps.py) |
| 사용자·운영 화면 | [`web/app/page.tsx`](web/app/page.tsx) · [`web/app/admin/page.tsx`](web/app/admin/page.tsx) |
| 인증과 저장 | [`cloudflare/worker.js`](cloudflare/worker.js) · [`cloudflare/migrations/`](cloudflare/migrations/) |

---

<sub>수치는 2026-12-04 운영 관제와 질문 로그 기준입니다. 저장소에는 개발용 합성 데이터와 수집 규칙만 들어 있습니다. 운영 계정, 사용자 대화, 수집한 원문은 배포 환경에서 따로 관리합니다. 채용 정보 출처는 사람인과 잡코리아입니다. Typesafe, OpenAI, BAAI, Cloudflare 로고는 각 사의 상표이며, 이 프로젝트가 사용하는 서비스를 표시하는 용도로만 썼습니다.</sub>
