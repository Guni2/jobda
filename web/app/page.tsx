"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { ApiError, postChatStream } from "@/lib/api";
import { seenJobIds } from "@/lib/chat";
import { AccountForm } from "@/components/user/AccountForm";
import { getSessionId } from "@/lib/session";
import { useStored } from "@/lib/storage";
import type { JobCard as Job, SlotsView } from "@/lib/types";
import { ChatView, type ChatMessage } from "@/components/user/ChatView";
import { Composer } from "@/components/user/Composer";
import { HomeView } from "@/components/user/HomeView";
import { Icon } from "@/components/user/Icon";
import { LogoMark } from "@/components/user/LogoMark";
import { Sidebar } from "@/components/user/Sidebar";
import { account, accountChanged, type Member } from "@/lib/account";

function recordGuest(action: "visit" | "attempt") {
  void fetch("/api/guest/activity?action=" + action, {
    method: "POST", keepalive: true, headers: {"X-Guest-Browser": getSessionId()}
  }).catch(() => {});
}

interface Conversation { id: string; title: string; messages: ChatMessage[]; slots: SlotsView | null; revision?: number }
const EMPTY_SAVED: Job[] = [];
export default function Page() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [slots, setSlots] = useState<SlotsView | null>(null);
  const [loading, setLoading] = useState(false);
  const [mobileMenu, setMobileMenu] = useState(false);
  const [member, setMember] = useState<Member | null>(null);
  const [ready, setReady] = useState(false);
  const [admin, setAdmin] = useState(false);
  useEffect(() => {
    let active = true;
    const refresh = () => {
      void account<{active:boolean}>("admin-session").then(session => {
        if (active) setAdmin(session.active);
      }).catch(() => { if (active) setAdmin(false); });
    };
    refresh();
    window.addEventListener("pageshow", refresh);
    window.addEventListener("focus", refresh);
    return () => { active = false; window.removeEventListener("pageshow", refresh); window.removeEventListener("focus", refresh); };
  }, []);
  const [memberChats, setMemberChats] = useState<Conversation[]>([]);
  const [accountError, setAccountError] = useState("");
  useEffect(() => {
    let active = true;
    async function init() {
      try {
        const user = await account<Member | null>("me");
        const history = user ? await account<Conversation[]>("chats") : [];
        if (active) {if (!user) recordGuest("visit"); setMember(user); setMemberChats(history); setReady(true);}
      } catch { if (active) {
        if (process.env.NODE_ENV === "development") setReady(true);
        else setAccountError("계정을 확인하지 못했습니다. 새로고침해 주세요.");
      }}
    }
    void init();
    const changed = (e: StorageEvent) => { if (e.key === "jobda.auth-change") location.reload(); };
    window.addEventListener("storage", changed);
    return () => {active = false; window.removeEventListener("storage", changed);};
  }, []);
  async function logout() {
    try {await account("logout", "POST"); accountChanged();}
    catch {setAccountError("로그아웃하지 못했습니다. 다시 시도해 주세요.");}
  }
  const [saved] = useStored<Job[]>("jobda.saved", EMPTY_SAVED);
  const conversationId = useRef<string | null>(null);
  const quotaDialog = useRef<HTMLDialogElement>(null);
  const loginDialog = useRef<HTMLDialogElement>(null);
  const [guestAnswered, setGuestAnswered] = useState(false);
  const [activeAnswerId, setActiveAnswerId] = useState<string | null>(null);
  const finishAnswer = useCallback(() => setActiveAnswerId(null), []);
  useEffect(() => {
    if (guestAnswered && !member && !activeAnswerId) loginDialog.current?.showModal();
  }, [guestAnswered, member, activeAnswerId]);
  const busy = useRef(false);
  const main = useRef<HTMLElement>(null);
  const follow = useRef(true);
  const hasMessages = messages.length > 0;
  useEffect(() => {
    const thread = main.current?.querySelector(".chat-thread");
    if (!thread || !hasMessages) return;
    let previousY = window.scrollY;
    function onScroll() {
      const y = window.scrollY;
      if (y < previousY) follow.current = false;
      else if (y + window.innerHeight >= document.documentElement.scrollHeight - 8) follow.current = true;
      previousY = y;
    }
    const observer = new ResizeObserver(() => {
      if (follow.current) window.scrollTo({top: document.documentElement.scrollHeight, behavior: "instant"});
    });
    observer.observe(thread);
    window.addEventListener("scroll", onScroll, {passive: true});
    return () => { observer.disconnect(); window.removeEventListener("scroll", onScroll); };
  }, [hasMessages]);

  // A shared link like /?q=서울 백엔드 공고 asks that question once the account check is done.
  const linkedQuestion = useRef(false);
  useEffect(() => {
    if (!ready || linkedQuestion.current) return;
    linkedQuestion.current = true;
    const question = new URLSearchParams(location.search).get("q")?.trim().slice(0, 300);
    if (!question) return;
    history.replaceState(null, "", location.pathname);
    void send(question);
    // eslint-disable-next-line react-hooks/exhaustive-deps -- runs once, when the account check finishes
  }, [ready]);

  async function send(message: string) {
    if (busy.current || !ready || !message.trim()) return;
    finishAnswer();
    if (!member) {
      recordGuest("attempt");
      if (guestAnswered) { loginDialog.current?.showModal(); return; }
    }
    busy.current = true;
    follow.current = true;
    setLoading(true);
    const id = conversationId.current ?? crypto.randomUUID();
    conversationId.current = id;
    const next: ChatMessage[] = [...messages, {id: crypto.randomUUID(), role: "user", content: message}];
    setMessages(next);
    let finalMessages: ChatMessage[];
    let nextSlots = slots;
    const answerId = crypto.randomUUID();
    setActiveAnswerId(answerId);
    let streamed = "";
    try {
      const response = await postChatStream({session_id: id, message,
        history: messages.slice(-20).map(m => ({role: m.role, content: [m.content, m.response?.follow_up].filter(Boolean).join("\n\n")})), slots,
        seen_job_ids: seenJobIds(messages)}, piece => {
        streamed += piece;
        setMessages([...next, {id: answerId, role: "assistant", content: streamed, streaming: true}]);
      }, member ? undefined : getSessionId());
      nextSlots = response.slots;
      setSlots(response.slots);
      finalMessages = [...next, {id: answerId, role: "assistant", content: response.answer, response}];
      if (!member) setGuestAnswered(true);
    } catch (e) {
      finishAnswer();
      if (e instanceof ApiError && (e.status === 402 || e.status === 401)) {
        setMessages(messages);
        busy.current = false;
        setLoading(false);
        if (e.status === 402) quotaDialog.current?.showModal();
        else { setGuestAnswered(true); loginDialog.current?.showModal(); }
        return;
      }
      finalMessages = [...next, {id: answerId, role: "assistant", content: e instanceof Error ? e.message : "연결을 확인하고 다시 시도해 주세요."}];
    }
    setMessages(finalMessages);
    const chat: Conversation = {id, title: next[0].content.slice(0, 20), messages: finalMessages, slots: nextSlots};
    try {
      if (!member) return;
      const result = await account<{revision:number}>("chats","PUT",{owner:member.id,revision:memberChats.find(c=>c.id===id)?.revision ?? 0,chat});
      chat.revision = result.revision;
      setMemberChats(prev => [chat,...prev.filter(c=>c.id!==id)].slice(0,20));
      setAccountError("");
    } catch(e) {setAccountError(e instanceof Error ? e.message : "대화를 저장하지 못했습니다.");}
    finally {busy.current=false; setLoading(false);}
  }
  function newChat() {
    if (busy.current) return;
    finishAnswer();
    conversationId.current = null; setMessages([]); setSlots(null);
  }
  function restore(id: string) {
    if (busy.current) return;
    const chat = memberChats.find(c => c.id === id);
    if (chat) { finishAnswer(); follow.current = true; conversationId.current = id; setMessages(chat.messages); setSlots(chat.slots); }
  }
  return <div className="user-app">
    <dialog ref={loginDialog} className="guest-login-dialog" aria-labelledby="account-title">
      <form method="dialog"><button className="guest-login-close" aria-label="닫기">×</button></form>
      <AccountForm description="이어서 질문하려면 로그인해 주세요." onSuccess={async user => {
        const history = await account<Conversation[]>("chats");
        setMemberChats(history);
        setMember(user);
        loginDialog.current?.close();
        try { localStorage.setItem("jobda.auth-change", crypto.randomUUID()); } catch { /* Session cookie is active. */ }
      }}/>
    </dialog>
    <dialog ref={quotaDialog} className="quota-dialog" aria-labelledby="quota-title">
      <h2 id="quota-title">무료 질문 5개를 모두 사용했어요</h2>
      <p>계속 질문하려면 구독이 필요해요.</p>
      <dl><div><dt>월간 정기권</dt><dd>월 1,000원</dd></div>
      <div><dt>연간 정기권</dt><dd>연 10,000원</dd></div></dl>
      <p>연간 정기권은 월간 정기권 12개월보다 <strong>2,000원 저렴해요.</strong></p>
      <form method="dialog"><button>닫기</button></form>
    </dialog>
    <Sidebar username={member?.username} onLogout={logout} conversations={memberChats} onNew={newChat} onRestore={restore} slots={slots} saved={saved} open={mobileMenu} onClose={() => setMobileMenu(false)}/>
    <main className="user-main" ref={main}>
      <header className="user-header">
        <button className="mobile-menu" aria-label="메뉴 열기" onClick={() => setMobileMenu(true)}><Icon name="menu"/></button>
        <span className="mobile-brand"><LogoMark size={22} alt=""/>잡다</span>
        {admin && <div className="header-actions">
          <a href="/admin">관리자 화면</a>
          <form method="post" action="/admin/logout"><button type="submit">관리자 로그아웃</button></form>
        </div>}
      </header>
      {accountError && <p role="alert" className="admin-error">{accountError}</p>}
      {!ready ? <p role="status">계정을 확인하는 중…</p> : messages.length === 0 ? <HomeView onSend={send}/> : <><ChatView messages={messages} loading={loading} activeAnswerId={activeAnswerId} onFinished={finishAnswer}/><div className="chat-composer"><Composer onSend={send} loading={loading} slots={slots}/><p>채용 조건과 마감일은 원문 공고에서 한 번 더 확인해 주세요.</p></div></>}
      {messages.length === 0 && <footer className="home-footer">작은 대화가, 새로운 시작이 되도록.</footer>}
    </main>
  </div>;
}

