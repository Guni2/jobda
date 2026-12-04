"use client";
import { useEffect, useState } from "react";
import Image from "next/image";
import { getPopular } from "@/lib/api";
import { dDayLabel } from "@/lib/format";
import type { PopularJob, RecommendedQuestions } from "@/lib/types";
import recommendations from "@/lib/recommended-questions.json";
import { Composer } from "./Composer";
import { Icon } from "./Icon";
import { LogoMark } from "./LogoMark";

const { topics, audiences, help }: RecommendedQuestions = recommendations;

export function HomeView({ onSend }: { onSend: (message: string) => void }) {
  const [popular, setPopular] = useState<PopularJob[]>([]);
  const [audience, setAudience] = useState<RecommendedQuestions["audiences"][number] | null>(null);
  const [topic, setTopic] = useState(topics[0]);
  const questions = topic.id === "help" ? help : audience?.questions[topic.id] ?? [];
  useEffect(() => { let active = true; getPopular().then(jobs => { if (active) setPopular(jobs); }).catch(() => {}); return () => {active = false;}; }, []);
  return <div className="home-view">
    <header className="home-hero">
      <div className="home-mark"><LogoMark size={48} alt="잡다"/></div>
      <div className="eyebrow">나의 다음 커리어, 잡다</div>
      <h1>어떤 일자리를 찾고 계세요?</h1>
      <p className="home-description">원하는 조건을 이야기하면, 나에게 맞는 공고를 함께 찾아드려요.</p>
    </header>
    <Composer onSend={onSend}/>
    <section className="recommendations" aria-labelledby="recommended-title">
      <h2 id="recommended-title">추천 질문</h2>
      <p>{audience ? <>대상별 <strong>자주 하는 질문</strong>을 참고하세요</> : <>대상을 고르면 <strong>예시 질문</strong>이 펼쳐져요</>}</p>
      <div className="audience-tabs" role="group" aria-label="질문 대상">
        {audiences.map(item => <button key={item.id} aria-pressed={item === audience}
          aria-expanded={item === audience} aria-controls="question-panel" onClick={() => {
            if (!audience) setTopic(topics[0]);
            setAudience(item === audience ? null : item);
          }}>
          <Image src={item.image} alt="" width={32} height={32} unoptimized/>{item.label}
        </button>)}
      </div>
      <div id="question-panel" className="question-panel" hidden={!audience}>
        <nav className="topic-menu" aria-label="질문 분야">
          {topics.map(item => <button key={item.id} aria-pressed={item.id === topic.id} onClick={() => setTopic(item)}>
            <Image src={item.icon} alt="" width={30} height={30} unoptimized/>{item.label}
          </button>)}
        </nav>
        <div className="topic-questions">
          <header><Image src={topic.icon} alt="" width={36} height={36} unoptimized/>
            <div><h3>{topic.label}</h3><p>{topic.description}</p></div>
          </header>
          {questions.map(text => <button key={text} onClick={() => onSend(text)}>
            {text}<span aria-hidden="true">›</span>
          </button>)}
        </div>
      </div>
    </section>
    {popular.length > 0 && <section className="popular-section"><div className="section-heading"><h2>이번 주 많이 찾은 공고</h2><span>최근 7일</span></div>
      <div className="popular-grid">{popular.map(job => <button className="popular-card" key={job.id} onClick={() => onSend(job.title + " 공고 추천해줘")}>
        <div>{job.company}<span>{dDayLabel(job.deadline, new Date())}</span></div><h3>{job.title}</h3><p><Icon name="pin" size={13}/>{job.location || "지역 미기재"}</p>
      </button>)}</div>
    </section>}
  </div>;
}
