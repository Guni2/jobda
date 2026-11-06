import type { ChatResponse } from "@/lib/types";
import { Target } from "./Icon";
import { JobCard } from "./JobCard";
import { SlotTags } from "./SlotTags";

export interface ChatMessage { id: string; role: "user" | "assistant"; content: string; response?: ChatResponse }
export function ChatView({ messages, loading }: { messages: ChatMessage[]; loading: boolean }) {
  return <div className="chat-thread" aria-live="polite">
    {messages.map(message => message.role === "user"
      ? <div key={message.id} className="user-message">{message.content}</div>
      : <div className="assistant-message" key={message.id}>
          <div className="assistant-avatar"><Target size={22}/></div>
          <div className="assistant-content">{message.response && <SlotTags slots={message.response.slots}/>}
            <p className="answer-text">{message.content}</p>
            <div className="job-list">{message.response?.jobs.map(job => <JobCard key={job.id} job={job} chatLogId={message.response?.chat_log_id}/>)}</div>
          </div>
        </div>)}
    {loading && <div role="status" className="loading-message"><span className="loading-dot"/>공고를 찾는 중…</div>}
  </div>;
}
