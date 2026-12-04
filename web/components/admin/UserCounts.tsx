"use client";
import { useEffect, useState } from "react";

import Markdown from "react-markdown";

type Actor = {actor:string;alias:string;questions:number};
type Entry = {id:number; time:string; question:string; answer:string; router:string; jev_choice:string|null; fallback:string|null};
type Detail = {items:Entry[];next:number|null};
const labels:Record<string,string>={recommend:"취업 공고 추천",faq:"서비스 안내",smalltalk:"일상 대화",out_of_scope:"서비스 범위 밖",
  region_choice:"선택한 지역으로 공고 추천",jev:"오케스트레이터",llm:"LLM","jev→llm":"오케스트레이터 → LLM",low_confidence:"낮은 확신도",timeout:"시간 초과",invalid_response:"응답 형식 오류",error:"처리 오류"};
const label=(v:string)=>labels[v]??v;

function Questions({row}:{row:Actor}) {
  const [cursor,setCursor]=useState<number|null>(null);
  const [detail,setDetail]=useState<Detail>({items:[],next:null});
  const [state,setState]=useState<"loading"|"ready"|"locked"|"error">("loading");
  useEffect(()=>{
    const controller=new AbortController();
    async function load() {
      const query=new URLSearchParams({actor:row.actor});
      if(cursor!==null) query.set("before",String(cursor));
      const res=await fetch("/api/admin/user-questions?"+query,{cache:"no-store",signal:controller.signal});
      if(res.status===401){setDetail({items:[],next:null});setState("locked");return;}
      if(!res.ok) throw new Error();
      const page:Detail=await res.json();
      if(controller.signal.aborted)return;
      setDetail(prev=>({items:cursor===null?page.items:[...prev.items,...page.items],next:page.next}));
      setState("ready");
    }
    load().catch(()=>{if(!controller.signal.aborted)setState("error");});
    return ()=>controller.abort();
  },[row.actor,cursor]);
  return <section className="admin-panel"><div className="panel-heading"><h2>{row.alias} · 질문 기록</h2>
    {state==="ready" && <form method="post" action="/admin/logout"><button className="admin-outline">관리자 로그아웃</button></form>}</div>
    {state==="locked" && <a className="admin-outline" href="/admin/login" onClick={()=>sessionStorage.setItem("jobda.detailActor",row.actor)}>관리자로 로그인하고 열람</a>}
    {state==="error" && <p role="alert">질문 기록을 불러오지 못했어요.</p>}
    {state==="loading" && <p role="status">질문 기록을 불러오는 중…</p>}
    {state==="ready" && !detail.items.length && <p>기록된 질문이 없습니다.</p>}
    {detail.items.length>0 && <div className="member-stats"><table><thead><tr>
      {["시각 (한국 시간)","질문 원문","처리 경로","오케스트레이터 판단"].map(h=><th key={h}>{h}</th>)}</tr></thead><tbody>
      {detail.items.map(e=><tr key={e.id}><td>{new Date(e.time).toLocaleString("ko-KR",{timeZone:"Asia/Seoul"})}</td>
        <td style={{whiteSpace:"pre-wrap",minWidth:"14rem",overflowWrap:"anywhere"}}>{e.question}
          <details className="question-answer"><summary>답변 보기</summary>
            {e.answer?.trim() ? <div className="answer-text"><Markdown>{e.answer}</Markdown></div> : <p>저장된 답변이 없습니다.</p>}
          </details></td>
        <td>{label(e.router)}{e.fallback && <div>{label(e.fallback)}</div>}</td>
        <td>{e.jev_choice?label(e.jev_choice):e.router==="region_choice"?"사용자가 지역을 확정해 자동 처리":e.router==="llm"?"미사용":"판단 기록 없음"}</td></tr>)}</tbody></table></div>}
    {detail.next!==null && <button className="admin-outline" disabled={state==="loading"} onClick={()=>{setState("loading");setCursor(detail.next);}}>이전 질문 더 보기</button>}
  </section>;
}

export function UserCounts() {
  const [rows,setRows]=useState<Actor[]|null>(null);
  const [selected,setSelected]=useState("");
  const [error,setError]=useState(false);
  useEffect(()=>{
    const controller=new AbortController();
    async function load() {
      const res=await fetch("/api/admin/question-insights",{cache:"no-store",signal:controller.signal});
      if(!res.ok)throw new Error();
      const data=await res.json();
      setRows([...data.accounts,{actor:"guest",alias:"비회원 전체",questions:data.guests},
        ...(data.unknown?[{actor:"unknown",alias:"사용자 구분 미기록",questions:data.unknown}]:[])]);
      const pending=sessionStorage.getItem("jobda.detailActor");
      if(pending){setSelected(pending);sessionStorage.removeItem("jobda.detailActor");}
    }
    load().catch(()=>{if(!controller.signal.aborted)setError(true);});
    return ()=>controller.abort();
  },[]);
  const row=rows?.find(r=>r.actor===selected);
  return <>{error?<p role="alert">집계 조회에 실패했습니다.</p>:!rows?<p role="status">불러오는 중…</p>:
    <section className="admin-panel"><div className="member-stats"><table><thead><tr><th>사용자</th><th>누적 질문 수</th></tr></thead>
    <tbody>{rows.map(r=><tr key={r.actor} style={{cursor:"pointer"}} onClick={()=>setSelected(r.actor)}>
      <th scope="row"><button className="admin-outline" aria-pressed={selected===r.actor} onClick={()=>setSelected(r.actor)}>{r.alias}</button></th><td>{r.questions.toLocaleString("ko-KR")}건</td>
    </tr>)}</tbody></table></div></section>}
    {row && <Questions key={row.actor} row={row}/>}</>;
}


