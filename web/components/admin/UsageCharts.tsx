import { useEffect, useRef } from "react";
import Chart from "chart.js/auto";
import type { ChartConfiguration } from "chart.js";

export type GuestUsage = {
  totals:{visitors:number; attempts:number};

};

const blue = "#84adf0", mint = "#51cca2", grid = "#303843";
const axes = {
  x:{ticks:{color:"#bac8dc"},grid:{display:false}},
  y:{beginAtZero:true,ticks:{precision:0,color:"#bac8dc"},grid:{color:grid}}
};
export function Figure({title, config, empty, height=250}:{
  title:string; config:ChartConfiguration; empty?:boolean; height?:number
}) {
  const ref=useRef<HTMLCanvasElement>(null);
  useEffect(()=>{
    if (!ref.current || empty) return;
    const chart=new Chart(ref.current,{
      ...config,options:{responsive:true,maintainAspectRatio:false,animation:false,color:"#c4cddd",...config.options}
    });
    return ()=>chart.destroy();
  },[config,empty]);
  const labels=config.data.labels ?? [];
  return <section className="admin-panel usage-chart"><h2>{title}</h2>
    {empty ? <p className="empty-state">집계된 기록이 없습니다.</p> : <>
      <div className="usage-scroll"><div style={{height,position:"relative"}}><canvas ref={ref} role="img" aria-label={title}/></div></div>
      <details><summary>수치 보기</summary><div className="member-stats"><table><thead><tr><th>항목</th>
      {config.data.datasets.map(d=><th key={d.label}>{d.label}</th>)}</tr></thead><tbody>
      {labels.map((label,i)=><tr key={i}><th scope="row">{String(label)}</th>{config.data.datasets.map(d=><td key={d.label}>{String(d.data[i])}</td>)}</tr>)}
      </tbody></table></div></details></>}
  </section>;
}

export function UsageCharts({guests,days}:{guests:GuestUsage;days:{day:string;members?:number;guest?:number;unknown?:number}[]}) {
  const guestsTotal=guests.totals.visitors;
  const attempts=guests.totals.attempts;
  return <div className="usage-charts">
    <Figure title="최근 7일 질문 수" config={{type:"line",data:{labels:days.map(d=>d.day.slice(5)),datasets:[
      {label:"회원",data:days.map(d=>d.members??0),borderColor:blue,backgroundColor:blue},
      {label:"비회원",data:days.map(d=>d.guest??0),borderColor:mint,backgroundColor:mint,borderDash:[5,4],pointStyle:"triangle"},
      {label:"사용자 구분 미기록",data:days.map(d=>d.unknown??0),borderColor:"#a29ba9",borderDash:[2,4]}
    ]},options:{scales:axes,interaction:{mode:"index",intersect:false}}}}/>
    <Figure title={guestsTotal ? "비회원 질문 시도 비율 · "+Math.round(100*attempts/guestsTotal)+"%" : "비회원 질문 시도 비율"} empty={!guestsTotal} config={{type:"pie",data:{labels:["질문 시도","방문만 함"],datasets:[
      {label:"브라우저 수",data:[attempts,guestsTotal-attempts],backgroundColor:[mint,"#546075"],borderColor:"#191d25"}
    ]}}}/>
  </div>;
}

