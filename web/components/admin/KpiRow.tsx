import type { Overview } from "@/lib/types";
import { Icon } from "@/components/user/Icon";

export function KpiRow({overview}: {overview: Overview}) {
  const k = overview.kpis;
  const sites = Object.entries(overview.by_site).map(([site, n]) => `${site} ${n}`).join(" · ");
  const items = [
    {label: "새로 수집", value: k.collected, icon: "download", tone: "accent", note: sites || "오늘 수집 기록 없음"},
    {label: "정제 완료", value: k.refined, icon: "sparkle", tone: "accent", note: "선택한 날짜 기준"},
    {label: "DB 적재", value: k.stored, icon: "database", tone: "good", note: "선택한 날짜 기준"},
    {label: "실패", value: k.failed, icon: "alert", tone: k.failed ? "warn" : "muted", note: "단계별 실패 합계"},
    {label: "검색 가능 공고", value: k.searchable, icon: "search", tone: "accent", note: `전체 ${k.total_jobs.toLocaleString()}개 공고`},
  ];
  return <div className="kpi-row">{items.map(item => <section className={`kpi tone-${item.tone} ${item.label === "실패" ? "failure-kpi" : ""}`} key={item.label}>
    <p><span className="kpi-icon"><Icon name={item.icon} size={15}/></span>{item.label}</p>
    <div>{item.value.toLocaleString()}<small>개</small></div>
    <footer>{item.note}</footer>
  </section>)}</div>;
}
