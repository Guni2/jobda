import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import SitesPage from "@/app/admin/sites/page";
import { admin } from "@/lib/api";

vi.mock("@/lib/api", () => ({admin: {getSites: vi.fn().mockResolvedValue([]), getPatterns: vi.fn().mockResolvedValue([])}}));

test("display read-only collection mode badges", async () => {
  vi.mocked(admin.getSites).mockResolvedValueOnce([
    {id:1, name:"사람인", base_domain:"www.saramin.co.kr", asset_domains:[], list_url:"https://oapi.saramin.co.kr/job-search", enabled:true, disabled_reason:null, request_delay_sec:3, max_requests_per_run:100, cache_ttl_hours:24, robots_checked_at:null, robots_allowed:null, fetch_mode:"api"},
    {id:2, name:"잡코리아", base_domain:"www.jobkorea.co.kr", asset_domains:[], list_url:"https://www.jobkorea.co.kr", enabled:true, disabled_reason:null, request_delay_sec:3, max_requests_per_run:100, cache_ttl_hours:24, robots_checked_at:null, robots_allowed:null, fetch_mode:"crawl"},
  ]);
  render(<SitesPage/>);
  expect(await screen.findByText("API")).toBeInTheDocument();
  expect(screen.getByText("크롤링")).toBeInTheDocument();
  await userEvent.click(screen.getAllByRole("button", {name:"상세"})[0]);
  expect(screen.getByText("사람인 설정")).toBeInTheDocument();
  expect(screen.queryByRole("textbox")).not.toBeInTheDocument();
  expect(screen.queryByRole("button", {name:/추가|편집|저장/})).not.toBeInTheDocument();
  expect(screen.queryByRole("combobox", {name:"수집 방식"})).not.toBeInTheDocument();
});

