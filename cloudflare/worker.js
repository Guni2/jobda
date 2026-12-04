import { guestActivity, guestStats } from "./guest.js";
import { redirect, authenticated, loginRoute } from "./login.js";
import { accountRoute, currentMember } from "./accounts.js";

const publicApi = /^\/api\/(health|jobs\/(popular|[0-9]+)|chat(?:\/stream)?|events)$/;
const dashboardApi = /^\/api\/admin\/(question-insights|overview|failures|reactions|sites|sites\/[0-9]+\/patterns)$/;

export default {
  async fetch(request, env) {
    const url = new URL(request.url);
    if (request.method === "POST" && ["/api/account/login","/api/account/signup","/admin/login"].includes(url.pathname)) {
      const result = await env.AUTH_LIMIT.limit({key:request.headers.get("CF-Connecting-IP") ?? "unknown"});
      if (!result.success) return Response.json({detail:"잠시 후 다시 시도하세요."}, {status:429,headers:{"Retry-After":"60"}});
    }
    if (url.pathname === "/api/guest/activity") return guestActivity(request, url, env);
    if (url.pathname === "/api/account/admin-session" && request.method === "GET") {
      return Response.json({ active: await authenticated(request, env.ADMIN_PASSWORD, env.ACCOUNTS) }, { headers: { "Cache-Control": "no-store" } });
    }
    if (url.pathname.startsWith("/api/account/")) return accountRoute(request, url, env.ACCOUNTS);
    if (url.pathname === "/admin/login" || url.pathname === "/admin/logout")
      return loginRoute(request,url,env.ADMIN_PASSWORD,env.ASSETS,env.ACCOUNTS);
    if (["/admin/edit-login", "/admin/login", "/admin/login.html", "/admin/login/", "/admin/logout"].includes(url.pathname)) return redirect("/admin");
    const adminApi = url.pathname.startsWith("/api/admin/");
    const adminPage = /^\/admin(?:$|\/|\.html$|\.txt$)/.test(url.pathname);
    if ((adminPage || adminApi) && !await authenticated(request, env.ADMIN_PASSWORD, env.ACCOUNTS)) {
      return adminPage ? redirect("/") : Response.json({detail:"관리자 인증이 필요합니다."},{status:401,headers:{"Cache-Control":"no-store"}});
    }
    if (adminPage) {
      const page = await env.ASSETS.fetch(request);
      const result = new Response(page.body, page);
      result.headers.set("Cache-Control", "private, no-store");
      return result;
    }
    if (adminApi) {
      if (request.method !== "GET") return new Response("Forbidden", { status: 403 });
      if (url.pathname === "/api/admin/guest-stats") return guestStats(env.ACCOUNTS);
      if (url.pathname !== "/api/admin/user-questions" && !dashboardApi.test(url.pathname)) return new Response("Forbidden", { status: 403 });
    } else if (!publicApi.test(url.pathname)) {
      return new Response("Not found", { status: 404 });
    }
    const target = new URL(url.pathname + url.search, "http://api:8000");
    const headers = new Headers();
    for (const name of ["accept", "content-type"]) {
      if (request.headers.has(name)) headers.set(name, request.headers.get(name));
    }
    if (adminApi) headers.set("X-Admin-Token", env.ORIGIN_ADMIN_TOKEN);
    let chargedMember;
    let guestBrowser;
    let reservation;
    let originBody = request.body;
    if (request.method === "POST" && ["/api/chat","/api/chat/stream"].includes(url.pathname)) {
      if (request.headers.get("Origin") !== url.origin) return new Response("Forbidden",{status:403});
      const member = await currentMember(request, env.ACCOUNTS);
      if (!member) {
        const payload = await request.json().catch(() => null);
        guestBrowser = request.headers.get("X-Guest-Browser");
        if (typeof payload?.message !== "string" || !payload.message.trim() || !/^[a-f0-9]{8}-(?:[a-f0-9]{4}-){3}[a-f0-9]{12}$/i.test(guestBrowser ?? ""))
          return Response.json({detail:"질문을 다시 입력해 주세요."},{status:400});
        const limit = await env.AUTH_LIMIT.limit({key:"sample:" + request.headers.get("CF-Connecting-IP")});
        if (!limit.success) return Response.json({detail:"잠시 후 다시 질문해 주세요."},{status:429});
        reservation = crypto.randomUUID();
        const trial = await env.ACCOUNTS.prepare(`
          INSERT INTO guest_questions(browser,reservation,retry_after) VALUES(?,?,unixepoch()+600)
          ON CONFLICT(browser) DO UPDATE SET reservation=excluded.reservation,retry_after=excluded.retry_after
          WHERE guest_questions.retry_after <= unixepoch()
        `).bind(guestBrowser,reservation).run();
        if (!trial.meta.changes) {
          const trialState = await env.ACCOUNTS.prepare("SELECT retry_after FROM guest_questions WHERE browser=?").bind(guestBrowser).first();
          if (trialState?.retry_after) return Response.json({detail:"첫 질문의 답변을 준비하고 있어요."},{status:409});
          return Response.json({detail:"계속 질문하려면 로그인해 주세요."},{status:401});
        }
        target.pathname = "/api/chat";
        headers.set("X-Question-Actor","guest");
        originBody = JSON.stringify({message:payload.message,session_id:payload.session_id});
      } else {
      const alias = await env.ACCOUNTS.prepare("SELECT number FROM member_aliases WHERE member=?").bind(member.id).first();
      headers.set("X-Question-Actor","member:"+alias.number);
      const unlimitedMembers = (env.UNLIMITED_MEMBERS ?? "").split(",").map(name => name.trim()).filter(Boolean);
      if (unlimitedMembers.includes(member.username)) {
        headers.set("X-Budget-Exempt", env.ORIGIN_ADMIN_TOKEN);
      } else {
        const usage = await env.ACCOUNTS.prepare(`
          INSERT INTO question_usage(member,questions) VALUES (?,1)
          ON CONFLICT(member) DO UPDATE SET questions=questions+1 WHERE questions<5`).bind(member.id).run();
        if (!usage.meta.changes) return Response.json({detail:"무료 질문 5개를 모두 사용했어요."},{status:402});
        chargedMember = member.id;
      }
      }
    }
    const refund = async () => {
      if (reservation) await env.ACCOUNTS.prepare("DELETE FROM guest_questions WHERE browser=? AND reservation=?").bind(guestBrowser,reservation).run();
      if (chargedMember) await env.ACCOUNTS.prepare("UPDATE question_usage SET questions=questions-1 WHERE member=? AND questions>0").bind(chargedMember).run();
    };
    let response;
    try {
      response = await env.JOBDA_API.fetch(target.toString(), {
        method: request.method, headers, body: originBody, redirect: "manual",
      });
    } catch {
      await refund();
      console.error("Jobda origin connection failed", request.headers.get("cf-ray"));
      return Response.json({detail:"서버에 일시적으로 연결할 수 없습니다. 잠시 후 다시 시도해 주세요."},
        {status:503, headers:{"Cache-Control":"no-store", "Retry-After":"5"}});
    }
    if (!response.ok) await refund();
    if (reservation && response.ok) {
      let answer;
      try {
        answer = await response.json();
        if (typeof answer?.answer !== "string") throw new Error("Incomplete answer");
      } catch {
        await refund();
        return Response.json({detail:"답변을 받지 못했어요. 다시 질문해 주세요."},{status:503});
      }
      await env.ACCOUNTS.prepare("UPDATE guest_questions SET retry_after=NULL WHERE browser=? AND reservation=?").bind(guestBrowser,reservation).run();
      response = url.pathname.endsWith("/stream")
        ? new Response("event: done\ndata: "+JSON.stringify(answer)+"\n\n",{headers:{"Content-Type":"text/event-stream","Cache-Control":"no-store"}})
        : Response.json(answer);
    }
    if (guestBrowser) await env.ACCOUNTS.prepare(`
      INSERT INTO guest_activity(day,browser,attempted) VALUES(date('now','+9 hours'),?,1)
      ON CONFLICT(day,browser) DO UPDATE SET attempted=1
    `).bind(guestBrowser).run();
    if (url.pathname === "/api/admin/question-insights" && response.ok) {
      const stats = await response.json();
      const {results} = await env.ACCOUNTS.prepare("SELECT number FROM member_aliases ORDER BY number").all();
      const actors = stats.actors;
      const numbers = new Set(results.map(row=>row.number));
      for (const key of Object.keys(actors)) if (key.startsWith("member:")) numbers.add(Number(key.slice(7)));
      stats.accounts = [...numbers].sort((a,b)=>a-b).map(n=>({
        actor:"member:"+n, alias:"회원 "+String(n).padStart(3,"0"), questions:actors["member:"+n] ?? 0
      }));
      stats.guests = actors.guest ?? 0;
      stats.unknown = actors.unknown ?? 0;
      delete stats.actors;
      return Response.json(stats,{headers:{"Cache-Control":"no-store"}});
    }
    if (!adminApi) return response;
    const privateResponse = new Response(response.body, response);
    privateResponse.headers.set("Cache-Control", "private, no-store");
    return privateResponse;
  },
};



