"use client";
import { useEffect, useState } from "react";
import { admin } from "@/lib/api";
import type { Failure, StepView } from "@/lib/types";
import { STEP_LABELS } from "./PipelineGraph";

export function StepPanel({step, date, onRetry}: {step: StepView; date: string; onRetry: () => void}) {
  const [failures, setFailures] = useState<Failure[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<number | null>(null);
  useEffect(() => {
    let active = true;
    admin.getFailures(step.step, date).then(data => { if (active) {setFailures(data); setError("");} })
      .catch(e => {if (active) setError(e instanceof Error ? e.message : "실패 내역을 불러오지 못했어요.");});
    return () => {active = false;};
  }, [step.step, date, step.failed_count]);
  async function retry(rawId: number) {
    setBusy(rawId);
    try { await admin.retry(rawId); setFailures(failures.filter(f => f.raw_id !== rawId)); onRetry(); }
    catch (e) {setError(e instanceof Error ? e.message : "재시도하지 못했어요.");}
    finally {setBusy(null);}
  }
  return <section className="admin-panel step-panel">
    <div className="panel-heading"><div><span className="panel-eyebrow">STEP DETAIL</span><h2>{STEP_LABELS[step.step]}</h2></div><span className={`state-label ${step.status}`}>{step.status === "waiting" ? "대기" : step.status === "partial" ? "일부 실패" : "완료"}</span></div>
    <div className="step-metrics">{[["입력", step.in_count], ["출력", step.out_count], ["실패", step.failed_count], ["건너뜀", step.skipped_count], ...(step.step === "crawl" ? [["중복 스킵", Number(step.meta.duplicates ?? step.meta.unchanged ?? 0)]] : [])].map(([name, n]) => <div key={name}><span>{name}</span><strong>{n}</strong></div>)}</div>
    <div className="step-extra"><span>처리 시간 <b>{(step.duration_ms/1000).toFixed(2)}초</b></span>{step.cost_usd !== null && <span>LLM 비용 <b>$ {step.cost_usd.toFixed(4)}</b></span>}</div>
    {Object.keys(step.meta).length > 0 && <details className="step-meta"><summary>단계 메타데이터</summary><pre>{JSON.stringify(step.meta, null, 2)}</pre></details>}
    <div className="failure-heading"><h3>실패 건</h3><span>{failures.length}건</span></div>
    {error && <p role="alert" className="admin-error">{error}</p>}
    {failures.length ? <div className="failure-list">{failures.map(f => <div key={f.raw_id}><div><strong>{f.site} · {f.source_id}</strong><p>{f.error}</p></div><button onClick={() => retry(f.raw_id)} disabled={busy !== null}>{busy === f.raw_id ? "처리 중…" : "재시도"}</button></div>)}</div> : <p className="empty-state">이 단계에 재시도할 실패 건이 없어요.</p>}
  </section>;
}
