import type { Reactions } from "@/lib/types";
function Empty() {return <p className="empty-state">아직 기록된 반응이 없어요.</p>;}
export function ReactionLists({data}: {data: Reactions}) {
  const total = data.feedback.up + data.feedback.down;
  const maxRoutes = Math.max(1, ...Object.values(data.routes));
  const routeNames: Record<string,string> = {recommend:"공고 추천", faq:"서비스 안내", smalltalk:"일상 대화", out_of_scope:"범위 밖 질문"};
  const fallbackNames: Record<string,string> = {low_confidence:"신뢰도 부족",error:"요청 오류",timeout:"시간 초과",invalid_response:"응답 형식 오류",unknown:"사유 미기록 (과거 기록)"};
  return <div className="reactions-grid">
    <section className="admin-panel"><div className="panel-heading"><h2>라우터 처리 현황</h2><span>Jev 시도 중 fallback {((data.router_fallback_rate ?? 0)*100).toFixed(1)}%</span></div>{data.routers?.length ? data.routers.map(r => <p className="feedback-note" key={r.router_name}><strong>{r.router_name}</strong> · {r.count}건 · 평균 {Math.round(r.avg_latency_ms)}ms</p>) : <Empty/>}
      {Object.entries(data.router_fallback_reasons ?? {}).map(([reason,count]) => <p className="feedback-note" key={reason}>{fallbackNames[reason] ?? "사유 미기록"} · {count}건</p>)}
    </section>
    <section className="admin-panel"><div className="panel-heading"><h2>많이 추천된 공고</h2><span>노출 기준</span></div>{data.top_recommended.length ? <ol className="reaction-list">{data.top_recommended.map((j,i) => <li key={j.id}><span className="rank">{String(i+1).padStart(2,"0")}</span><div><small>{j.company}</small><strong>{j.title}</strong></div><b>{j.count}<small>회</small></b></li>)}</ol> : <Empty/>}</section>
    <section className="admin-panel"><div className="panel-heading"><h2>많이 클릭된 공고</h2><span>원문 클릭 · CTR</span></div>{data.top_clicked.length ? <ol className="reaction-list">{data.top_clicked.map((j,i) => <li key={j.id}><span className="rank">{String(i+1).padStart(2,"0")}</span><div><small>{j.company}</small><strong>{j.title}</strong></div><b>{j.count}<small>회 · {(j.ctr*100).toFixed(1)}%</small></b></li>)}</ol> : <Empty/>}</section>
    <section className="admin-panel"><div className="panel-heading"><h2>추천 피드백</h2><span>{total}개 반응</span></div><div className="feedback-values"><span>좋아요 <strong>{data.feedback.up}</strong></span><span>아쉬워요 <strong>{data.feedback.down}</strong></span></div><div className="feedback-track"><div style={{width:`${total ? data.feedback.up/total*100 : 0}%`}}/></div><p className="feedback-note">{total ? `긍정 반응 ${(data.feedback.up/total*100).toFixed(1)}%` : "피드백을 기다리고 있어요."}</p></section>
    <section className="admin-panel"><div className="panel-heading"><h2>질문 유형</h2><span>라우트 분포</span></div>{Object.entries(data.routes).length ? Object.entries(data.routes).map(([route,n]) => <div className="route-row" key={route}><span>{routeNames[route] ?? route}</span><div><i style={{width:`${n/maxRoutes*100}%`}}/></div><b>{n}</b></div>) : <Empty/>}</section>
  </div>;
}
