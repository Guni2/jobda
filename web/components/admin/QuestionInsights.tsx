import { useEffect, useState } from "react";
import { Figure, UsageCharts, type GuestUsage } from "./UsageCharts";

const services = [
  ["recommend","취업 공고 추천","#84adf0"], ["faq","서비스 안내","#51cca2"],
  ["smalltalk","일상 대화","#edb462"], ["other","미분류","#c59ae5"]
] as const;
type Day = {day:string;members?:number;guest?:number;unknown?:number} & Partial<Record<typeof services[number][0],number>>;
type Insights = {since:string|null; accounts:{alias:string;questions:number}[]; guests:number; unknown:number; total:number; recommend:number; other:number; daily:Day[]; keywords:{label:string; count:number}[]};

export function QuestionInsights({visits}: {visits:GuestUsage|null}) {
  const [data,setData] = useState<Insights|null>(null);
  const [error,setError] = useState(false);
  useEffect(()=>{
    const controller = new AbortController();
    async function load() {
      const response = await fetch("/api/admin/question-insights",{signal:controller.signal,cache:"no-store"});
      if (!response.ok) throw new Error();
      setData(await response.json());
    }
    load().catch(()=>{if (!controller.signal.aborted) setError(true);});
    return ()=>controller.abort();
  },[]);
  if (error) return <><p role="alert">질문 통계를 불러오지 못했어요.</p></>;
  if (!data) return <><p role="status">질문 통계를 불러오는 중…</p></>;
  const counts = [
    {label:"총 질문 건수",value:data.total}, {label:"취업 공고 추천 건수",value:data.recommend},
    {label:"미분류된 질문 건수",value:data.other}
  ];
  return <>
    <div className="question-kpis">{counts.map(item=><section className="admin-panel" key={item.label}>
      <h2>{item.label}</h2><strong>{item.value.toLocaleString("ko-KR")}건</strong><small>{data.since ?? "기록 없음"}부터 · 완료된 질문</small>
    </section>)}</div>
    {visits && <UsageCharts guests={visits} days={data.daily}/>}
    <div className="usage-charts">
      <Figure title="서비스 유형별 이용 추이 · 최근 7일" config={{type:"line",data:{
        labels:data.daily.map(row=>row.day.slice(5)),datasets:services.map(([key,label,color])=>({
          label,data:data.daily.map(row=>row[key]??0),borderColor:color,backgroundColor:color
        }))
      },options:{interaction:{mode:"index",intersect:false},scales:{y:{beginAtZero:true,ticks:{precision:0}}}}}}/>
      <Figure title="인기 질문 키워드 TOP 10 · 최근 7일" empty={!data.keywords.length} config={{
        type:"bar",data:{labels:data.keywords.map(k=>k.label),datasets:[{label:"키워드를 포함한 질문 수",data:data.keywords.map(k=>k.count),backgroundColor:"#51cca2"}]},
        options:{indexAxis:"y",scales:{x:{beginAtZero:true,ticks:{precision:0}},y:{ticks:{autoSkip:false}}}}
      }}/>
    </div>
  </>;
}

