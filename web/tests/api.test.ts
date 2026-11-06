import { afterEach, expect, test, vi } from "vitest";
import { admin, postChat } from "@/lib/api";

afterEach(() => vi.unstubAllGlobals());
const message = "서버에 연결할 수 없어요. 백엔드가 실행 중인지 확인해 주세요.";

test("public network failure is explained in Korean", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  await expect(postChat({session_id:"s", message:"안녕", history:[], slots:null})).rejects.toThrow(message);
});

test("admin network failure is explained in Korean", async () => {
  vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
  await expect(admin.getSites()).rejects.toThrow(message);
});

test("server validation messages are preserved", async () => {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue({ok:false, status:409, json:async () => ({detail:"이미 실행 중입니다."})}));
  await expect(admin.runNow()).rejects.toThrow("이미 실행 중입니다.");
});
