"use client";
import { useCallback, useEffect, useState } from "react";
import Markdown from "react-markdown";
import { useTypewriter } from "@/lib/useTypewriter";
import type { ChatResponse } from "@/lib/types";
import { LogoMark } from "./LogoMark";
import { JobCard } from "./JobCard";
import { SlotTags } from "./SlotTags";

export interface ChatMessage { id: string; role: "user" | "assistant"; content: string; response?: ChatResponse; streaming?: boolean }

const LOADING_STAGES = ["질문을 이해하는 중…", "조건에 맞는 공고를 찾는 중…", "추천 이유를 정리하는 중…"];
const CARD_STAGGER_MS = 135;
const CARD_ENTER_MS = 300;

function LoadingStatus() {
  const [stage, setStage] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => setStage(s => Math.min(s + 1, LOADING_STAGES.length - 1)), 1800);
    return () => clearInterval(timer);
  }, []);
  return <div role="status" className="loading-message">
    <span className="loading-spinner" aria-hidden="true"/>{LOADING_STAGES[stage]}
  </div>;
}

function TypedText({ text, animate, onComplete, as: Tag = "p", className }: {
  text: string; animate: boolean; onComplete?: () => void; as?: "p" | "span"; className?: string;
}) {
  const { visible, typing } = useTypewriter(animate ? text : "", 120);
  useEffect(() => {
    if (animate && !typing) onComplete?.();
  }, [animate, typing, onComplete]);
  return <Tag className={className}>{animate ? visible : text}</Tag>;
}

/** Order: cards → summary → one explanation per card → follow-up question. */
function Answer({ message, active, onFinished }: {
  message: ChatMessage; active: boolean; onFinished?: () => void;
}) {
  const jobs = message.response?.jobs ?? [];
  const followUp = message.response?.follow_up ?? "";
  // Older saved answers (no follow_up field) already list the reasons inside their text.
  const reasonJobs = message.response?.follow_up === undefined ? [] : jobs.filter(job => job.reason);
  const done = !message.streaming;
  const [cardsIn, setCardsIn] = useState(false);
  const { visible, typing, reduced } = useTypewriter(active && done && cardsIn ? message.content : "");
  const animate = active && !reduced;
  useEffect(() => {
    if (!animate || !done) return;
    const timer = setTimeout(() => setCardsIn(true), jobs.length ? CARD_ENTER_MS + (jobs.length - 1) * CARD_STAGGER_MS : 0);
    return () => clearTimeout(timer);
  }, [animate, done, jobs.length]);
  const showSummary = !animate || cardsIn;
  const summaryDone = !animate || (cardsIn && !typing);
  const [reasonsShown, setReasonsShown] = useState(0);
  const nextReason = useCallback(() => setReasonsShown(n => n + 1), []);
  const reasonsDone = !animate || reasonsShown >= reasonJobs.length;
  useEffect(() => {
    if (active && done && summaryDone && reasonsDone && (!animate || !followUp)) onFinished?.();
  }, [active, done, summaryDone, reasonsDone, animate, followUp, onFinished]);
  return <div className="assistant-message">
    <div className="assistant-avatar"><LogoMark size={22} alt="잡다"/></div>
    <div className="assistant-content">{message.response && <SlotTags slots={message.response.slots}/>}
      {active && !done ? <LoadingStatus/> : <>
        {jobs.length > 0 && <div className={"job-list" + (animate ? " revealing-cards" : "")}>
          {jobs.map((job, index) => <div key={job.id} style={animate ? {animationDelay: `${index * CARD_STAGGER_MS}ms`} : undefined}>
            <JobCard job={job} chatLogId={message.response?.chat_log_id}/>
          </div>)}
        </div>}
        {showSummary && <div className={"answer-text" + (animate && typing ? " is-streaming" : "")}><Markdown>{animate ? visible : message.content}</Markdown></div>}
        {summaryDone && reasonJobs.length > 0 && <ul className="job-reasons">
          {reasonJobs.slice(0, animate ? reasonsShown + 1 : reasonJobs.length).map((job, index) => <li key={job.id}>
            <strong>{job.company}</strong><small>{job.title}</small>
            <TypedText as="span" text={job.reason} animate={animate && index === reasonsShown} onComplete={nextReason}/>
          </li>)}
        </ul>}
        {summaryDone && reasonsDone && followUp && <TypedText className="answer-paragraph" text={followUp} animate={animate} onComplete={onFinished}/>}
      </>}
    </div>
  </div>;
}

export function ChatView({ messages, loading, activeAnswerId, onFinished }: {
  messages: ChatMessage[]; loading: boolean; activeAnswerId?: string | null; onFinished?: () => void;
}) {
  return <div className="chat-thread" aria-live="polite">
    {messages.map(message => message.role === "user"
      ? <div key={message.id} className="user-message">{message.content}</div>
      : <Answer key={message.id} message={message} active={message.id === activeAnswerId} onFinished={onFinished}/>)}
    {loading && messages.at(-1)?.role !== "assistant" && <LoadingStatus/>}
  </div>;
}
