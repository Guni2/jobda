import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import SitesPage from "@/app/admin/sites/page";
import { admin } from "@/lib/api";

vi.mock("@/lib/api", () => ({admin: {getSites: vi.fn().mockResolvedValue([]), saveSite: vi.fn().mockResolvedValue({})}}));

test("save multiple image hosts from the site form", async () => {
  const user = userEvent.setup();
  render(<SitesPage/>);
  await user.click(screen.getByRole("button", {name:"사이트 추가"}));
  await user.type(screen.getByLabelText("이름"), "테스트");
  await user.type(screen.getByLabelText("도메인", {exact:true}), "example.org");
  await user.type(screen.getByLabelText("목록 URL"), "https://example.org/list");
  await user.type(screen.getByLabelText(/허용 이미지 도메인/), "cdn.example.org, img.example.org");
  await user.type(screen.getByLabelText("비활성 사유"), "헤드리스 접속 불가");
  await user.click(screen.getByRole("button", {name:"설정 저장"}));
  expect(admin.saveSite).toHaveBeenCalledWith(expect.objectContaining({asset_domains:["cdn.example.org", "img.example.org"]}));
  expect(admin.saveSite).toHaveBeenCalledWith(expect.objectContaining({disabled_reason:"헤드리스 접속 불가"}));
});
