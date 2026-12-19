import type { AttemptHistoryItem } from "./contracts";

const labels=["Sun","Mon","Tue","Wed","Thu","Fri","Sat"];
const localDate=(d:Date)=>[d.getFullYear(),String(d.getMonth()+1).padStart(2,"0"),String(d.getDate()).padStart(2,"0")].join("-");

/** Accuracy of the supplied recent sample, grouped by local calendar day. No missing data is fabricated. */
export function recentDailyAccuracy(attempts:AttemptHistoryItem[],now:Date) {
  const days=Array.from({length:7},(_,i)=>{
    const day=new Date(now.getFullYear(),now.getMonth(),now.getDate()-6+i);
    return {date:localDate(day),label:labels[day.getDay()],total:0,correct:0,percent:null as number|null};
  });
  const byDate=new Map(days.map(day=>[day.date,day]));
  for (const attempt of attempts) {
    if (!attempt.created_at) continue;
    const date=new Date(attempt.created_at);
    if (!Number.isFinite(date.getTime())||date.getTime()>now.getTime()) continue;
    const day=byDate.get(localDate(date));
    if (day) { day.total++; if (attempt.is_correct) day.correct++; }
  }
  return days.map(day=>({...day,percent:day.total?Math.round(100*day.correct/day.total):null}));
}
