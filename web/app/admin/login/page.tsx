import { Target } from "@/components/user/Icon";
import Link from "next/link";
import "./login.css";

export const metadata = { title: "관리자 로그인 · 잡다" };

export default function LoginPage() {
  return <main className="jobda-login">
    <header><Link className="brand" href="/"><Target/><span>잡다</span></Link></header>
    <section className="jobda-login-panel">
      <h1>관리자 로그인</h1>
      <p>로그인한 뒤 홈 오른쪽 위의 관리자 화면을 열어 주세요.</p>
      <form method="post" action="/admin/login">
        <label htmlFor="username">아이디</label>
        <input id="username" name="username" autoComplete="username" required/>
        <label htmlFor="password">비밀번호</label>
        <input id="password" name="password" type="password" autoComplete="current-password" required/>
        <p id="login-error" role="alert" hidden>아이디와 비밀번호를 확인해 주세요.</p>
        <button type="submit">로그인</button>
      </form>
    </section>
  </main>;
}
