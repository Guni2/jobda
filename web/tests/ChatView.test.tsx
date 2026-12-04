import { render, screen, within } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import * as api from "@/lib/api";
import { ChatView } from "@/components/user/ChatView";
import { response } from "./fixtures";

test("restored answers immediately show their full text, slot tags and cards", () => {
  vi.spyOn(api, "postEvent").mockResolvedValue();
  const second = {...response.jobs[0], id: 2, title: "두 번째 공고", reason: "두 번째 설명"};
  const followUp = "다른 공고도 찾아드릴까요?";
  render(<ChatView messages={[
    {id: "1", role: "user", content: "강남 백엔드"},
    {id: "2", role: "assistant", content: response.answer, response: {...response, jobs: [...response.jobs, second], follow_up: followUp}},
  ]} loading={false} />);
  expect(screen.getByText(response.answer)).toBeInTheDocument();
  expect(screen.getByText("강남")).toBeInTheDocument();
  expect(within(screen.getByLabelText("이해한 조건")).getByText("신입")).toBeInTheDocument();
  const [, secondCard] = screen.getAllByRole("article");
  const summary = screen.getByText(response.answer);
  const [firstReason, secondReason] = screen.getAllByRole("listitem");
  expect(firstReason).toHaveTextContent(response.jobs[0].reason);
  expect(secondReason).toHaveTextContent(second.reason);
  expect(secondCard).toAppearBefore(summary);
  expect(summary).toAppearBefore(firstReason);
  expect(firstReason).toAppearBefore(secondReason);
  expect(screen.getByText(followUp).parentElement?.lastElementChild).toBe(screen.getByText(followUp));
});
