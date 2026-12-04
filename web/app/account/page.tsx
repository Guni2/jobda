"use client";
import { AccountForm } from "@/components/user/AccountForm";
import Link from "next/link";
import { Target } from "@/components/user/Icon";
import { accountChanged } from "@/lib/account";
import "../admin/login/login.css";

export default function AccountPage() {
  return <main className="jobda-login"><header><Link className="brand" href="/"><Target/><span>잡다</span></Link></header>
    <AccountForm description="내 계정에서 최근 대화를 이어가세요." onSuccess={accountChanged}/>
    <p className="admin-login-option"><a href="/admin/login">관리자로 로그인</a></p>
  </main>;
}
