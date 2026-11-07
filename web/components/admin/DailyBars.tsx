import type { DailyCount } from "@/lib/types";
export function DailyBars({daily, today}: {daily: DailyCount[]; today: string}) {
  const max = Math.max(1, ...daily.map(d => d.stored));
  const empty = daily.every(d => d.stored === 0);
  return <section className="admin-panel daily-panel"><div className="panel-heading"><div><span className="panel-eyebrow">DAILY TREND</span><h2>최근 7일 적재</h2></div><span className="chart-legend"><i/>DB 적재</span></div>
    <div className="daily-chart">
      <div className="daily-grid" aria-hidden="true"><span/><span/><span/><span/></div>
      {empty && <p className="daily-empty">최근 7일 동안 적재된 공고가 없어요.</p>}
      <div className="daily-bars">{daily.map(d => <div className={`daily-bar-column ${d.date === today ? "today" : ""}`} key={d.date}><span>{d.stored ? d.stored.toLocaleString() : ""}</span><div className="bar-space"><div className="bar" style={{height: `${d.stored ? Math.max(4, d.stored/max*100) : 0}%`}} title={`${d.date}: ${d.stored}건`}/></div><small>{d.date.slice(5).replace("-", ".")}{d.date === today ? " · 오늘" : ""}</small></div>)}</div>
    </div>
  </section>;
}
