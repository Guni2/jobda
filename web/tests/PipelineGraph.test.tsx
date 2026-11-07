import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { PipelineGraph } from "@/components/admin/PipelineGraph";
import type { Overview, Step } from "@/lib/types";

export const overview: Overview = {
  date: "2026-11-06", kpis: {collected: 10, refined: 8, stored: 8, failed: 2, searchable: 8, total_jobs: 8},
  by_site: {"사람인": 10}, daily: [], last_run: null,
  steps: (["crawl", "parse", "dedup", "refine", "index"] as Step[]).map(step => ({
    step, in_count: 10, out_count: 8, failed_count: 2, skipped_count: 0, duration_ms: 100,
    cost_usd: null, status: step === "refine" ? "partial" : "done", meta: {},
  })),
};
function media(matches: boolean) {
  vi.stubGlobal("matchMedia", vi.fn(() => ({matches, addEventListener: vi.fn(), removeEventListener: vi.fn()})));
}
test("six nodes, partial status, select refine", async () => {
  media(false);
  const select = vi.fn();
  const user = userEvent.setup();
  render(<PipelineGraph overview={overview} selected="crawl" onSelect={select}/>);
  expect(screen.getAllByTestId("pipeline-node")).toHaveLength(6);
  expect(screen.getByRole("button", {name:/LLM 정제/}).querySelector(".state-dot")).toHaveClass("partial");
  await user.click(screen.getByRole("button", {name:/LLM 정제/}));
  expect(select).toHaveBeenCalledWith("refine");
});
test("reduced motion stops flow animation", () => {
  media(true);
  const {container} = render(<PipelineGraph overview={overview} selected="crawl" onSelect={() => {}}/>);
  expect(container.querySelector(".flow")).toHaveStyle({animation: "none"});
});

test("disabled sites appear separately in the collection node", () => {
  media(false);
  render(<PipelineGraph overview={{...overview, disabled_sites:{"사람인":"접속 불가"}}} selected="crawl" onSelect={() => {}}/>);
  expect(screen.getByText(/사람인 비활성/)).toHaveTextContent("접속 불가");
});

test("budget partial is visible even with zero failures", () => {
  media(false);
  const data = {...overview, steps:overview.steps.map(s => s.step === "crawl" ? {
    ...s, status:"partial" as const, failed_count:0, meta:{budget_exhausted:true},
  } : s)};
  render(<PipelineGraph overview={data} selected="crawl" onSelect={() => {}}/>);
  expect(screen.getByRole("button", {name:/상세 수집/}).querySelector(".state-dot")).toHaveClass("partial");
});

test("parse node displays body status counts", () => {
  media(false);
  const data = {...overview, steps:overview.steps.map(s => s.step === "parse" ? {
    ...s, meta:{body_status:{text:17, ocr:1, image_blocked:5, empty:0}},
  } : s)};
  render(<PipelineGraph overview={data} selected="parse" onSelect={() => {}}/>);
  const node = screen.getByRole("button", {name:/파싱·OCR/});
  expect(node).toHaveTextContent("텍스트 17");
  expect(node).toHaveTextContent("OCR 1");
  expect(node).toHaveTextContent("이미지 차단 5");
  expect(node).toHaveTextContent("빈 본문 0");
});

test.each([[10, 4, 5, "80%"], [10, 0, 10, "100%"]])("unchanged is separate from skipped and pass-rate denominator", (input, output, unchanged, rate) => {
  media(false);
  const data = {...overview, steps: overview.steps.map(s => s.step === "crawl" ? {
    ...s, in_count:input, out_count:output, skipped_count:1, meta:{unchanged},
  } : s)};
  render(<PipelineGraph overview={data} selected="crawl" onSelect={() => {}}/>);
  const node = screen.getByRole("button", {name:/상세 수집/});
  expect(node).toHaveTextContent(`변경 없음 ${unchanged}`);
  expect(node).toHaveTextContent("건너뜀 1");
  expect(node).toHaveTextContent(rate);
});
