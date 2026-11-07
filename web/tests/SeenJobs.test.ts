import { expect, test } from "vitest";
import { seenJobIds } from "@/lib/chat";
import { response } from "./fixtures";

test("seenJobIds collects card ids shown so far in the conversation, without duplicates", () => {
  const second = { ...response, jobs: [{ ...response.jobs[0], id: 99 }, response.jobs[0]] };
  expect(seenJobIds([
    { id: "1", role: "user", content: "백엔드" },
    { id: "2", role: "assistant", content: "a", response },
    { id: "3", role: "assistant", content: "b", response: second },
    { id: "4", role: "assistant", content: "error only" },
  ])).toEqual([response.jobs[0].id, 99]);
});
