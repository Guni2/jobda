import type { ChatMessage } from "@/components/user/ChatView";

/** Ids of every posting card already shown in this conversation, oldest first. */
export function seenJobIds(messages: ChatMessage[]): number[] {
  const ids = messages.flatMap(m => m.response?.jobs.map(job => job.id) ?? []);
  return [...new Set(ids)].slice(-200);
}
