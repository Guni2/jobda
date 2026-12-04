"use client";
import { useEffect, useState } from "react";
import { AdminHeader } from "@/components/admin/AdminHeader";

import { QuestionInsights } from "@/components/admin/QuestionInsights";
import type { GuestUsage } from "@/components/admin/UsageCharts";

export default function MembersPage() {
  const [guests, setGuests] = useState<GuestUsage | null>(null);
  const [error, setError] = useState(false);
  useEffect(() => {
    const controller = new AbortController();
    async function load() {
      const guestResult = await fetch("/api/admin/guest-stats",{cache:"no-store",signal:controller.signal});
      if (!guestResult.ok) throw new Error();
      setGuests(await guestResult.json());
    }
    load().catch(() => {if (!controller.signal.aborted) setError(true);});
    return () => controller.abort();
  }, []);
  return <div className="admin-app"><AdminHeader/><main className="admin-main">
    <div className="admin-title"><div><h1>통계</h1>
      <span>한국 시간 기준입니다. 비회원 질문 시도 비율은 최근 7일 방문 브라우저 중 질문을 시도한 비율입니다.</span>
    </div></div>
    {error && <p role="alert">비회원 방문 통계를 불러오지 못했어요.</p>}
    <QuestionInsights visits={guests}/></main></div>;
}
