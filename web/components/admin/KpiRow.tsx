import type { Overview } from "@/lib/types";
export function KpiRow({overview}: {overview: Overview}) {
  const k = overview.kpis;
  const items = [["새로 수집", k.collected, "개"], ["정제 완료", k.refined, "개"], ["DB 적재", k.stored, "개"], ["실패", k.failed, "개"], ["검색 가능 공고", k.searchable, "개"]] as const;
  return <div className="kpi-row">{items.map(([label, value, unit], i) => <section className={`kpi ${i === 3 ? "failure-kpi" : ""}`} key={label}><p>{label}<span>↗</span></p><div>{value.toLocaleString()}<small>{unit}</small></div>
    <footer>{i === 0 ? Object.entries(overview.by_site).map(([site,n]) => `${site} ${n}`).join(" · ") || "오늘 수집 기록 없음" : i === 4 ? `전체 ${k.total_jobs.toLocaleString()}개 공고` : i === 3 ? "단계별 실패 합계" : "선택한 날짜 기준"}</footer>
  </section>)}</div>;
}
