export async function guestActivity(request, url, env) {
  if (request.method !== "POST" || request.headers.get("Origin") !== url.origin)
    return new Response(null, {status:403});
  const browser = request.headers.get("X-Guest-Browser") || "";
  const action = url.searchParams.get("action");
  if (!/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(browser) || !["visit","attempt"].includes(action))
    return new Response(null, {status:400});
  if (!await env.AUTH_LIMIT.limit({key:"guest:" + (request.headers.get("CF-Connecting-IP") ?? "unknown")}).then(r => r.success))
    return new Response(null,{status:429});
  const key = (request.headers.get("Cookie") ?? "").includes("__Host-jobda_member=");
  if (!key || !await currentMember(request, env.ACCOUNTS)) {
    await env.ACCOUNTS.prepare(`
      INSERT INTO guest_activity(day,browser,attempted) VALUES(date('now','+9 hours'),?,?)
      ON CONFLICT(day,browser) DO UPDATE SET attempted=1
      WHERE excluded.attempted=1 AND guest_activity.attempted=0
    `).bind(browser, Number(action === "attempt")).run();
  }
  return new Response(null,{status:204});
}

import { currentMember } from "./accounts.js";

export async function guestStats(db) {
  const [totals] = await db.batch([
    db.prepare("SELECT COUNT(DISTINCT browser) AS visitors, COUNT(DISTINCT CASE WHEN attempted=1 THEN browser END) AS attempts FROM guest_activity WHERE day>=date('now','+9 hours','-6 days')"),
  ]);
  return Response.json({totals:totals.results[0]},{headers:{"Cache-Control":"no-store"}});
}

