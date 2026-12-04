const cookie = "__Host-jobda_admin";
const lifetime = 8 * 60 * 60;
const encoder = new TextEncoder();
const now = () => Math.floor(Date.now() / 1000);

async function sessionDigest(token, password) {
  const key = await crypto.subtle.importKey("raw", encoder.encode(password), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const bytes = await crypto.subtle.sign("HMAC", key, encoder.encode("jobda-admin-session:" + token));
  return Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, "0")).join("");
}

function sessionToken(request) {
  const value = (request.headers.get("Cookie") ?? "").split(/;\s*/).find(part => part.startsWith(cookie + "="));
  const token = value?.slice(cookie.length + 1);
  return token && /^[0-9a-f]{64}$/.test(token) ? token : null;
}

export async function authenticated(request, password, db) {
  const token = sessionToken(request);
  if (!password || !token) return false;
  return Boolean(await db.prepare("SELECT 1 FROM admin_sessions WHERE digest=? AND expires>?")
    .bind(await sessionDigest(token, password), now()).first());
}

export function redirect(location, sessionCookie) {
  const headers = new Headers({ Location: location, "Cache-Control": "no-store" });
  if (sessionCookie) headers.set("Set-Cookie", cookie + "=" + sessionCookie + "; Path=/; Secure; HttpOnly; SameSite=Strict");
  return new Response(null, { status: 303, headers });
}

async function loginForm(url, assets, failed = false) {
  const page = await assets.fetch(new Request(new URL("/admin/login", url)));
  if (!page.ok) return page;
  const headers = new Headers(page.headers);
  headers.set("Cache-Control", "no-store");
  headers.set("Content-Security-Policy", "default-src 'none'; style-src 'self'; font-src 'self'; img-src 'self'; form-action 'self'; base-uri 'none'; frame-ancestors 'none'");
  const html = new HTMLRewriter().on("script", { element(el) { el.remove(); } });
  if (failed) html.on("#login-error", { element(el) { el.removeAttribute("hidden"); } });
  return html.transform(new Response(page.body, { status: failed ? 401 : 200, headers }));
}

export async function loginRoute(request, url, password, assets, db) {
  if (url.pathname === "/admin/login" && request.method === "GET") {
    return await authenticated(request, password, db) ? redirect("/") : loginForm(url, assets);
  }
  if (request.method !== "POST") return new Response(null, { status: 405 });
  if (request.headers.get("Origin") !== url.origin) return new Response(null, { status: 403 });
  if (url.pathname === "/admin/logout") {
    const token = sessionToken(request);
    if (token && password) await db.prepare("DELETE FROM admin_sessions WHERE digest=?")
      .bind(await sessionDigest(token, password)).run();
    return redirect("/", "; Max-Age=0");
  }
  const form = await request.formData().catch(() => null);
  const digest = value => crypto.subtle.digest("SHA-256", encoder.encode(value));
  if (!password || !form || form.get("username") !== "admin" || !crypto.subtle.timingSafeEqual(await digest(form.get("password") ?? ""), await digest(password))) return loginForm(url, assets, true);
  const token = Array.from(crypto.getRandomValues(new Uint8Array(32)), b => b.toString(16).padStart(2, "0")).join("");
  await db.batch([
    db.prepare("DELETE FROM admin_sessions WHERE expires<=?").bind(now()),
    db.prepare("INSERT INTO admin_sessions(digest,expires) VALUES (?,?)").bind(await sessionDigest(token, password), now() + lifetime),
  ]);
  return redirect("/", token + "; Max-Age=" + lifetime);
}
