import { test, expect } from "vitest";
import { dDayLabel } from "@/lib/format";

test("dDayLabel", () => {
  const t = new Date("2026-11-06");
  expect(dDayLabel(null, t)).toBe("상시");
  expect(dDayLabel("2026-11-06", t)).toBe("오늘 마감");
  expect(dDayLabel("2026-11-11", t)).toBe("D-5");
  expect(dDayLabel("2026-11-01", t)).toBe("마감");
});
