"use client";
import Link from "next/link";
import { useState } from "react";
import type { JobCard as Job, SlotsView } from "@/lib/types";
import { Icon } from "./Icon";
import { LogoMark } from "./LogoMark";
import { SlotTags } from "./SlotTags";

export interface ConversationSummary { id: string; title: string }
export function Sidebar({ conversations, onNew, onRestore, slots, saved, open, onClose, username, onLogout }: {
  username?: string; onLogout?: () => void;
  conversations: ConversationSummary[]; onNew: () => void; onRestore: (id: string) => void; slots: SlotsView | null;
  saved: Job[]; open: boolean; onClose: () => void;
}) {
  const [panel, setPanel] = useState<"saved" | "slots" | null>(null);
  return <>
    {open && <button className="sidebar-overlay" aria-label="메뉴 닫기" onClick={onClose}/>}
    <aside className={`sidebar ${open ? "is-open" : ""}`}>
      <Link className="brand" href="/"><LogoMark size={28} alt=""/><span>잡다</span></Link>
      <button className="new-chat" onClick={() => {onNew(); onClose();}}><Icon name="plus"/>새 대화</button>
      <nav className="sidebar-nav" aria-label="내 메뉴">
        <button onClick={() => setPanel(panel === "saved" ? null : "saved")}><Icon name="bookmark"/>저장한 공고<span>{saved.length}</span></button>
        <button onClick={() => setPanel(panel === "slots" ? null : "slots")}><Icon name="briefcase"/>내 조건</button>
      </nav>
      {panel === "slots" && <div className="sidebar-panel"><SlotTags slots={slots}/>{!slots && <p>대화를 시작하면 조건이 표시돼요.</p>}</div>}
      {panel === "saved" && <div className="sidebar-panel"><h2>저장한 공고</h2>{saved.length ? saved.map(j => <a href={j.source_url} target="_blank" rel="noopener" key={j.id}>{j.company}<strong>{j.title}</strong></a>) : <p>마음에 드는 공고를 저장해 보세요.</p>}</div>}
      <h2 className="recent-label">최근 대화</h2>
      <div className="recent-chats">
        {username && conversations.length > 0 ? conversations.map(c =>
          <button key={c.id} onClick={() => {onRestore(c.id); onClose();}}>
            <Icon name="message" size={18}/><span>{c.title}</span>
          </button>
        ) : <div className="recent-empty">
          <Icon name="message"/>
          <p>{username ? "아직 대화가 없어요. 첫 질문을 보내 보세요." : "로그인하면 대화가 저장돼요"}</p>
          {!username && <Link href="/account">로그인</Link>}
        </div>}
      </div>
      <div className="sidebar-bottom"><div className="guest-avatar">{username?.[0]?.toUpperCase() ?? "G"}</div><div><strong>{username ?? "게스트"}</strong>{username ? <button onClick={onLogout}>로그아웃</button> : <a href="/account">로그인 · 회원가입</a>}</div></div>
    </aside>
  </>;
}

