"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";


import type { RunView } from "@/lib/types";
import { Target } from "@/components/user/Icon";

export function AdminHeader({lastRun}: {lastRun?: RunView | null}) {
  const path = usePathname();
  return <>
    <header className="admin-header">
      <Link href="/" className="admin-brand"><Target size={27}/><strong>잡다</strong><span>ADMIN</span></Link>
      <div className="admin-header-right">{lastRun && <span className="last-run"><i className={`state-dot ${lastRun.status === "success" ? "done" : lastRun.status === "running" ? "waiting" : "partial"}`}/>{lastRun.status === "success" ? "최근 실행 완료" : lastRun.status === "running" ? "실행 중" : "최근 실행 확인 필요"}</span>}
      </div>
    </header>
    <nav className="admin-nav" aria-label="관리자 메뉴">
      {[["/admin", "파이프라인"], ["/admin/sites", "사이트"], ["/admin/members", "통계"], ["/admin/users", "사용자 집계"]].map(([href, name]) => <Link href={href} className={path === href ? "active" : ""} key={href}>{name}</Link>)}
      {["수집 패턴", "실행 기록", "평가"].map(name => <button disabled title="준비 중" key={name}>{name}<small>준비 중</small></button>)}
    </nav>
  </>;
}

