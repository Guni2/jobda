"use client";
import { useState } from "react";
import type { SlotsView } from "@/lib/types";
import { Icon } from "./Icon";

export function Composer({ onSend, loading=false, slots=null }: {
  onSend: (message: string) => void; loading?: boolean; slots?: SlotsView | null;
}) {
  const [draft, setDraft] = useState("");
  function send() {
    if (!draft.trim() || loading) return;
    onSend(draft.trim());
    setDraft("");
  }
  return <div className="composer">
    <textarea aria-label="찾고 싶은 일자리" placeholder="찾고 싶은 일자리를 편하게 이야기해 주세요" maxLength={1000}
      value={draft} onChange={e => setDraft(e.target.value)} rows={2} disabled={loading}
      onKeyDown={e => { if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) { e.preventDefault(); send(); } }}/>
    <div className="composer-bottom"><div className="composer-tools">
      <button className="attach-button" disabled title="준비 중" aria-label="이력서 첨부 준비 중"><Icon name="plus"/></button>
      <button className="condition-button" onClick={() => setDraft((slots?.location ?? "서울") + "에서 ")}><Icon name="pin" size={14}/>{slots?.location ?? "지역"}</button>
      <button className="condition-button" onClick={() => setDraft(slots?.career_years ? `경력 ${slots.career_years}년 ` : "신입 ")}><Icon name="briefcase" size={14}/>{slots?.career_years === 0 ? "신입" : slots?.career_years ? `경력 ${slots.career_years}년` : "경력"}</button>
    </div><button className="send-button" aria-label="메시지 보내기" disabled={!draft.trim() || loading} onClick={send}><Icon name="arrow" size={19}/></button></div>
  </div>;
}
