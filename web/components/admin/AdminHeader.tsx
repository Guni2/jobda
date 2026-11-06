"use client";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useState } from "react";
import { admin, ApiError } from "@/lib/api";
import type { RunView } from "@/lib/types";
import { Icon, Target } from "@/components/user/Icon";

export function AdminHeader({lastRun, onRun}: {lastRun?: RunView | null; onRun?: () => void}) {
  const path = usePathname();
  const [busy, setBusy] = useState(false);
  const [notice, setNotice] = useState("");
  async function run() {
    setBusy(true);
    try { await admin.runNow(); setNotice("파이프라인 실행을 시작했어요."); onRun?.(); }
    catch (e) { setNotice(e instanceof ApiError && e.status === 409 ? "이미 실행 중" : e instanceof Error ? e.message : "실행하지 못했어요."); }
    finally { setBusy(false); }
  }
  return <>
    <header className="admin-header">
      <Link href="/" className="admin-brand"><Target size={27}/><strong>잡다</strong><span>ADMIN</span></Link>
      <div className="admin-header-right">{lastRun && <span className="last-run"><i className={`state-dot ${lastRun.status === "success" ? "done" : lastRun.status === "running" ? "waiting" : "partial"}`}/>{lastRun.status === "success" ? "최근 실행 완료" : lastRun.status === "running" ? "실행 중" : "최근 실행 확인 필요"}</span>}
        <button className="admin-primary" onClick={run} disabled={busy}><Icon name="arrow" size={14}/>{busy ? "요청 중…" : "지금 실행"}</button>
      </div>
    </header>
    <nav className="admin-nav" aria-label="관리자 메뉴">
      {[["/admin", "파이프라인"], ["/admin/sites", "사이트"], ["/admin/reactions", "사용자 반응"]].map(([href, name]) => <Link href={href} className={path === href ? "active" : ""} key={href}>{name}</Link>)}
      {["수집 패턴", "실행 기록", "평가"].map(name => <button disabled title="준비 중" key={name}>{name}<small>준비 중</small></button>)}
      <span className="local-label">LOCAL WORKSPACE</span>
    </nav>
    {notice && <div role="status" className="admin-toast">{notice}<button aria-label="알림 닫기" onClick={() => setNotice("")}><Icon name="close" size={14}/></button></div>}
  </>;
}
