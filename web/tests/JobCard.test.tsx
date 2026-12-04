import { StrictMode } from "react";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import * as api from "@/lib/api";
import { JobCard } from "@/components/user/JobCard";
import { job } from "./fixtures";

beforeEach(() => localStorage.clear());
afterEach(() => vi.restoreAllMocks());

test("JobCard sends impression once and click on source", async () => {
  const user = userEvent.setup();
  const post = vi.spyOn(api, "postEvent").mockResolvedValue();
  render(<StrictMode><JobCard job={job} chatLogId={1} /></StrictMode>);
  expect(post).toHaveBeenCalledWith(expect.objectContaining({ type: "impression", job_id: job.id }));
  await user.click(screen.getByRole("link", { name: /원문 보기/ }));
  expect(post).toHaveBeenCalledWith(expect.objectContaining({ type: "click_source" }));
  expect(post).toHaveBeenCalledTimes(2);
});
test("상시채용 shows 상시 and save toggles", async () => {
  const post = vi.spyOn(api, "postEvent").mockResolvedValue();
  const user = userEvent.setup();
  render(<JobCard job={job} chatLogId={1} />);
  expect(screen.getByText("상시")).toBeInTheDocument();
  await user.click(screen.getByRole("button", { name: "공고 저장" }));
  expect(post).toHaveBeenCalledWith(expect.objectContaining({ type: "save" }));
  await user.click(screen.getByRole("button", { name: "저장 취소" }));
  expect(post).toHaveBeenCalledWith(expect.objectContaining({ type: "unsave" }));
});

test.each(["image_blocked", "empty"] as const)("missing body %s shows notice and source link", status => {
  vi.spyOn(api, "postEvent").mockResolvedValue();
  render(<JobCard job={{...job, body_status:status}}/>);
  expect(screen.getByText("본문이 이미지로만 제공돼요 — 원문에서 확인해 주세요")).toBeInTheDocument();
  expect(screen.getByRole("link", {name:/원문 보기/})).toHaveAttribute("href",job.source_url);
});

test.each(["(주)엑셈", " ㈜엑셈", " (주식회사) 엑셈"])("company mark skips the prefix in %s", company => {
  vi.spyOn(api, "postEvent").mockResolvedValue();
  render(<JobCard job={{...job, company}}/>);
  expect(screen.getByText("엑")).toHaveClass("company-mark");
});

test("API postings show Saramin attribution and original link", () => {
  vi.spyOn(api, "postEvent").mockResolvedValue();
  render(<JobCard job={{...job, body_status:"api", source_url:"https://www.saramin.co.kr/jobs/1"}}/>);
  expect(screen.getByRole("link", {name:/사람인/})).toHaveAttribute("href", "https://www.saramin.co.kr/jobs/1");
});
