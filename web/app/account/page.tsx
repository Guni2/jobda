"use client";
import { AccountForm } from "@/components/user/AccountForm";
import Link from "next/link";
import { LogoMark } from "@/components/user/LogoMark";
import { accountChanged } from "@/lib/account";
import "../admin/login/login.css";

export default function AccountPage() {
  return <main className="jobda-login user-account"><header><Link className="brand" href="/"><LogoMark size={28} alt=""/><span>잡다</span></Link></header>
    <AccountForm description="내 계정에서 최근 대화를 이어가세요." onSuccess={accountChanged}/>
    <p className="admin-login-option"><a href="/admin/login">관리자로 로그인</a></p>
  </main>;
}
