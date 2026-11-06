"use client";
import { useEffect, useState } from "react";
import { admin } from "@/lib/api";
import type { Reactions } from "@/lib/types";
import { AdminHeader } from "@/components/admin/AdminHeader";
import { ReactionLists } from "@/components/admin/ReactionLists";

export default function ReactionsPage() {
  const [days, setDays] = useState(7);
  const [data, setData] = useState<Reactions | null>(null);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    admin.getReactions(days).then(next => {if (active) {setData(next); setError("");}})
      .catch(e => {if (active) setError(e instanceof Error ? e.message : "반응을 불러오지 못했어요.");});
    return () => {active = false;};
  }, [days]);
  return <div className="admin-app"><AdminHeader/><main className="admin-main"><div className="admin-title"><div><p>USER INSIGHTS</p><h1>사용자 반응</h1><span>공고를 찾는 대화와 그다음 행동을 살펴보세요.</span></div><div className="period-tabs">{[7,30].map(n => <button aria-pressed={days === n} onClick={() => setDays(n)} key={n}>최근 {n}일</button>)}</div></div>{error && <p role="alert" className="admin-error">{error}</p>}{data ? <ReactionLists data={data}/> : <p className="admin-loading">사용자 반응을 불러오는 중…</p>}</main></div>;
}
