"use client";
import { useEffect, useRef, useState } from "react";
import { postChatStream } from "@/lib/api";
import { seenJobIds } from "@/lib/chat";
import { getSessionId } from "@/lib/session";
import { useStored } from "@/lib/storage";
import type { JobCard as Job, SlotsView } from "@/lib/types";
import { ChatView, type ChatMessage } from "@/components/user/ChatView";
import { Composer } from "@/components/user/Composer";
import { HomeView } from "@/components/user/HomeView";
import { Icon } from "@/components/user/Icon";
import { Sidebar } from "@/components/user/Sidebar";

interface Conversation { id: string; title: string; messages: ChatMessage[]; slots: SlotsView | null }
const EMPTY_CHATS: Conversation[] = [];
const EMPTY_SAVED: Job[] = [];
export default function Page() {
  const [messages, setMessages] = useState<ChatMessage[]>([]);
  const [slots, setSlots] = useState<SlotsView | null>(null);
  const [loading, setLoading] = useState(false);
  const [mobileMenu, setMobileMenu] = useState(false);
  const [chats, saveChats] = useStored<Conversation[]>("jobda.chats", EMPTY_CHATS);
  const [saved] = useStored<Job[]>("jobda.saved", EMPTY_SAVED);
  const conversationId = useRef<string | null>(null);
  const busy = useRef(false);
  const bottom = useRef<HTMLDivElement>(null);
  useEffect(() => { bottom.current?.scrollIntoView({behavior: "smooth"}); }, [messages, loading]);

  async function send(message: string) {
    if (busy.current || !message.trim()) return;
    busy.current = true;
    setLoading(true);
    const id = conversationId.current ?? crypto.randomUUID();
    conversationId.current = id;
    const next: ChatMessage[] = [...messages, {id: crypto.randomUUID(), role: "user", content: message}];
    setMessages(next);
    let finalMessages: ChatMessage[];
    let nextSlots = slots;
    const answerId = crypto.randomUUID();
    let streamed = "";
    try {
      const response = await postChatStream({session_id: getSessionId(), message,
        history: messages.slice(-20).map(m => ({role: m.role, content: m.content})), slots,
        seen_job_ids: seenJobIds(messages)}, piece => {
        streamed += piece;
        setMessages([...next, {id: answerId, role: "assistant", content: streamed, streaming: true}]);
      });
      nextSlots = response.slots;
      setSlots(response.slots);
      finalMessages = [...next, {id: answerId, role: "assistant", content: response.answer, response}];
    } catch (e) {
      finalMessages = [...next, {id: answerId, role: "assistant", content: e instanceof Error ? e.message : "연결을 확인하고 다시 시도해 주세요."}];
    } finally { busy.current = false; setLoading(false); }
    setMessages(finalMessages);
    saveChats([{id, title: next[0].content.slice(0, 20), messages: finalMessages, slots: nextSlots},
      ...chats.filter(c => c.id !== id)].slice(0, 20));
  }
  function newChat() {
    if (busy.current) return;
    conversationId.current = null; setMessages([]); setSlots(null);
  }
  function restore(id: string) {
    if (busy.current) return;
    const chat = chats.find(c => c.id === id);
    if (chat) { conversationId.current = id; setMessages(chat.messages); setSlots(chat.slots); }
  }
  return <div className="user-app">
    <Sidebar conversations={chats} onNew={newChat} onRestore={restore} slots={slots} saved={saved} open={mobileMenu} onClose={() => setMobileMenu(false)}/>
    <main className="user-main">
      <header className="user-header"><button className="mobile-menu" aria-label="메뉴 열기" onClick={() => setMobileMenu(true)}><Icon name="menu"/></button><span>나에게 맞는 일을, 잡다.</span><div><span className="status-dot"/>채용공고 추천</div></header>
      {messages.length === 0 ? <HomeView onSend={send}/> : <><ChatView messages={messages} loading={loading}/><div ref={bottom}/><div className="chat-composer"><Composer onSend={send} loading={loading} slots={slots}/><p>채용 조건과 마감일은 원문 공고에서 한 번 더 확인해 주세요.</p></div></>}
      {messages.length === 0 && <footer className="home-footer">작은 대화가, 새로운 시작이 되도록.</footer>}
    </main>
  </div>;
}
