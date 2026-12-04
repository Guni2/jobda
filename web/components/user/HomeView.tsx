"use client";
import { useEffect, useState } from "react";
import { getPopular } from "@/lib/api";
import { dDayLabel } from "@/lib/format";
import type { PopularJob } from "@/lib/types";
import questions from "@/lib/recommended-questions.json";
import { Composer } from "./Composer";
import { Icon, Target } from "./Icon";

export function HomeView({ onSend }: { onSend: (message: string) => void }) {
  const [popular, setPopular] = useState<PopularJob[]>([]);
  useEffect(() => { let active = true; getPopular().then(jobs => { if (active) setPopular(jobs); }).catch(() => {}); return () => {active = false;}; }, []);
  return <div className="home-view">
    <div className="home-mark"><Target size={42}/></div>
    <div className="eyebrow">나의 다음 커리어, 잡다</div>
    <h1>어떤 일자리를 찾고 계세요?</h1>
    <p className="home-description">원하는 조건을 이야기하면, 나에게 맞는 공고를 함께 찾아드려요.</p>
    <Composer onSend={onSend}/>
    <h2 className="suggested-heading">추천 질문</h2><div className="example-questions">{questions.map(text => <button key={text} onClick={() => onSend(text)}>{text}<span>↗</span></button>)}</div>
    {popular.length > 0 && <section className="popular-section"><div className="section-heading"><h2>이번 주 많이 찾은 공고</h2><span>최근 7일</span></div>
      <div className="popular-grid">{popular.map(job => <button className="popular-card" key={job.id} onClick={() => onSend(job.title + " 공고 추천해줘")}>
        <div>{job.company}<span>{dDayLabel(job.deadline, new Date())}</span></div><h3>{job.title}</h3><p><Icon name="pin" size={13}/>{job.location || "지역 미기재"}</p>
      </button>)}</div>
    </section>}
  </div>;
}
