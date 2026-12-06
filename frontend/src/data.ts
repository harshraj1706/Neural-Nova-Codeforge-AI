export type Dataset = { id:string; seed:number; count:number; created_at:string; version:string; task_count:number; scene_ids:string[] };
export type Scene = { id:string; seed:number; layout:string; image_url:string };
export type Task = { id:string; scene_id:string; seed:number; image_url:string; instruction:string; expected:unknown; category:string; difficulty:string; derivation:unknown; evidence:unknown; format:string };
export type Run = { id:string; dataset_id:string; models:string[]; status:string; created_at:string; task_ids:string[]; mode:string; completed:number; total:number };
export type Row = { model:string; task_id:string; scene_id:string; instruction:string; expected:unknown; prediction:unknown; correct:boolean; latency_ms:number; tokens:number|null; error:string|null; timestamp:string; category:string; difficulty:string; mode:string; run_id:string };
export type Model = {model:string; provider:string; available:boolean; detail:string; rate_limits?:Record<string,number>};
export type State = { datasets:Dataset[]; scenes:Scene[]; tasks:Task[]; runs:Run[]; rows:Row[]; settings:Record<string,unknown> };
export type Filter = {model:string; category:string; run:string};
export const allFilters = {model:'',category:'',run:''};
export function filtered(rows:Row[], f:Filter) {
  return rows.filter(r=>(!f.run || f.run===r.run_id) && (!f.category || f.category===r.category) && (!f.model || f.model===r.model));
}
export function stats(rows:Row[]) {
  const n=rows.length;
  return {n, correct:rows.filter(r=>r.correct).length, errors:rows.filter(r=>r.error).length,
    accuracy:n?rows.filter(r=>r.correct).length/n:null,
    latency:n?rows.reduce((v,r)=>v+r.latency_ms,0)/n:null};
}
export function matched(rows:Row[], run:Run, category:string) {
  const cohort=rows.filter(r=>r.run_id===run.id);
  // Require a complete run and exactly the designated tasks for every model.
  if (!run.task_ids.length || !run.models.every(model=>{
    const subset=cohort.filter(r=>r.model===model);
    const ids=new Set(subset.map(r=>r.task_id));
    return subset.length===run.task_ids.length && run.task_ids.every(id=>ids.has(id));
  })) return [];
  return cohort.filter(r=>!category || r.category===category);
}
export function groups<T>(items:T[], key:(item:T)=>string) {
  const result=new Map<string,T[]>();
  for(const item of items) { const k=key(item); if(!result.has(k))result.set(k,[]);result.get(k)!.push(item); }
  return [...result.entries()];
}
export const uniq=(values:string[])=>[...new Set(values)].sort();
export const readable=(s:string)=>s.replaceAll('_',' ').replaceAll('-',' ');
export const pct=(v:number|null)=>v===null?'—':Math.round(v*100)+'%';
export const ms=(v:number|null)=>v===null?'—':v>=1000?(v/1000).toFixed(1)+' s':Math.round(v)+' ms';
export const show=(v:unknown)=>typeof v==='string'?v:JSON.stringify(v)??'—';
export function date(s:string) { const d=new Date(s);return Number.isNaN(+d)?s:d.toLocaleString(undefined,{month:'short',day:'numeric',hour:'2-digit',minute:'2-digit'}); }
export async function api<T>(url:string, payload?:unknown):Promise<T> {
  const res=await fetch(url,payload===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(payload)});
  if(!res.ok) { const data=await res.json().catch(()=>({}));throw Error(typeof data.detail==='string'?data.detail:'Request failed (HTTP '+res.status+').'); }
  return res.json();
}
