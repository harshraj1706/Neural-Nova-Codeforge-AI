import {useId, useState, type ReactNode} from 'react';
import {ArrowRight, ArrowUpRight, ChevronLeft, ChevronRight, Crosshair, Image as ImageIcon, Maximize2, ScanLine, X} from 'lucide-react';
import {date,groups,ms,pct,readable,stats,type Row,type Run,type Scene} from './data';

export function Button({children,onClick,primary=false,disabled=false}:{children:ReactNode;onClick:()=>void;primary?:boolean;disabled?:boolean}) {
  return <button type="button" className={'btn '+(primary?'primary':'')} onClick={onClick} disabled={disabled}>{children}</button>;
}
export function Panel({title,icon:Icon,extra,children,className=''}:{title:string;icon?:typeof ImageIcon;extra?:ReactNode;children:ReactNode;className?:string}){
  return <section className={'panel '+className}><header className="panel-head"><h2>{Icon&&<Icon size={17}/>} {title}</h2>{extra}</header>{children}</section>;
}
export function Field({name,children}:{name:string;children:ReactNode}){return <label className="field"><span>{name}</span>{children}</label>}
export function Empty({children}:{children:ReactNode}){return <div className="empty"><ScanLine size={22}/><span>{children}</span></div>}
export function LinkBtn({children,onClick}:{children:ReactNode;onClick:()=>void}){return <button className="linkbtn" onClick={onClick}>{children} <ArrowRight size={14}/></button>}
export function Tag({text,tone=''}:{text:string;tone?:string}){return <span className={'tag '+tone}>{text}</span>}
export function Metric({title,value,note,icon:Icon,tone}:{title:string;value:string|number;note:string;icon:typeof ImageIcon;tone:string}){
  return <div className="metric"><div className="metric-label">{title}<Icon size={17} className={tone}/></div><strong>{value}</strong><small><i className={'dot '+tone}/>{note}</small></div>
}
export function Modal({title,children,close}:{title:string;children:ReactNode;close:()=>void}){
  const label=useId();
  return <dialog aria-labelledby={label} ref={el=>{if(el&&!el.open)el.showModal()}} onCancel={close} onClick={e=>{if(e.target===e.currentTarget)close()}}>
    <header className="panel-head"><h2 id={label}>{title}</h2><button className="iconbtn" onClick={close} aria-label="Close dialog"><X size={17}/></button></header>{children}
  </dialog>
}
export function SceneView({scenes}:{scenes:Scene[]}) {
  const [index,setIndex]=useState(0),[large,setLarge]=useState(false);
  const pos=index%Math.max(1,scenes.length),s=scenes[pos];
  if(!s)return <Empty>Generate a dataset to inspect its scenes.</Empty>;
  return <><div className="scene-stage">
    <div className="stage-top"><span><i className="dot mint"/> PROCEDURAL RENDER</span><button className="iconbtn" aria-label="Expand scene" onClick={()=>setLarge(true)}><Maximize2 size={15}/></button></div>
    <img src={s.image_url} alt={'Top-down traffic intersection generated with seed '+s.seed}/>
    <div className="stage-bottom"><span><Crosshair size={12}/> TOP VIEW</span><span>PNG</span></div>
  </div><div className="scene-cap"><div><strong>{readable(s.layout)} intersection</strong><small className="mono">SEED {s.seed}</small></div><div className="pager"><button aria-label="Previous scene" onClick={()=>setIndex((pos-1+scenes.length)%scenes.length)}><ChevronLeft size={16}/></button><span>{pos+1} / {scenes.length}</span><button aria-label="Next scene" onClick={()=>setIndex(pos+1)}><ChevronRight size={16}/></button></div></div>
  {large&&<Modal title={'Scene · '+s.id} close={()=>setLarge(false)}><img className="full-scene" src={s.image_url} alt="Expanded synthetic intersection"/></Modal>}</>;
}
export function Bars({rows,dimension='category',measure='accuracy'}:{rows:Row[];dimension?:'category'|'model'|'difficulty';measure?:'accuracy'|'latency'}) {
 const data=groups(rows,r=>r[dimension]).map(([label,subset])=>({label,...stats(subset)}));
 const max=measure==='accuracy'?1:Math.max(...data.map(v=>v.latency||0),1);
 return data.length?<div className="bars">{data.map((v,i)=><div key={v.label} className="bar-item"><div><span title={v.label}>{readable(v.label)}</span><b>{measure==='accuracy'?pct(v.accuracy):ms(v.latency)}</b></div><div className="bar-track" title={v.n+' attempts, '+v.correct+' correct'}><i style={{width:((v[measure]||0)/max*100)+'%',background:['var(--amber)','var(--mint)','var(--blue)','var(--violet)'][i%4]}}/></div></div>)}</div>:<Empty>Run an evaluation to see measured results.</Empty>
}
export function RunTable({runs,select}:{runs:Run[];select:(r:Run)=>void}){
 return runs.length?<div className="scroll"><table><thead><tr><th>Evaluation run</th><th>Mode</th><th>Status</th><th>Attempts</th><th>Started</th><th/></tr></thead><tbody>{runs.map(r=><tr key={r.id}><td><button className="textbtn mono" onClick={()=>select(r)}>{r.id}</button></td><td><Tag text={r.mode}/></td><td><Tag text={r.status} tone={/complete|finish/.test(r.status)?'green':''}/></td><td>{r.completed} / {r.total}</td><td>{date(r.created_at)}</td><td><button className="iconbtn" aria-label={'Inspect '+r.id} onClick={()=>select(r)}><ArrowUpRight size={15}/></button></td></tr>)}</tbody></table></div>:<Empty>Completed and in-progress runs appear here.</Empty>
}
