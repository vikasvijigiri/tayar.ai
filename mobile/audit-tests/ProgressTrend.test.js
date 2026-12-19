import { recentDailyAccuracy } from "../src/domain/progressTrend";
test("recent accuracy groups recorded answers and keeps missing days unknown",()=>{
  const now=new Date(2026,11,19,18);
  const iso=(day)=>new Date(2026,11,day,12).toISOString();
  const result=recentDailyAccuracy([
    {created_at:iso(19),is_correct:true},
    {created_at:iso(19),is_correct:false},
    {created_at:iso(18),is_correct:true},
    {created_at:iso(1),is_correct:true},
    {created_at:null,is_correct:true},
    {created_at:"invalid",is_correct:true},
  ],now);
  expect(result).toHaveLength(7);
  expect(result[6].percent).toBe(50);
  expect(result[5].percent).toBe(100);
  expect(result[0].percent).toBeNull();
  expect(result.reduce((sum,day)=>sum+day.total,0)).toBe(3);
});
