import { act, render, screen } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import * as api from "@/lib/api";
import { postChatStream } from "@/lib/api";
import { ChatView } from "@/components/user/ChatView";
import { response } from "./fixtures";

afterEach(() => { vi.useRealTimers(); vi.unstubAllGlobals(); vi.restoreAllMocks(); });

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

function mockFrames() {
  vi.useFakeTimers();
  vi.spyOn(api, "postEvent").mockResolvedValue();
}
const advance = (ms: number) => act(() => { vi.advanceTimersByTime(ms); });

test("a streaming answer stays on the loading status until the final response arrives", () => {
  mockFrames();
  const message = { id: "2", role: "assistant" as const, content: "찾고 있어요", streaming: true };
  const {rerender} = render(<ChatView activeAnswerId="2" messages={[message]} loading/>);
  advance(500);
  expect(screen.getByRole("status")).toBeInTheDocument();
  expect(screen.queryByText(/찾고/)).toBeNull();
  rerender(<ChatView activeAnswerId="2" messages={[{...message, streaming: false, response}]} loading={false}/>);
  expect(screen.queryByRole("status")).toBeNull();
  expect(screen.getByRole("article")).toBeInTheDocument();
});

test("cards come first, then the summary, each card's explanation and the follow-up", () => {
  mockFrames();
  const followUp = "다른 공고도 찾아드릴까요?";
  const jobs = [response.jobs[0], {...response.jobs[0], id: 2, reason: "두 번째 추천 이유예요."}];
  const message = { id: "2", role: "assistant" as const, content: response.answer, response: {...response, jobs, follow_up: followUp} };
  const {container} = render(<ChatView activeAnswerId="2" messages={[message]} loading={false}/>);
  expect(screen.getAllByRole("article")).toHaveLength(2);
  expect(container.querySelector(".revealing-cards")).not.toBeNull();
  expect(screen.queryByText(response.answer)).toBeNull();
  advance(440);
  expect(screen.queryByText(response.answer)).toBeNull();
  advance(3000);
  expect(screen.getByText(response.answer)).toBeInTheDocument();
  expect(screen.queryByText(jobs[1].reason)).toBeNull();
  advance(3000);
  expect(screen.getByText(jobs[0].reason)).toBeInTheDocument();
  advance(3000);
  expect(screen.getByText(jobs[1].reason)).toBeInTheDocument();
  expect(screen.queryByText(followUp)).toBeNull();
  advance(3000);
  expect(screen.getByText(followUp)).toBeInTheDocument();
});

test("a new question immediately finishes the previous answer", () => {
  mockFrames();
  const message = { id: "2", role: "assistant" as const, content: response.answer, response };
  const {rerender} = render(<ChatView activeAnswerId="2" messages={[message]} loading={false}/>);
  advance(32);
  rerender(<ChatView activeAnswerId="4" messages={[message, {id: "3", role: "user", content: "다음 질문"}]} loading/>);
  expect(screen.getByText(response.answer)).toBeInTheDocument();
  expect(screen.getByRole("article")).toBeInTheDocument();
});

test("reduced motion displays the complete new answer and cards immediately", () => {
  mockFrames();
  vi.stubGlobal("matchMedia", () => ({matches: true, addEventListener: vi.fn(), removeEventListener: vi.fn()}));
  const {container} = render(<ChatView activeAnswerId="2" messages={[
    {id: "2", role: "assistant", content: response.answer, response},
  ]} loading={false}/>);
  expect(screen.getByText(response.answer)).toBeInTheDocument();
  expect(screen.getByRole("article")).toBeInTheDocument();
  expect(container.querySelector(".revealing-cards")).toBeNull();
});
