import type { ChatRequest, ChatResponse, EventIn, Failure, Overview, PatternView, PopularJob, Reactions, SiteIn, SiteView } from "./types";
export const API_BASE = process.env.NEXT_PUBLIC_API_BASE ?? "http://localhost:8000";

export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); this.name = "ApiError"; }
}
async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
  let response: Response;
  try {
    response = await fetch(API_BASE + path, { ...init, headers: { "Content-Type": "application/json", ...init.headers } });
  } catch {
    throw new ApiError(0, "서버에 연결할 수 없어요. 백엔드가 실행 중인지 확인해 주세요.");
  }
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(response.status, typeof body?.detail === "string" ? body.detail : "요청을 처리하지 못했어요.");
  }
  return response.status === 204 ? undefined as T : response.json() as Promise<T>;
}
export const postChat = (req: ChatRequest) => request<ChatResponse>("/api/chat", { method: "POST", body: JSON.stringify(req) });
export const getPopular = () => request<PopularJob[]>("/api/jobs/popular?days=7&limit=3");
export async function postEvent(event: EventIn): Promise<void> {
  try { await request<void>("/api/events", { method: "POST", body: JSON.stringify(event) }); } catch { /* Feedback must not interrupt the conversation. */ }
}
const adminRequest = <T>(path: string, init: RequestInit = {}) => request<T>("/api/admin" + path, {
  ...init, headers: { "X-Admin-Token": process.env.NEXT_PUBLIC_ADMIN_TOKEN ?? "", ...init.headers },
});
export const admin = {
  getOverview: (date?: string) => adminRequest<Overview>("/overview" + (date ? "?date=" + encodeURIComponent(date) : "")),
  getReactions: (days: number) => adminRequest<Reactions>("/reactions?days=" + days),
  getFailures: (step: string, date?: string) => adminRequest<Failure[]>("/failures?step=" + encodeURIComponent(step) + (date ? "&date=" + encodeURIComponent(date) : "")),
  retry: (rawId: number) => adminRequest<{status: string}>(`/failures/${rawId}/retry`, { method: "POST" }),
  runNow: () => adminRequest<{status: string}>("/pipeline/run", { method: "POST" }),
  getSites: () => adminRequest<SiteView[]>("/sites"),
  saveSite: (site: SiteIn & { id?: number }) => {
    const { id, ...body } = site;
    return adminRequest<SiteView>("/sites" + (id ? "/" + id : ""), { method: id ? "PUT" : "POST", body: JSON.stringify(body) });
  },
  getPatterns: (siteId: number) => adminRequest<PatternView[]>(`/sites/${siteId}/patterns`),
};

/** POST /api/chat/stream: calls onDelta for each answer piece, resolves with the final response. */
export async function postChatStream(req: ChatRequest, onDelta: (text: string) => void): Promise<ChatResponse> {
  let response: Response;
  try {
    response = await fetch(API_BASE + "/api/chat/stream", {
      method: "POST", headers: { "Content-Type": "application/json", Accept: "text/event-stream" }, body: JSON.stringify(req),
    });
  } catch {
    throw new ApiError(0, "서버에 연결할 수 없어요. 백엔드가 실행 중인지 확인해 주세요.");
  }
  if (!response.ok || !response.body) {
    const body = await response.json().catch(() => null);
    throw new ApiError(response.status, typeof body?.detail === "string" ? body.detail : "요청을 처리하지 못했어요.");
  }
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let done: ChatResponse | null = null;
  const handle = (block: string) => {
    let event = "message";
    const data: string[] = [];
    for (const line of block.split("\n")) {
      if (line.startsWith("event:")) event = line.slice(6).trim();
      else if (line.startsWith("data:")) data.push(line.slice(5).trimStart());
    }
    if (!data.length) return;
    const payload = JSON.parse(data.join("\n"));
    if (event === "delta") onDelta(payload.text);
    else if (event === "done") done = payload as ChatResponse;
    else if (event === "error") throw new ApiError(503, payload.detail ?? "답변을 준비하지 못했어요.");
  };
  for (;;) {
    const { value, done: finished } = await reader.read();
    buffer += decoder.decode(value, { stream: !finished }).replace(/\r\n/g, "\n");
    let cut: number;
    while ((cut = buffer.indexOf("\n\n")) >= 0) {
      handle(buffer.slice(0, cut));
      buffer = buffer.slice(cut + 2);
    }
    if (finished) break;
  }
  if (buffer.trim()) handle(buffer);
  if (!done) throw new ApiError(503, "답변을 끝까지 받지 못했어요. 다시 시도해 주세요.");
  return done;
}
