"use client";
import { Fragment, useSyncExternalStore } from "react";
import type { Overview, Step, StepView } from "@/lib/types";
import { Icon } from "@/components/user/Icon";

const STEP_ICONS: Record<Step, string> = {crawl: "download", parse: "scan", refine: "sparkle", index: "database"};
export const STEP_LABELS: Record<Step, string> = {crawl: "상세 수집", parse: "파싱·OCR", refine: "LLM 정제", index: "임베딩·적재"};
const subscribe = (listener: () => void) => {
  const query = window.matchMedia("(prefers-reduced-motion: reduce)");
  query.addEventListener("change", listener);
  return () => query.removeEventListener("change", listener);
};
function metaLine(s: StepView) {
  if (s.step === "parse" && s.meta.body_status) {
    const counts = s.meta.body_status as Record<string, number>;
    return `텍스트 ${counts.text ?? 0} · OCR ${counts.ocr ?? 0} · 이미지 차단 ${counts.image_blocked ?? 0} · 빈 본문 ${counts.empty ?? 0}`;
  }
  if (s.step === "crawl" && s.status !== "waiting") return `중복 스킵 ${s.meta.duplicates ?? s.meta.unchanged ?? 0} · 실패 ${s.failed_count} · 건너뜀 ${s.skipped_count}`;
  if (s.step === "index") return `청크 ${s.meta.chunks ?? 0}개`;
  if (s.step === "refine") return s.cost_usd === null ? "실행 대기" : `비용 $${s.cost_usd.toFixed(4)}`;
  return s.status === "waiting" ? "실행 대기" : `실패 ${s.failed_count} · 건너뜀 ${s.skipped_count}`;
}
function passRate(s: StepView) {
  const denominator = s.in_count - (s.step === "crawl" && !s.meta.funnel ? Number(s.meta.duplicates ?? 0) + Number(s.meta.unchanged ?? 0) : 0);
  return denominator > 0 ? s.out_count/denominator*100 : s.step === "crawl" ? 100 : 0;
}
export function PipelineGraph({overview, selected, onSelect}: {overview: Overview; selected: Step; onSelect: (step: Step) => void}) {
  const reduced = useSyncExternalStore(subscribe, () => window.matchMedia("(prefers-reduced-motion: reduce)").matches, () => false);
  return <div className="pipeline-scroll"><div className="pipeline-graph">
    <div data-testid="pipeline-node" className="data-node"><div className="node-icon"><Icon name="briefcase" size={18}/></div><span>크롤링 데이터</span><strong>{overview.kpis.collected}<small>건</small></strong><p>{Object.entries(overview.by_site).map(([name,n]) => `${name} ${n}`).join(" · ") || "수집 기록 대기"}</p>{Object.entries(overview.disabled_sites ?? {}).map(([name,reason]) => <p key={name}>{name} 비활성{reason ? ` · ${reason}` : ""}</p>)}</div>
    {overview.steps.map((s, i) => <Fragment key={s.step}>
      <div className={`flow ${s.status}`} style={{animation: reduced ? "none" : undefined}}><span>›</span></div>
      <button data-testid="pipeline-node" className={`pipeline-node status-${s.status} ${selected === s.step ? "selected" : ""}`} onClick={() => onSelect(s.step)} aria-pressed={selected === s.step}>
        <div className="node-heading"><span className="node-number">0{i+1}</span><i className={`state-dot ${s.status}`}/></div>
        <h3><span className="step-icon"><Icon name={STEP_ICONS[s.step]} size={15}/></span>{STEP_LABELS[s.step]}</h3><div className="node-counts">{s.in_count}<span>→</span><strong>{s.out_count}</strong></div>
        <div className="pass-track"><span style={{width: `${Math.min(100, passRate(s))}%`}}/></div>
        <div className="node-rate">통과율 <span>{passRate(s).toFixed(0)}%</span></div><p>{metaLine(s)}</p>
      </button>
    </Fragment>)}
  </div></div>;
}
