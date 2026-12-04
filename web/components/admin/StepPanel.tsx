"use client";
import { useEffect, useState } from "react";
import { admin } from "@/lib/api";
import type { Failure, StepView } from "@/lib/types";
import { STEP_LABELS } from "./PipelineGraph";

interface CrawlFailure { run_id: number; started_at: string | null; site: string; reason: string; count: number; source_id: string | null }

function CrawlFailures({step}: {step: StepView}) {
  const history = [...((step.meta.failure_history ?? []) as CrawlFailure[])].sort((a,b) => b.run_id - a.run_id);
  return <>
    <div className="failure-heading"><h3>수집 실패 내역</h3><span>{step.failed_count}건</span></div>
    <div className="failure-list">{history.map((f,i) => <div key={i}><div>
      <strong>{f.started_at && new Date(f.started_at).toLocaleTimeString("ko-KR",{timeZone:"Asia/Seoul",hour:"2-digit",minute:"2-digit",hour12:false})} · 실행 #{f.run_id} · {f.site}{f.source_id && " · 공고 " + f.source_id}</strong>
      <p>{f.reason === "ApiKeyMissing" ? "당시 API 수집 키 누락" : f.reason}</p>
    </div><span>{f.count}건</span></div>)}</div>
    {!step.failed_count && <p className="empty-state">이 날짜에 수집 실패가 없습니다.</p>}
  </>;
}

export function StepPanel({step, date, onRetry}: {step: StepView; date: string; onRetry: () => void}) {
  const [failures, setFailures] = useState<Failure[] | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState<number | null>(null);
  useEffect(() => {
    if (step.step === "crawl") return;
    let active = true;
    admin.getFailures(step.step, date).then(data => { if (active) {setFailures(data); setError("");} })
      .catch(e => {if (active) setError(e instanceof Error ? e.message : "실패 내역을 불러오지 못했어요.");});
    return () => {active = false;};
  }, [step.step, date, step.failed_count]);
  async function retry(rawId: number) {
    setBusy(rawId);
    try { await admin.retry(rawId); setFailures(current => current?.filter(f => f.raw_id !== rawId) ?? null); onRetry(); }
    catch (e) {setError(e instanceof Error ? e.message : "재시도하지 못했어요.");}
    finally {setBusy(null);}
  }
  return <section className="admin-panel step-panel">
    <div className="panel-heading"><div><span className="panel-eyebrow">STEP DETAIL</span><h2>{STEP_LABELS[step.step]}</h2></div><span className={`state-label ${step.status}`}>{step.status === "waiting" ? "대기" : step.status === "partial" ? "일부 실패" : "완료"}</span></div>
    <div className="step-metrics">{[["입력", step.in_count], ["출력", step.out_count], ["실패", step.failed_count], ["건너뜀", step.skipped_count], ...(step.step === "crawl" ? [["중복 스킵", Number(step.meta.duplicates ?? step.meta.unchanged ?? 0)]] : [])].map(([name, n]) => <div key={name}><span>{name}</span><strong>{n}</strong></div>)}</div>
    <div className="step-extra"><span>처리 시간 <b>{(step.duration_ms/1000).toFixed(2)}초</b></span>{step.cost_usd !== null && <span>LLM 비용 <b>$ {step.cost_usd.toFixed(4)}</b></span>}</div>
    {Object.keys(step.meta).length > 0 && <details className="step-meta"><summary>단계 메타데이터</summary><pre>{JSON.stringify(step.meta, null, 2)}</pre></details>}
    {step.step === "crawl" ? <CrawlFailures step={step}/> : <>
    <div className="failure-heading"><h3>공고별 실패 기록</h3>{failures !== null && <span>{failures.length}건</span>}</div>
    {error && <p role="alert" className="admin-error">{error}</p>}
    {failures === null ? (!error && <p className="empty-state">기록을 불러오는 중…</p>) : failures.length ? <div className="failure-list">{failures.map(f => <div key={f.raw_id}><div><strong>{f.site} · {f.source_id}</strong><p>{f.error}</p></div>{process.env.NODE_ENV !== "production" && <button onClick={() => retry(f.raw_id)} disabled={busy !== null}>{busy === f.raw_id ? "처리 중…" : "재시도"}</button>}</div>)}</div> : <p className="empty-state">{step.failed_count > 0 ? `단계에서 실패 ${step.failed_count}건이 집계됐습니다. 이 날짜에 이 단계의 실패 상태로 남아 있는 공고 기록은 없습니다.` : "이 단계에 기록된 공고별 실패가 없습니다."}</p>}
    </>}
  </section>;
}
