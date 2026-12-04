"use client";
import { useCallback, useEffect, useState } from "react";
import { admin } from "@/lib/api";
import type { Overview, Step } from "@/lib/types";
import { AdminHeader } from "@/components/admin/AdminHeader";
import { KpiRow } from "@/components/admin/KpiRow";
import { PipelineGraph } from "@/components/admin/PipelineGraph";
import { StepPanel } from "@/components/admin/StepPanel";
import { DailyBars } from "@/components/admin/DailyBars";

export default function AdminPage() {
  const [date, setDate] = useState(() => new Date().toLocaleDateString("sv-SE", {timeZone:"Asia/Seoul"}));
  const [data, setData] = useState<Overview | null>(null);
  const [selected, setSelected] = useState<Step>("crawl");
  const [error, setError] = useState("");
  const refresh = useCallback(async () => {
    try {setData(await admin.getOverview(date)); setError("");}
    catch (e) {setError(e instanceof Error ? e.message : "관제 데이터를 불러오지 못했어요.");}
  }, [date]);
  useEffect(() => {
    let active = true;
    let timer: ReturnType<typeof setInterval> | undefined;
    async function load() {
      try {const next = await admin.getOverview(date); if (active) {setData(next); setError("");}}
      catch (e) {if (active) setError(e instanceof Error ? e.message : "연결을 확인해 주세요.");}
    }
    function visibility() {
      if (timer) clearInterval(timer);
      if (!document.hidden) {void load(); timer = setInterval(() => void load(), 5000);}
    }
    visibility();
    document.addEventListener("visibilitychange", visibility);
    return () => {active = false; if (timer) clearInterval(timer); document.removeEventListener("visibilitychange", visibility);};
  }, [date]);
  const step = data?.steps.find(s => s.step === selected);
  return <div className="admin-app"><AdminHeader lastRun={data?.last_run}/>
    <main className="admin-main"><div className="admin-title"><div><p>PIPELINE WORKSPACE</p><h1>파이프라인 관제</h1><span>매일 08:00 · 10:00 · 12:00 · 14:00 · 16:00 · 18:00에 수집합니다 (한국 시간).</span></div><div className="date-control"><span className="polling-label"><i/>5초마다 갱신</span><input aria-label="조회 날짜" type="date" value={date} onChange={e => setDate(e.target.value)}/></div></div>
      {error && <p role="alert" className="admin-error">{error}</p>}
      {data ? <><KpiRow overview={data}/><section className="admin-panel pipeline-panel"><div className="panel-heading"><div><span className="panel-eyebrow">DATA FLOW</span><h2>데이터 파이프라인</h2></div><div className="graph-legend"><span><i className="state-dot done"/>완료</span><span><i className="state-dot partial"/>일부 실패</span><span><i className="state-dot waiting"/>대기</span></div></div><PipelineGraph overview={data} selected={selected} onSelect={setSelected}/></section>
      <div className="admin-bottom-grid">{step && <StepPanel key={date + selected + step.failed_count} step={step} date={date} onRetry={refresh}/>}<DailyBars daily={data.daily} today={data.date}/></div></> : <div className="admin-loading" role="status">관제 데이터를 불러오는 중…</div>}
    </main>
  </div>;
}
