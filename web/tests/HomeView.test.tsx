import { fireEvent, render, screen, within } from "@testing-library/react";
import { expect, test, vi } from "vitest";
import { HomeView } from "@/components/user/HomeView";

vi.mock("@/lib/api", () => ({ getPopular: vi.fn().mockResolvedValue([]) }));

const button = (name: string) => screen.getByRole("button", { name });

test("처음에는 세 대상 모두 선택되지 않고 질문 패널이 숨겨져 있다", () => {
  render(<HomeView onSend={vi.fn()}/>);
  const tabs = within(screen.getByRole("group", { name: "질문 대상" }));
  expect(tabs.getAllByRole("button").map(el => el.textContent)).toEqual(["신입 구직자", "경력 이직자", "직무 전환"]);
  expect(tabs.getAllByRole("button", { pressed: false, expanded: false })).toHaveLength(3);
  for (const tab of tabs.getAllByRole("button")) {
    const panel = document.getElementById(tab.getAttribute("aria-controls")!);
    expect(panel).toBeInTheDocument();
    expect(panel).not.toBeVisible();
  }
  expect(screen.queryByRole("navigation", { name: "질문 분야" })).toBeNull();
});

test("대상을 누르면 여섯 분야와 지역 질문이 보이고 다시 누르면 접힌다", () => {
  render(<HomeView onSend={vi.fn()}/>);
  const tab = button("신입 구직자");
  fireEvent.click(tab);
  const menu = within(screen.getByRole("navigation", { name: "질문 분야" }));
  expect(menu.getAllByRole("button").map(el => el.textContent)).toEqual([
    "지역으로 찾기", "직무·기술로 찾기", "경력·조건", "마감·일정", "고용 형태", "서비스 안내",
  ]);
  expect(tab).toHaveAttribute("aria-pressed", "true");
  expect(tab).toHaveAttribute("aria-expanded", "true");
  expect(menu.getByRole("button", { pressed: true })).toHaveTextContent("지역으로 찾기");
  expect(button("강남에서 신입이 지원할 만한 백엔드 공고 있어?")).toBeVisible();
  fireEvent.click(tab);
  expect(tab).toHaveAttribute("aria-pressed", "false");
  expect(tab).toHaveAttribute("aria-expanded", "false");
  expect(screen.queryByRole("navigation", { name: "질문 분야" })).toBeNull();
  expect(screen.queryByRole("button", { name: "강남에서 신입이 지원할 만한 백엔드 공고 있어?" })).toBeNull();
});

test("분야를 선택한 뒤 대상을 바꾸면 같은 분야의 새 질문을 표시한다", () => {
  render(<HomeView onSend={vi.fn()}/>);
  fireEvent.click(button("신입 구직자"));
  fireEvent.click(button("직무·기술로 찾기"));
  const newcomerQuestion = button("Python 쓰는 신입 개발 공고 추천해줘");
  expect(newcomerQuestion).toBeVisible();
  fireEvent.click(button("경력 이직자"));
  expect(button("직무·기술로 찾기")).toHaveAttribute("aria-pressed", "true");
  expect(newcomerQuestion).not.toBeInTheDocument();
  expect(button("Kotlin 쓰는 경력직 서버 공고 찾아줘")).toBeVisible();
});

test("서비스 안내는 모든 대상에게 같은 네 질문을 표시한다", () => {
  render(<HomeView onSend={vi.fn()}/>);
  for (const audience of ["신입 구직자", "경력 이직자", "직무 전환"]) {
    fireEvent.click(button(audience));
    if (audience === "신입 구직자") fireEvent.click(button("서비스 안내"));
    for (const question of ["추천 기준은 무엇인가요?", "공고는 어디서 가져오나요?", "공고는 얼마나 자주 업데이트되나요?", "비회원은 몇 번 질문할 수 있나요?"]) {
      expect(button(question)).toBeVisible();
    }
  }
});

test("선택한 질문을 그대로 보낸다", () => {
  const onSend = vi.fn();
  render(<HomeView onSend={onSend}/>);
  fireEvent.click(button("신입 구직자"));
  const question = "마포구 영상 편집 신입 공고 찾아줘";
  fireEvent.click(button(question));
  expect(onSend).toHaveBeenCalledExactlyOnceWith(question);
});
