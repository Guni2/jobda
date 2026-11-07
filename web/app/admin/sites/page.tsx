"use client";
import { useEffect, useState } from "react";
import { admin } from "@/lib/api";
import type { PatternView, SiteIn, SiteView } from "@/lib/types";
import { AdminHeader } from "@/components/admin/AdminHeader";

const NEW_SITE: SiteIn = {name:"", base_domain:"", asset_domains:[], list_url:"", enabled:false, disabled_reason:null, request_delay_sec:3, max_requests_per_run:100, cache_ttl_hours:24};
export default function SitesPage() {
  const [sites, setSites] = useState<SiteView[]>([]);
  const [editing, setEditing] = useState<(SiteIn & {id?:number}) | null>(null);
  const [patterns, setPatterns] = useState<PatternView[]>([]);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    let active = true;
    admin.getSites().then(data => {if (active) setSites(data);}).catch(e => {if (active) setError(e instanceof Error ? e.message : "사이트 조회에 실패했어요.");});
    return () => {active = false;};
  }, []);
  async function edit(site: SiteView) {
    const {id, name, base_domain, asset_domains, list_url, enabled, disabled_reason, request_delay_sec, max_requests_per_run, cache_ttl_hours} = site;
    setEditing({id, name, base_domain, asset_domains: asset_domains ?? [], list_url, enabled, disabled_reason, request_delay_sec, max_requests_per_run, cache_ttl_hours});
    setPatterns([]);
    try {setPatterns(await admin.getPatterns(id)); setError("");} catch (e) {setError(e instanceof Error ? e.message : "패턴을 불러오지 못했어요.");}
  }
  async function save(e: React.FormEvent) {
    e.preventDefault(); if (!editing) return;
    setBusy(true);
    try {await admin.saveSite(editing); setSites(await admin.getSites()); setEditing(null); setPatterns([]); setError("");}
    catch(e) {setError(e instanceof Error ? e.message : "저장하지 못했어요.");}
    finally {setBusy(false);}
  }
  function field(key: keyof SiteIn, value: string | number | boolean | string[]) {
    setEditing(current => current ? {...current, [key]:value} : null);
  }
  return <div className="admin-app"><AdminHeader/><main className="admin-main"><div className="admin-title"><div><p>SOURCE MANAGEMENT</p><h1>사이트 관리</h1><span>등록한 사이트의 수집 설정과 활성 패턴을 확인하세요.</span></div><button className="admin-primary" onClick={() => {setEditing({...NEW_SITE}); setPatterns([]);}}>사이트 추가</button></div>
    {error && <p role="alert" className="admin-error">{error}</p>}
    <section className="admin-panel"><div className="table-scroll"><table className="sites-table"><thead><tr><th>사이트</th><th>수집 방식</th><th>목록 URL</th><th>수집 간격</th><th>최대 요청</th><th>상태</th><th/></tr></thead><tbody>{sites.map(site => <tr key={site.id}><td><strong>{site.name}</strong><small>{site.base_domain}</small></td><td><span className="state-label">{site.fetch_mode === "api" ? "API" : "크롤링"}</span></td><td className="site-url">{site.list_url}</td><td>{site.request_delay_sec}초</td><td>{site.max_requests_per_run}회</td><td><span className={`state-label ${site.enabled ? "done" : "waiting"}`}>{site.enabled ? "사용 중" : "사용 안 함"}</span>{!site.enabled && <small>{site.disabled_reason}</small>}</td><td><button className="admin-outline" onClick={() => edit(site)}>편집</button></td></tr>)}</tbody></table></div>{!sites.length && <p className="empty-state">등록된 사이트가 없습니다.</p>}</section>
    {editing && <section className="admin-panel site-editor"><div className="panel-heading"><h2>{editing.id ? "사이트 설정 편집" : "사이트 추가"}</h2><button className="admin-outline" onClick={() => setEditing(null)}>닫기</button></div>
      <form onSubmit={save}><div className="site-form-grid">{[["name","이름"],["base_domain","도메인"],["list_url","목록 URL"]].map(([key,label]) => <label key={key}>{label}<input required type={key === "list_url" ? "url" : "text"} value={String(editing[key as keyof SiteIn])} onChange={e => field(key as keyof SiteIn,e.target.value)}/></label>)}
        <label>허용 이미지 도메인 (쉼표로 구분)<input key={editing.id ?? "new"} defaultValue={editing.asset_domains.join(", ")} onChange={e => field("asset_domains",e.target.value.split(",").map(v => v.trim()).filter(Boolean))}/></label>
        <label>비활성 사유<input value={editing.disabled_reason ?? ""} onChange={e => field("disabled_reason",e.target.value)}/></label>
        <label>요청 간격 (초)<input type="number" min={3} step={0.1} required value={editing.request_delay_sec} onChange={e => field("request_delay_sec",Number(e.target.value))}/></label>
        <label>실행당 최대 요청<input type="number" min={1} max={100} required value={editing.max_requests_per_run} onChange={e => field("max_requests_per_run",Number(e.target.value))}/></label>
        <label>캐시 TTL (시간)<input type="number" min={1} required value={editing.cache_ttl_hours} onChange={e => field("cache_ttl_hours",Number(e.target.value))}/></label>
      </div><div className="site-form-footer"><label><input type="checkbox" checked={editing.enabled} onChange={e => field("enabled",e.target.checked)}/> 수집 사용</label><button className="admin-primary" type="submit" disabled={busy}>{busy ? "저장 중…" : "설정 저장"}</button></div></form>
      <div className="patterns-readonly"><h3>활성 패턴 XPath <small>읽기 전용</small></h3>{patterns.length ? patterns.map(p => <div key={p.id}><h4>{p.page_type === "list" ? "목록" : "상세"} · v{p.version}</h4><dl>{Object.entries(p.fields).map(([name,xpath]) => <div key={name}><dt>{name}</dt><dd><code>{xpath}</code></dd></div>)}</dl></div>) : <p className="empty-state">등록된 활성 패턴이 없습니다.</p>}</div>
    </section>}
  </main></div>;
}
