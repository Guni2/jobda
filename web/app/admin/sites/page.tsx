"use client";
import { useEffect, useState } from "react";
import { admin } from "@/lib/api";
import type { PatternView, SiteView } from "@/lib/types";
import { AdminHeader } from "@/components/admin/AdminHeader";

export default function SitesPage() {
  const [sites, setSites] = useState<SiteView[]>([]);
  const [selected, setSelected] = useState<SiteView | null>(null);
  const [patterns, setPatterns] = useState<PatternView[]>([]);
  const [error, setError] = useState("");
  useEffect(() => {
    let active = true;
    admin.getSites().then(data => {if (active) setSites(data);}).catch(e => {if (active) setError(e instanceof Error ? e.message : "사이트 조회에 실패했어요.");});
    return () => {active = false;};
  }, []);
  useEffect(() => {
    let active = true;
    setPatterns([]);
    if (selected) admin.getPatterns(selected.id)
      .then(rows => { if (active) setPatterns(rows); })
      .catch(e => { if (active) setError(e instanceof Error ? e.message : "패턴을 불러오지 못했어요."); });
    return () => {active = false;};
  }, [selected]);
  return <div className="admin-app"><AdminHeader/><main className="admin-main"><div className="admin-title"><div><p>SOURCE MANAGEMENT</p><h1>사이트 관리</h1><span>목록별로 최대 3페이지를 수집하며, 같은 사이트에서 겹치는 공고는 한 번만 저장합니다.</span></div></div>
    {error && <p role="alert" className="admin-error">{error}</p>}
    <section className="admin-panel"><div className="table-scroll"><table className="sites-table"><thead><tr><th>사이트</th><th>수집 방식</th><th>목록 URL</th><th>수집 간격</th><th>목록당 최대 요청</th><th>상태</th><th/></tr></thead><tbody>{sites.map(site => <tr key={site.list_url}><td><strong>{site.name}</strong><small>{site.base_domain}</small></td><td><span className="state-label">{site.fetch_mode === "api" ? "API" : "크롤링"}</span></td><td className="site-url">{site.list_url}</td><td>{site.request_delay_sec}초</td><td>{site.max_requests_per_run}회</td><td><span className={`state-label ${site.enabled ? "done" : "waiting"}`}>{site.enabled ? "사용 중" : "사용 안 함"}</span>{!site.enabled && <small>{site.disabled_reason}</small>}</td><td><button className="admin-outline" onClick={() => {setSelected(site); setError("");}}>상세</button></td></tr>)}</tbody></table></div>{!sites.length && <p className="empty-state">등록된 사이트가 없습니다.</p>}</section>
    {selected && <section className="admin-panel site-editor"><div className="panel-heading"><h2>{selected.name} 설정</h2><button className="admin-outline" onClick={() => setSelected(null)}>닫기</button></div>
      <dl className="site-form-grid">{[
        ["도메인", selected.base_domain], ["목록 URL", selected.list_url],
        ["허용 이미지 도메인", selected.asset_domains?.join(", ") || "없음"],
        ["비활성 사유", selected.disabled_reason || "없음"], ["요청 간격", selected.request_delay_sec + "초"],
        ["실행당 최대 요청", selected.max_requests_per_run + "회"], ["캐시 TTL", selected.cache_ttl_hours + "시간"],
        ["수집 상태", selected.enabled ? "사용 중" : "사용 안 함"]
      ].map(([label,value]) => <div key={label}><dt>{label}</dt><dd style={{overflowWrap:"anywhere"}}>{value}</dd></div>)}</dl>
      <div className="patterns-readonly"><h3>활성 패턴 XPath <small>읽기 전용</small></h3>{patterns.length ? patterns.map(p => <div key={p.id}><h4>{p.page_type === "list" ? "목록" : "상세"} · v{p.version}</h4><dl>{Object.entries(p.fields).map(([name,xpath]) => <div key={name}><dt>{name}</dt><dd><code>{xpath}</code></dd></div>)}</dl></div>) : <p className="empty-state">등록된 활성 패턴이 없습니다.</p>}</div>
    </section>}
  </main></div>;
}
