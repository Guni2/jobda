import { render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { postChatStream } from "@/lib/api";
import { ChatView } from "@/components/user/ChatView";
import { response } from "./fixtures";

afterEach(() => vi.restoreAllMocks());

function sseBody(chunks: string[]) {
  const enc = new TextEncoder();
  return new ReadableStream<Uint8Array>({
    start(controller) { chunks.forEach(c => controller.enqueue(enc.encode(c))); controller.close(); },
  });
}

test("postChatStream forwards deltas and resolves with the done payload", async () => {
  const done = { ...response, answer: "안녕하세요" };
  // Event boundaries deliberately split across network chunks.
  vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(sseBody([
    'event: delta\ndata: {"text":"안녕"}\n\nevent: del',
    'ta\ndata: {"text":"하세요"}\n\n',
    "event: done\ndata: " + JSON.stringify(done) + "\n\n",
  ]), { status: 200, headers: { "Content-Type": "text/event-stream" } }));
  const pieces: string[] = [];
  const result = await postChatStream({ session_id: "s", message: "m", history: [], slots: null }, t => pieces.push(t));
  expect(pieces).toEqual(["안녕", "하세요"]);
  expect(result.answer).toBe("안녕하세요");
});

test("postChatStream rejects with the server's error detail", async () => {
  vi.spyOn(globalThis, "fetch").mockResolvedValue(new Response(sseBody([
    'event: error\ndata: {"detail":"답변을 준비하지 못했어요."}\n\n',
  ]), { status: 200 }));
  await expect(postChatStream({ session_id: "s", message: "m", history: [], slots: null }, () => {}))
    .rejects.toThrow("답변을 준비하지 못했어요.");
});

test("assistant answers render markdown", () => {
  render(<ChatView messages={[
    { id: "2", role: "assistant", content: "**3건**을 찾았어요.\n\n- **위쉬정보기술** — Java" },
  ]} loading={false} />);
  expect(screen.getByText("3건").tagName).toBe("STRONG");
  expect(screen.getByRole("listitem")).toHaveTextContent("위쉬정보기술 — Java");
});

test("a streaming answer hides the loading status once text arrives", () => {
  render(<ChatView messages={[
    { id: "1", role: "user", content: "강남 백엔드" },
    { id: "2", role: "assistant", content: "찾고", streaming: true },
  ]} loading={true} />);
  expect(screen.queryByRole("status")).toBeNull();
  expect(screen.getByText("찾고")).toBeInTheDocument();
});
