"use client";
import { useState } from "react";
import { account, type Member } from "@/lib/account";
import "@/app/admin/login/login.css";

export function AccountForm({description, onSuccess}: {description: string; onSuccess: (member: Member) => void | Promise<void>}) {
  const [signup, setSignup] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const form = new FormData(event.currentTarget);
    if (signup && form.get("password") !== form.get("confirm")) { setError("비밀번호 확인이 일치하지 않습니다."); return; }
    setBusy(true); setError("");
    try {
      const user = await account<Member>(signup ? "signup" : "login", "POST", { username:form.get("username"), password:form.get("password") });
      await onSuccess(user);
    } catch (e) { setError(e instanceof Error ? e.message : "요청에 실패했습니다."); setBusy(false); }
  }
  return <section className="jobda-login-panel"><h2 id="account-title">{signup ? "회원가입" : "로그인"}</h2><p>{description}</p>
      <form onSubmit={submit} key={String(signup)}>
        <label htmlFor="user">아이디</label><input id="user" name="username" autoComplete="username" required minLength={3} maxLength={32} placeholder="영문·숫자·기호(._-) 3~32자"/>
        <label htmlFor="pass">비밀번호</label><input id="pass" name="password" type="password" autoComplete={signup ? "new-password" : "current-password"} required minLength={8} maxLength={128}/>
        {signup && <><label htmlFor="confirm">비밀번호 확인</label><input id="confirm" name="confirm" type="password" autoComplete="new-password" required/></>}
        {error && <p role="alert">{error}</p>}
        <button disabled={busy}>{signup ? "가입하기" : "로그인"}</button>
      </form>
      <button className="account-switch" disabled={busy} onClick={() => {setSignup(!signup);setError("");}}>{signup ? "기존 계정으로 로그인" : "회원가입"}</button>
    </section>;
}
