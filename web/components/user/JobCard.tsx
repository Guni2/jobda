"use client";
import { useEffect, useRef, useState } from "react";
import { postEvent } from "@/lib/api";
import { getSessionId } from "@/lib/session";
import { useStored } from "@/lib/storage";
import { dDayLabel } from "@/lib/format";
import type { EventType, JobCard as Job } from "@/lib/types";
import { Icon } from "./Icon";

const EMPTY: Job[] = [];
export function JobCard({ job, chatLogId }: { job: Job; chatLogId?: number }) {
  const impression = useRef("");
  const [saved, setSaved] = useStored<Job[]>("jobda.saved", EMPTY);
  const [feedback, setFeedback] = useState<"up" | "down" | null>(null);
  const isSaved = saved.some(j => j.id === job.id);
  const label = dDayLabel(job.deadline, new Date());
  function event(type: EventType) {
    void postEvent({session_id: getSessionId(), type, job_id: job.id, chat_log_id: chatLogId});
  }
  useEffect(() => {
    const key = `${job.id}:${chatLogId}`;
    if (impression.current !== key) {
      impression.current = key;
      void postEvent({session_id: getSessionId(), type: "impression", job_id: job.id, chat_log_id: chatLogId});
    }
  }, [job.id, chatLogId]);
  function toggleSaved() {
    setSaved(isSaved ? saved.filter(j => j.id !== job.id) : [...saved, job]);
    event(isSaved ? "unsave" : "save");
  }
  return <article className="job-card">
    <div className="job-card-top"><div className="company-mark">{job.company.slice(0, 1)}</div>
      <div className="job-company">{job.company}</div><span className={`deadline ${job.d_day !== null && job.d_day >= 0 && job.d_day <= 7 ? "urgent" : ""}`}>{label}</span></div>
    <h3>{job.title}</h3>
    <div className="job-meta"><span><Icon name="pin" size={14}/>{job.location || "지역 정보 없음"}</span><span><Icon name="briefcase" size={14}/>{job.career_label}</span>{job.employment_type && <span>{job.employment_type}</span>}</div>
    <div className="skill-tags">{job.skills.map(skill => <span className={job.matched_skills.includes(skill) ? "matched" : ""} key={skill}>{skill}</span>)}</div>
    {job.reason && <p className="job-reason"><Icon name="sparkle" size={14}/>{job.reason}</p>}
    {(job.body_status === "image_blocked" || job.body_status === "empty") && <p className="job-reason">본문이 이미지로만 제공돼요 — 원문에서 확인해 주세요</p>}
    <div className="job-footer"><a className="source-link" href={job.source_url} target="_blank" rel="noopener" onClick={() => event("click_source")}>{job.body_status === "api" ? "사람인 원문 보기" : "원문 보기"} <Icon name="external" size={13}/></a>
      <div className="job-actions">
        <button aria-label="추천 좋아요" aria-pressed={feedback === "up"} onClick={() => {setFeedback("up"); event("feedback_up");}}><Icon name="up" size={16}/></button>
        <button aria-label="추천 아쉬워요" aria-pressed={feedback === "down"} onClick={() => {setFeedback("down"); event("feedback_down");}}><Icon name="down" size={16}/></button>
        <span className="action-divider"/>
        <button aria-label={isSaved ? "저장 취소" : "공고 저장"} aria-pressed={isSaved} onClick={toggleSaved}><Icon name={isSaved ? "check" : "bookmark"} size={16}/></button>
      </div>
    </div>
  </article>;
}
