import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { ChatView } from "@/components/user/ChatView";

test("loading shows a spinner beside the status text", () => {
  render(<ChatView messages={[{id: "1", role: "user", content: "강남 백엔드"}]} loading={true} />);
  const status = screen.getByRole("status");
  expect(status.querySelector(".loading-spinner")).not.toBeNull();
  expect(status).toHaveTextContent("질문을 이해하는 중");
});
