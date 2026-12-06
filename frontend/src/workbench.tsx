import {useEffect,useState,type FormEvent} from 'react';
import {Activity, ArrowRight, Box, Check, ClipboardList, Database, Download, FileText, FlaskConical, Focus, Grid2X2, Layers3, ListFilter, Play, ScanEye, Search, SlidersHorizontal, Timer, TriangleAlert} from 'lucide-react';
import {api,date,filtered,groups,matched,ms,pct,readable,show,stats,uniq,allFilters,type State,type Scene,type Task,type Run,type Model,type Row,type Filter} from './data';
import {Bars,Button,Empty,Field,LinkBtn,Metric,Modal,Panel,RunTable,SceneView,Tag} from './ui';

export type Nav=(page:string)=>void;
type Act=(key:string,work:()=>Promise<unknown>,success:string)=>Promise<void>;
type Props={data:State;go:Nav;act:Act;busy:string;models:Model[];run:string;openRun:(r:Run)=>void};

export function Overview({data,go,openRun}:Props){
 const live=data.rows.filter(r=>r.mode==='live');
 const counts=stats(live);
 const categories=groups(data.tasks,t=>t.category).sort((a,b)=>b[1].length-a[1].length);
 const d=data.datasets[0], pool=d?data.scenes.filter(s=>d.scene_ids.includes(s.id)):data.scenes;
 return <>
 <div className="metrics">
 <Metric title="Generated scenes" value={data.scenes.length} note={data.datasets.length+' datasets'} icon={Grid2X2} tone="mint"/>
 <Metric title="Validated tasks" value={data.tasks.length} note={categories.length+' categories'} icon={Layers3} tone="amber"/>
 <Metric title="Completed runs" value={data.runs.filter(r=>/complete|finish/.test(r.status)).length} note={data.rows.length+' recorded attempts'} icon={FlaskConical} tone="blue"/>
 <Metric title="Live accuracy" value={pct(counts.accuracy)} note={counts.n+' live attempts'} icon={Focus} tone="violet"/>
 </div>
 <div className="overview-grid"><Panel title="Scene inspector" icon={ScanEye} extra={<Tag text="Traffic intersections" tone="green"/>}><SceneView scenes={pool}/></Panel>
 <Panel title="Task coverage" icon={Layers3} extra={<span className="micro">{categories.length} CATEGORIES</span>}>
 <p className="explain">Validated tasks by visual reasoning category.</p>
 {categories.length?<div className="bars coverage">{categories.map(([c,ts],i)=><div className="bar-item" key={c}><div><span>{readable(c)}</span><b>{ts.length}</b></div><div className="bar-track"><i style={{width:ts.length/categories[0][1].length*100+'%',background:['#93e1c2','#e8b75c','#88afdc','#b5a8dc'][i%4]}}/></div></div>)}</div>:<Empty>Generate tasks to inspect coverage.</Empty>}
 <footer className="panel-foot"><LinkBtn onClick={()=>go('explorer')}>Explore tasks</LinkBtn></footer></Panel></div>
 <Panel title="Recent evaluations" icon={Activity} extra={<LinkBtn onClick={()=>go('reports')}>All runs</LinkBtn>}><RunTable runs={data.runs.slice(0,5)} select={openRun}/></Panel></>
}

