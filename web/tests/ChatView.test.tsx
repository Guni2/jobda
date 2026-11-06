import { render, screen, within } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import * as api from "@/lib/api";
import { ChatView } from "@/components/user/ChatView";
import { response } from "./fixtures";

test("ChatView shows slot tags and cards", () => {
  vi.spyOn(api, "postEvent").mockResolvedValue();
  render(<ChatView messages={[
    {id: "1", role: "user", content: "강남 백엔드"},
    {id: "2", role: "assistant", content: response.answer, response},
  ]} loading={false} />);
  expect(screen.getByText("강남")).toBeInTheDocument();
  expect(within(screen.getByLabelText("이해한 조건")).getByText("신입")).toBeInTheDocument();
  expect(screen.getByText("백엔드 개발자")).toBeInTheDocument();
});
