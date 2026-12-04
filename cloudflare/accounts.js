const encoder = new TextEncoder();
const cookieName = "__Host-jobda_member";
const lifetime = 30 * 86400;
const now = () => Math.floor(Date.now() / 1000);
const hex = bytes => Array.from(new Uint8Array(bytes), b => b.toString(16).padStart(2, "0")).join("");
const json = (value, status = 200, headers = {}) => Response.json(value, { status, headers: { "Cache-Control": "no-store", ...headers } });
const error = (detail, status) => json({ detail }, status);
const cookie = (token, age) => ({ "Set-Cookie": cookieName + "=" + token + "; Path=/; Secure; HttpOnly; SameSite=Strict; Max-Age=" + age });
const digest = async token => hex(await crypto.subtle.digest("SHA-256", encoder.encode(token)));
const maxBodyBytes = 500_000;

async function readJsonBody(request) {
  const tooLarge = () => error("대화가 너무 깁니다. 새 대화를 시작해 주세요.", 413);
  if (Number(request.headers.get("Content-Length")) > maxBodyBytes) return tooLarge();
  const reader = request.body?.getReader();
  if (!reader) return error("입력값을 확인해 주세요.", 400);
  const decoder = new TextDecoder();
  let size = 0;
  let text = "";
  try {
    while (true) {
      const { done, value } = await reader.read();
      if (done) break;
      size += value.byteLength;
      if (size > maxBodyBytes) {
        await reader.cancel();
        return tooLarge();
      }
      text += decoder.decode(value, { stream: true });
    }
    return JSON.parse(text + decoder.decode());
  } catch {
    return error("입력값을 확인해 주세요.", 400);
  } finally {
    reader.releaseLock();
  }
}

async function passwordHash(password, salt) {
  const key = await crypto.subtle.importKey("raw", encoder.encode(password), "PBKDF2", false, ["deriveBits"]);
  return hex(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: encoder.encode(salt), iterations: 100000 }, key, 256));
}

async function sessionKey(request) {
  const token = (request.headers.get("Cookie") ?? "").split(/;\s*/).find(v => v.startsWith(cookieName + "="))?.slice(cookieName.length + 1);
  return token && /^[0-9a-f]{64}$/.test(token) ? await digest(token) : "";
}

async function memberForKey(db, key) {
  return key ? await db.prepare("SELECT m.id,m.username FROM sessions s JOIN members m ON s.member=m.id WHERE s.digest=? AND expires>?").bind(key, now()).first() : null;
}

export async function currentMember(request, db) {
  return memberForKey(db, await sessionKey(request));
}

export async function accountRoute(request, url, db) {
  const path = url.pathname;
  const write = request.method !== "GET";
  if (write && request.headers.get("Origin") !== url.origin) return error("접근할 수 없습니다.", 403);
  let body;
  if (write && path !== "/api/account/logout") {
    if (!request.headers.get("Content-Type")?.startsWith("application/json")) return error("JSON 요청이 필요합니다.", 415);
    body = await readJsonBody(request);
    if (body instanceof Response) return body;
    if (!body || typeof body !== "object") return error("입력값을 확인해 주세요.", 400);
  }
  if (request.method === "POST" && ["/api/account/signup", "/api/account/login"].includes(path)) {
    const username = typeof body.username === "string" ? body.username.trim().toLowerCase() : "";
    if (!/^[a-z0-9_.-]{3,32}$/.test(username) || typeof body.password !== "string" || body.password.length < 8 || body.password.length > 128)
      return error("아이디는 영문·숫자·기호(._-) 3~32자, 비밀번호는 8~128자로 입력하세요.", 400);
    const signup = path.endsWith("/signup");
    let member;
    if (signup) {
      const salt = crypto.randomUUID();
      member = { id: crypto.randomUUID(), username };
      const added = await db.prepare("INSERT INTO members VALUES (?,?,?,?) ON CONFLICT(username) DO NOTHING")
        .bind(member.id, username, salt, await passwordHash(body.password, salt)).run();
      if (!added.meta.changes) return error("이미 사용 중인 아이디입니다.", 409);
    } else {
      member = await db.prepare("SELECT * FROM members WHERE username=?").bind(username).first();
      const hash = await passwordHash(body.password, member?.salt ?? "invalid-user");
      if (!member || !crypto.subtle.timingSafeEqual(encoder.encode(hash), encoder.encode(member.password_hash))) return error("아이디와 비밀번호를 확인하세요.", 401);
    }
    const token = hex(crypto.getRandomValues(new Uint8Array(32)));
    await db.batch([db.prepare("DELETE FROM sessions WHERE expires<=?").bind(now()),
      db.prepare("INSERT INTO sessions VALUES (?,?,?)").bind(await digest(token), member.id, now() + lifetime)]);
    return json({ id: member.id, username }, 200, cookie(token, lifetime));
  }
  const key = await sessionKey(request);
  if (path === "/api/account/logout" && request.method === "POST") {
    await db.prepare("DELETE FROM sessions WHERE digest=?").bind(key).run();
    return json({}, 200, cookie("", 0));
  }
  const member = await memberForKey(db, key);
  if (path === "/api/account/me" && !write) return json(member);
  if (!member) return error("다시 로그인해 주세요.", 401);
  if (path === "/api/account/chats" && !write) {
    const rows = await db.prepare("SELECT payload,revision FROM conversations WHERE member=? ORDER BY updated DESC LIMIT 20").bind(member.id).all();
    return json(rows.results.map(row => ({ ...JSON.parse(row.payload), revision: row.revision })));
  }
  if (path === "/api/account/chats" && request.method === "PUT") {
    const { owner, revision, chat } = body;
    if (owner !== member.id) return error("로그인 계정이 변경됐습니다.", 403);
    if (!chat || typeof chat.id !== "string" || !/^[0-9a-f-]{36}$/.test(chat.id) || typeof chat.title !== "string" || !Array.isArray(chat.messages) || !Number.isSafeInteger(revision) || revision < 0) return error("대화 형식이 잘못됐습니다.", 400);
    const payload = JSON.stringify({ id:chat.id, title:chat.title.slice(0,80), messages:chat.messages, slots:chat.slots });
    const statement = revision === 0
      ? db.prepare("INSERT INTO conversations VALUES (?,?,1,?,?) ON CONFLICT DO NOTHING").bind(member.id, chat.id, Date.now(), payload)
      : db.prepare("UPDATE conversations SET payload=?, updated=?, revision=revision+1 WHERE member=? AND id=? AND revision=?").bind(payload, Date.now(), member.id, chat.id, revision);
    const [saved] = await db.batch([statement, db.prepare("DELETE FROM conversations WHERE member=? AND id NOT IN (SELECT id FROM conversations WHERE member=? ORDER BY updated DESC LIMIT 20)").bind(member.id, member.id)]);
    return saved.meta.changes ? json({ revision:revision + 1 }) : error("다른 창에서 갱신된 대화입니다. 새로고침해 주세요.", 409);
  }
  return error("요청을 찾을 수 없습니다.", 404);
}