export function Datasets({data,act,busy,go}:Props){
 const [seed,setSeed]=useState(1042),[count,setCount]=useState(12),[picked,choose]=useState('');
 const ds=data.datasets.find(d=>d.id===picked)??data.datasets[0];
 async function submit(e:FormEvent){e.preventDefault();await act('dataset',async()=>{const r=await api<{id?:string}>('/api/datasets',{seed,count});choose(r.id||'')},'Dataset generated. Use Task Factory to create its tasks.')}
 return <div className="form-grid"><div className="stack"><Panel title="Generation parameters" icon={SlidersHorizontal}><form className="body form" onSubmit={submit}><Field name="Starting seed"><input type="number" min="0" max="2147483000" required value={seed} onChange={e=>setSeed(+e.target.value)}/></Field>
 <Field name="Number of scenes"><input type="number" min="1" max="100" required value={count} onChange={e=>setCount(+e.target.value)}/></Field><p className="hint">A seed reproduces the same geometry, signal states and vehicle placement.</p><button className="btn primary" disabled={!!busy}><Grid2X2 size={16}/>{busy==='dataset'?'Rendering…':'Generate dataset'}</button></form></Panel>
 <Panel title="Dataset library" icon={Database}><div className="list">{data.datasets.map(d=><button key={d.id} className={'list-item '+(ds?.id===d.id?'picked':'')} onClick={()=>choose(d.id)}><strong>{d.id}</strong><small>{d.count} scenes · Seed {d.seed} · {d.task_count} tasks</small></button>)}{!ds&&<Empty>Your generated datasets will appear here.</Empty>}</div></Panel></div>
 <Panel title="Scene preview" icon={ScanEye} extra={<Tag text={ds?.version||'PNG'}/>}><SceneView key={ds?.id} scenes={data.scenes.filter(s=>ds?.scene_ids.includes(s.id))}/>{ds&&<footer className="panel-foot"><LinkBtn onClick={()=>go('factory')}>Open Task Factory</LinkBtn></footer>}</Panel></div>
}

export function Factory({data,busy,act,go}:Props){
 const [selected,setSelected]=useState('');
 const ds=data.datasets.find(d=>d.id===selected)??data.datasets[0];
 const tasks=data.tasks.filter(t=>ds?.scene_ids.includes(t.scene_id));
 return <div className="form-grid"><Panel title="Task generation" icon={Layers3}><div className="body form"><Field name="Source dataset"><select value={ds?.id||''} onChange={e=>setSelected(e.target.value)}>{data.datasets.map(d=><option key={d.id}>{d.id}</option>)}</select></Field><div className="facts"><div>Source scenes<b>{ds?.count??0}</b></div><div>Validated tasks<b>{tasks.length}</b></div></div>
 <p className="hint">Questions and reference answers are derived from scene geometry and rules. The factory checks the supporting evidence before accepting a task.</p>
 <Button primary disabled={!ds||!!busy} onClick={()=>act('factory',()=>api('/api/datasets/'+encodeURIComponent(ds.id)+'/tasks',{}),'Task generation complete. Validated tasks are available in Task Explorer.')}><Layers3 size={15}/>{busy==='factory'?'Validating…':'Generate & validate'}</Button></div></Panel>
 <Panel title="Validated task inventory" icon={ClipboardList} extra={<LinkBtn onClick={()=>go('explorer')}>Explore</LinkBtn>}>{tasks.length?<div className="body">{groups(tasks,t=>t.category).map(([name,list])=><div className="inventory" key={name}><span><Check size={16}/>{readable(name)}</span><Tag text={list.length+' tasks'}/></div>)}</div>:<Empty>Generate tasks for the selected dataset.</Empty>}</Panel></div>
}

