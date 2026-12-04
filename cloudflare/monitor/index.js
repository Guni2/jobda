const root = "https://jobda-portfolio.hollow-helm.workers.dev";
async function check(path) {
  try {
    const response = await fetch(root + path, {cache:"no-store",signal:AbortSignal.timeout(15000)});
    if (!response.ok) return path + " HTTP " + response.status;
    if (path === "/api/health") {
      const data = await response.json();
      return data.ok === true && data.db === true ? null : "API 또는 DB 응답 오류";
    }
    return (await response.text()).includes("잡다") ? null : "홈 화면 응답 오류";
  } catch { return path + " 연결 오류"; }
}
async function run(env) {
  const failures = (await Promise.all([check("/"),check("/api/health")])).filter(Boolean);
  const state = failures.length ? "down" : "up";
  const detail = failures.join(", ");
  const row = await env.DB.prepare(`
    INSERT INTO availability(id,checked,state,notified,detail) VALUES(1,?,?, 'up',?)
    ON CONFLICT(id) DO UPDATE SET checked=excluded.checked,state=excluded.state,detail=excluded.detail
    RETURNING notified`).bind(Date.now(),state,detail).first();
  if (state === "down") console.error("잡다 장애",detail);
  if (row.notified === state || !env.DISCORD_WEBHOOK) return;
  const content = state === "up" ? "잡다 복구 · 홈페이지와 API가 정상입니다." : "잡다 장애 · " + detail;
  const result = await fetch(env.DISCORD_WEBHOOK,{method:"POST",headers:{"Content-Type":"application/json"},
    body:JSON.stringify({content,allowed_mentions:{parse:[]}}),signal:AbortSignal.timeout(10000)});
  if (!result.ok) throw new Error("알림 전달 실패 HTTP " + result.status);
  await env.DB.prepare("UPDATE availability SET notified=? WHERE id=1 AND state=?").bind(state,state).run();
}
export default {
  async scheduled(event,env) { await run(env); },
  async fetch(request,env) {
    if (new URL(request.url).pathname !== "/status" || request.method !== "GET") return new Response(null,{status:404});
    const status = env.DB.prepare("SELECT checked,state,detail FROM availability WHERE id=1");
    let last = await status.first();
    if (!last) {
      await run(env);
      last = await status.first();
    }
    return Response.json({last, alertsConfigured:Boolean(env.DISCORD_WEBHOOK)},{headers:{"Cache-Control":"no-store"}});
  }
};

