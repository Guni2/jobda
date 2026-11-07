import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { ReactionLists } from "@/components/admin/ReactionLists";

test("shows router counts, mean routing latency and Jev fallback rate", () => {
  render(<ReactionLists data={{top_recommended:[],top_clicked:[],feedback:{up:0,down:0},routes:{},
    routers:[{router_name:"jev→llm",count:2,avg_latency_ms:125}],router_fallback_rate:.5}}/>);
  expect(screen.getByText("jev→llm")).toBeInTheDocument();
  expect(screen.getByText(/2건 · 평균 125ms/)).toBeInTheDocument();
  expect(screen.getByText(/fallback 50.0%/)).toBeInTheDocument();
});

test("shows fallback reason counts", () => {
  render(<ReactionLists data={{top_recommended:[],top_clicked:[],feedback:{up:0,down:0},routes:{},
    router_fallback_reasons:{low_confidence:2,timeout:1,invalid_response:3,error:4,unknown:5}}}/>);
  expect(screen.getByText(/신뢰도 부족.*2건/)).toBeInTheDocument();
  expect(screen.getByText(/시간 초과.*1건/)).toBeInTheDocument();
  expect(screen.getByText(/응답 형식 오류.*3건/)).toBeInTheDocument();
  expect(screen.getByText(/요청 오류.*4건/)).toBeInTheDocument();
  expect(screen.getByText(/과거 기록.*5건/)).toBeInTheDocument();
});