export function Explorer({data}:Props) {
 const [category,setCategory]=useState(''),[difficulty,setDifficulty]=useState(''),[query,setQuery]=useState(''),[num,setNum]=useState(12),[inspect,setInspect]=useState<Task|null>(null);
 const tasks=data.tasks.filter(t=>(!category||t.category===category)&&(!difficulty||t.difficulty===difficulty)&&(t.instruction+' '+t.id).toLowerCase().includes(query.toLowerCase()));
 const img=(t:Task)=>t.image_url||data.scenes.find(s=>s.id===t.scene_id)?.image_url;
 return <><div className="toolbar"><label className="search"><Search size={16}/><input aria-label="Search tasks" placeholder="Search instructions or task IDs" value={query} onChange={e=>setQuery(e.target.value)}/></label>
 <SelectFilter name="Category" options={uniq(data.tasks.map(t=>t.category))} value={category} set={setCategory}/><SelectFilter name="Difficulty" options={uniq(data.tasks.map(t=>t.difficulty))} value={difficulty} set={setDifficulty}/><Tag text={tasks.length+' tasks'}/></div>
 <div className="task-grid">{tasks.slice(0,num).map(t=><button key={t.id} className="task-card" onClick={()=>setInspect(t)}><div className="task-cover"><img loading="lazy" src={img(t)} alt={'Scene '+t.scene_id}/><Tag text={t.difficulty}/></div><div className="task-copy"><small>{readable(t.category)}</small><strong>{t.instruction}</strong><span>Inspect task <ArrowRight size={14}/></span></div></button>)}</div>
 {!tasks.length&&<Empty>No tasks match these filters.</Empty>}{num<tasks.length&&<Button onClick={()=>setNum(num+12)}>Load more tasks</Button>}
 {inspect&&<Modal title="Task inspection" close={()=>setInspect(null)}><div className="inspect-grid"><img src={img(inspect)} alt="Traffic scene for selected task"/><div><Tag text={readable(inspect.category)}/><h3>{inspect.instruction}</h3><small className="mono">{inspect.id}</small><details><summary>Reference answer & evidence</summary><dl><dt>Expected answer</dt><dd>{show(inspect.expected)}</dd><dt>Derivation</dt><dd>{show(inspect.derivation)}</dd><dt>Evidence</dt><dd><pre>{JSON.stringify(inspect.evidence,null,2)}</pre></dd></dl></details></div></div></Modal>}</>
}
function SelectFilter({name,options,value,set}:{name:string;options:string[];value:string;set:(s:string)=>void}){
 return <select aria-label={name} value={value} onChange={e=>set(e.target.value)}><option value="">All {name==='Difficulty'?'difficulties':name==='Category'?'categories':name.toLowerCase()+'s'}</option>{options.map(o=><option key={o} value={o}>{readable(o)}</option>)}</select>
}
export function Evaluation({data,models,busy,act,go,openRun}:Props){
 const [dataset,setDataset]=useState(''),[selected,choose]=useState<string[]>([]),[limit,setLimit]=useState(8),[concurrency,setConcurrency]=useState(1);
 const ds=data.datasets.find(d=>d.id===dataset)??data.datasets.find(d=>d.task_count>0)??data.datasets[0];
 const valid=selected.length>0&&selected.every(id=>models.some(m=>m.model===id&&m.available));
 return <><div className="form-grid"><Panel title="Evaluation configuration" icon={FlaskConical}><form className="body form" onSubmit={e=>{e.preventDefault();if(ds&&valid)void act('run',()=>api('/api/runs',{dataset_id:ds.id,models:selected,limit,concurrency}),'Run queued. Progress appears in the run history.')}}>
 <Field name="Dataset"><select value={ds?.id||''} onChange={e=>setDataset(e.target.value)}>{data.datasets.map(d=><option key={d.id} value={d.id}>{d.id} · {d.task_count} tasks</option>)}</select></Field>
 <Field name="Maximum tasks per model"><input type="number" min="1" max="300" required value={limit} onChange={e=>setLimit(+e.target.value)}/></Field>
 <Field name="Concurrency"><select value={concurrency} onChange={e=>setConcurrency(+e.target.value)}><option value={1}>1 · Sequential (rate-limit safe)</option><option value={2}>2 · Paced parallel</option><option value={3}>3 · Paced parallel</option><option value={4}>4 · Paced parallel</option></select></Field><p className="hint">{ds?.task_count?'All selected models receive the same ordered task sample. Requests are paced for provider TPM limits.':'Create validated tasks in Task Factory first.'}</p>
 <button className="btn primary" disabled={!!busy||!ds?.task_count||!valid}><Play size={15}/>{busy==='run'?'Queuing…':'Start evaluation'}</button></form></Panel>
 <Panel title="Select models" icon={Box} extra={<Tag text={selected.length+' selected'}/>}><div className="body model-list">{models.map(m=><label className={'model-option '+(selected.includes(m.model)?'chosen':'')} key={m.model}><input type="checkbox" checked={selected.includes(m.model)} disabled={!m.available||(!selected.includes(m.model)&&selected.length>=4)} onChange={e=>choose(e.target.checked?[...selected,m.model]:selected.filter(x=>x!==m.model))}/><div><small>{m.provider}</small><strong>{m.model}</strong><p>{m.detail}</p></div><Tag text={!m.available?'Unavailable':m.model.startsWith('offline/')?'Simulation':'Live'} tone={m.available?'green':''}/></label>)}{!models.length&&<Empty>Model discovery is in progress or unavailable. Check Settings for provider status.</Empty>}</div></Panel></div>
 <Panel title="Run history" icon={Activity} extra={<LinkBtn onClick={()=>go('reports')}>Reports</LinkBtn>}><RunTable runs={data.runs} select={openRun}/></Panel></>
}
