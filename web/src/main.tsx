import {useEffect, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import type {ChangeEvent, DragEvent, ReactNode} from 'react';
import './style.css';

type Source = {source_id:string;source:string;clause:string;rule_id:string;value:string;fixable:boolean};
type Entry = {key:string;rule_id:string;title:string;category:string;status:'active'|'merged'|'conflict';fixable:boolean;sources:Source[];clause:string;reason?:string};
type Scenario = {id:string;title:string;description:string};
type Resolution = {scenario:string;title:string;description:string;ruleset_id:string;source_count:number;merged_count:number;effective_count:number;entries:Entry[];conflicts:Entry[]};
type Summary = {blocked:number;rules:number;passed:number;skipped:number;evidence:number;issues:number;errors:number;warnings:number;fixable:number};
type Issue = {id:string;rule_id:string;title:string;clause:string;source:string;category:string;location:string;expected:string;actual:string;severity:'error'|'warning';fixable:boolean;kind:string;sources:Source[];excerpt?:string};
type Check = {rule_id:string;clause:string;title:string;category:string;status:string;findings:number};
type Report = {filename:string; summary:Summary; diagnostics:Issue[]; checks:Check[]; elapsed_ms:number;sha256:string;resolution:Resolution;profile:{title:string;id:string};document:{sections:number;paragraphs:number;tables:number;figures:number;headings:{paragraph:number;level:number;title:string}[]}};
type Fix = {filename:string;before:Summary;after:Report;changes:{rule_id:string;location:string;before_mm:number|null;after_mm:number}[];document_b64:string};
type Filter = 'all'|'error'|'warning'|'fix';
type IconName = 'logo'|'upload'|'arrow'|'file'|'check'|'download'|'chevron'|'layers'|'shield';
const icons:Record<IconName,ReactNode> = {
 logo:<><path d="M5 19V5l14 14V5"/><path d="M5 12h14" opacity=".45"/></>,
 upload:<><path d="M12 16V4m-5 5 5-5 5 5M4 16v4h16v-4"/></>,
 arrow:<path d="M4 12h15m-6-6 6 6-6 6"/>,
 file:<><path d="M6 3h8l4 4v14H6zM14 3v5h4M9 12h6m-6 4h6"/></>,
 check:<path d="m5 12 4 4L19 6"/>,
 download:<><path d="M12 4v12m-5-5 5 5 5-5M4 17v3h16v-3"/></>,
 chevron:<path d="m8 10 4 4 4-4"/>,
 layers:<><path d="m12 4 8 4-8 4-8-4 8-4Zm-8 8 8 4 8-4M4 16l8 4 8-4"/></>,
 shield:<><path d="m12 3 7 3v6c0 4-3 7-7 9-4-2-7-5-7-9V6l7-3Z"/><path d="m9 12 2 2 4-4"/></>
};
function Icon({name,size=18}:{name:IconName;size?:number}){return <svg width={size} height={size} viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="1.7" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">{icons[name]}</svg>;}
function download(blob:Blob,name:string){const url=URL.createObjectURL(blob);const a=document.createElement('a');a.href=url;a.download=name;a.click();setTimeout(()=>URL.revokeObjectURL(url),2000);}
async function api<T>(url:string, file?:File):Promise<T>{
 const body=file?new FormData():undefined;
 if(file) body!.append('file',file);
 const response=await fetch(url,body?{method:'POST',body}:undefined);
 if(!response.ok){const data=await response.json().catch(()=>({}));throw Error(typeof data.detail==='string'?data.detail:'Не удалось обработать файл.');}
 return response.json();
}
const statusText:Record<string,string>={passed:'Пройдено',issues:'Есть замечания',review:'На ручную проверку',skipped:'Не применимо',evidence:'Маркеры найдены',blocked:'Заблокировано'};
const filterLabels:Record<Filter,string>={all:'Все',error:'Ошибки',warning:'Предупреждения',fix:'Автоисправимые'};
function App(){
 const [scenarios,setScenarios]=useState<Scenario[]>([]);
 const [scenario,setScenario]=useState('base');
 const [resolution,setResolution]=useState<Resolution>();
 const [file,setFile]=useState<File>();
 const [report,setReport]=useState<Report>();
 const [fixed,setFixed]=useState<Fix>();
 const [tab,setTab]=useState<'original'|'corrected'>('original');
 const [filter,setFilter]=useState<Filter>('all');
 const [running,setRunning]=useState('');
 const [error,setError]=useState('');
 const [drag,setDrag]=useState(false);
 const [active,setActive]=useState('analysis');
 const input=useRef<HTMLInputElement>(null);
 useEffect(()=>{api<Scenario[]>('/api/scenarios').then(setScenarios).catch(e=>setError(String(e.message)));},[]);
 useEffect(()=>{let mounted=true; api<Resolution>('/api/ruleset?scenario='+encodeURIComponent(scenario)).then(r=>{if(mounted)setResolution(r);}).catch(e=>{if(mounted)setError(String(e.message));});return()=>{mounted=false;};},[scenario]);
 const shown=tab==='corrected'&&fixed?fixed.after:report;
 const issues=(shown?.diagnostics??[]).filter(i=>filter==='all'||(filter==='fix'?i.fixable:i.severity===filter));
 const changeFilter=(next:Filter)=>setFilter(next);
 function clear(){setError('');setReport(undefined);setFixed(undefined);setFile(undefined);setFilter('all');setTab('original');setActive('analysis');}
 function switchScenario(next:string){
  if(next===scenario||running)return;
  setScenario(next);
  setResolution(undefined);
  if(file)void analyzeFile(file,true,next);
 }
 async function analyzeFile(next:File, reset=true, mode=scenario){
  if(reset) clear();
  if(!next.name.toLowerCase().endsWith('.docx')||next.size<1||next.size>12*1024*1024){setError('Выберите непустой файл .docx до 12 МБ.');return;}
  setRunning('Проверяем документ…');
  try{const data=await api<Report>('/api/analyze?scenario='+encodeURIComponent(mode),next);setFile(next);setReport(data);}catch(e){setError((e as Error).message);}finally{setRunning('');}
 }
 async function runDemo(id:'with-issues'|'clean'){
  clear();setRunning('Загружаем пример…');
  try{const r=await fetch('/api/demo/'+id+'.docx');if(!r.ok)throw Error('Не удалось загрузить пример.');
   await analyzeFile(new File([await r.blob()],id==='clean'?'Технический отчёт — чистый.docx':'Технический отчёт — пример.docx'),false);
  }catch(e){setError((e as Error).message);setRunning('');}
 }
 async function fix(){
  if(!file||!report)return;
  setError('');setRunning('Исправляем поля и проверяем повторно…');
  try{setFixed(await api<Fix>('/api/fix?scenario='+encodeURIComponent(report.resolution.scenario)+'&ruleset_id='+encodeURIComponent(report.resolution.ruleset_id),file));setTab('corrected');setFilter('all');}
  catch(e){setError((e as Error).message);}finally{setRunning('');}
 }
 function saveDoc(){
  if(!fixed)return;
  const bytes=Uint8Array.from(atob(fixed.document_b64),c=>c.charCodeAt(0));
  download(new Blob([bytes],{type:'application/vnd.openxmlformats-officedocument.wordprocessingml.document'}),fixed.filename);
 }
 function saveReport(){
  if(!shown)return;
  const payload=fixed&&tab==='corrected'?{...shown,comparison:{before:fixed.before,changes:fixed.changes}}:shown;
  download(new Blob([JSON.stringify(payload,null,2)],{type:'application/json'}),'normcontrol-report.json');
 }
 function select(e:ChangeEvent<HTMLInputElement>){const f=e.target.files?.[0];if(f&&!running)void analyzeFile(f);e.target.value='';}
 function drop(e:DragEvent<HTMLDivElement>){e.preventDefault();setDrag(false);const f=e.dataTransfer.files[0];if(f&&!running)void analyzeFile(f);}
 function go(view:string){setActive(view); document.getElementById(view)?.scrollIntoView({behavior:'smooth',block:'start'});}
 return <>
 <header className="top"><div className="shell top-inner"><a className="brand" href="#" onClick={()=>go('analysis')}><span className="brand-icon"><Icon name="logo" size={23}/></span><span>NormControl<small>Нормоконтроль документов</small></span></a><nav aria-label="Навигация"><button className={active==='analysis'?'nav-active':''} onClick={()=>go('analysis')}>Проверка</button><button className={active==='profile'?'nav-active':''} onClick={()=>go('profile')}>Профиль правил</button><a href="/custom-profile">Свой профиль</a><a href="/semantic">Семантика</a><a href="/docs" target="_blank" rel="noreferrer">API ↗</a></nav><span className="top-status"><i/> Локальный прототип</span></div></header>
 <main className="shell" id="analysis">
  <section className="hero"><div className="hero-grid"><div><div className="eyebrow"><span className="signal"/> ИНЖЕНЕРНЫЙ ПРАКТИКУМ</div><h1>Проверка<br/>документов<span>.</span></h1><p>Загрузите технический документ. Система объединяет правила, показывает конфликты и исправляет только согласованные параметры в отдельной копии.</p></div><div className="hero-diagram" aria-hidden="true"><div className="diag-grid"></div><div className="doc-shape"><div className="doc-line long"></div><div className="doc-line"></div><div className="doc-line long"></div><div className="doc-box"></div></div><div className="diag-badge"><Icon name="check" size={28}/></div><div className="diagram-caption">DOCX / RULE ENGINE</div></div></div></section>
  <div className="work-grid"><section className="panel upload-panel"><div className="section-no">01 / ВХОДНЫЕ ДАННЫЕ</div><h2>Проверить документ</h2><div className="scenario-box"><label htmlFor="scenario">Набор требований</label><select id="scenario" value={scenario} disabled={!!running} onChange={e=>switchScenario(e.target.value)}>{scenarios.length?scenarios.map(x=><option key={x.id} value={x.id}>{x.title}</option>):<option value="base">Проектный профиль</option>}</select><small>{scenarios.find(x=>x.id===scenario)?.description}</small></div><div className={'drop '+(drag?'drag':'')} onDragOver={e=>{e.preventDefault();setDrag(true);}} onDragLeave={()=>setDrag(false)} onDrop={drop}><span className="drop-icon"><Icon name="upload" size={22}/></span><div><strong>Перетащите DOCX сюда</strong><small>До 12 МБ · исходный файл не меняется</small></div><button className="primary" onClick={()=>input.current?.click()} disabled={!!running}>Выбрать файл</button><input ref={input} type="file" accept=".docx" onChange={select} hidden/></div><div className="demo-row"><span>Нет документа под рукой?</span><button className="text-button" disabled={!!running} onClick={()=>runDemo('with-issues')}>Пример с ошибками <Icon name="arrow" size={14}/></button><button className="text-button secondary-text" disabled={!!running} onClick={()=>runDemo('clean')}>Чистый пример</button></div>{running&&<p className="notice" role="status">{running}</p>}{error&&<p className="notice danger" role="alert">{error}</p>}</section>
  <aside className="panel guide"><div className="section-no">КАК ЭТО РАБОТАЕТ</div><div className="guide-step"><span>1</span><div><b>Разбор DOCX</b><small>Секции, абзацы, заголовки и рисунки</small></div></div><div className="guide-step"><span>2</span><div><b>Проверка по профилю</b><small>Место замечания, пункт и значения</small></div></div><div className="guide-step"><span>3</span><div><b>Исправление и повторный прогон</b><small>Отдельная копия и сравнение результатов</small></div></div></aside></div>
  {shown&&<section className="result panel" id="result"><div className="result-top"><div><div className="section-no">02 / РЕЗУЛЬТАТ ПРОВЕРКИ</div><h2>Отчёт</h2><div className="filename"><Icon name="file"/>{shown.filename}<span>{shown.elapsed_ms} мс · анализ структуры</span></div></div><div className="result-actions"><button className="secondary" onClick={saveReport}><Icon name="download"/> JSON</button>{fixed?<button className="primary" onClick={saveDoc}><Icon name="download"/> Исправленный DOCX</button>:<button className="primary" onClick={fix} disabled={!report?.summary.fixable||!!running}><Icon name="check"/> Исправить поля</button>}</div></div>
  {fixed&&<div className="comparison"><div><strong>Повторная проверка выполнена</strong><span>Изменено полей: {fixed.changes.length}. Замечаний: {fixed.before.issues} → {fixed.after.summary.issues}.</span></div><div className="toggle" aria-label="Версия отчёта"><button className={tab==='original'?'selected':''} onClick={()=>{setTab('original');changeFilter('all');}}>До</button><button className={tab==='corrected'?'selected':''} onClick={()=>{setTab('corrected');changeFilter('all');}}>После</button></div></div>}
   {shown.resolution.conflicts.length>0&&<div className="conflicts" aria-label="Конфликты требований"><div className="conflict-heading"><div className="section-no">REQUIREMENT RESOLVER</div><h3>Конфликт требований</h3></div>{shown.resolution.conflicts.map(c=><article key={c.key}><div className="conflict-title"><b>{c.title}</b><span className="pill issue-code">{c.rule_id}</span><span className="pill block">Автоисправление заблокировано</span></div><div className="conflict-sources">{c.sources.map(x=><div key={x.source_id}><small>{x.source} · п. {x.clause}</small><strong>{x.value}</strong></div>)}</div><p>{c.reason}</p></article>)}</div>}
 <div className="stats">{[{text:'Активных правил',val:shown.resolution.effective_count,tone:''},{text:'Замечаний',val:shown.summary.issues,tone:'attention'},{text:'Автоисправимых',val:shown.summary.fixable,tone:'green'},{text:shown.summary.blocked?'Конфликтов правил':'Секций документа',val:shown.summary.blocked||shown.document.sections,tone:shown.summary.blocked?'attention':''}].map(s=><div className={'stat '+s.tone} key={s.text}><span>{s.text}</span><strong>{String(s.val).padStart(2,'0')}</strong></div>)}</div>
  <div className="findings-title"><h3>Замечания</h3><div className="filters" aria-label="Фильтр замечаний">{(Object.keys(filterLabels) as Filter[]).map(key=><button key={key} aria-pressed={filter===key} className={key===filter?'selected':''} onClick={()=>changeFilter(key)}>{filterLabels[key]}</button>)}</div></div>
  <div className="findings">{issues.length===0&&<div className="empty"><Icon name="check"/>{shown.summary.issues===0?(shown.summary.blocked?'В активных правилах замечаний нет. Конфликты ещё требуют решения.':'В рамках этого профиля замечаний нет.'):'По этому фильтру замечаний нет.'}</div>}{issues.map(i=><details key={i.id} className="finding"><summary><span className={'issue-dot '+i.severity}/><span className="finding-name"><b>{i.title}</b><small>{i.location}</small></span><span className="pill issue-code">{i.rule_id}</span>{i.fixable&&<span className="pill auto">Авто</span>}<Icon name="chevron"/></summary><div className="finding-detail"><div><small>ОЖИДАЕТСЯ</small><p>{i.expected}</p></div><div><small>НАЙДЕНО</small><p>{i.actual}</p></div><div><small>ИСТОЧНИК</small>{i.sources.map(source=><p key={source.source_id}>{source.source}, п. {source.clause}</p>)}</div>{i.excerpt&&<blockquote>{i.excerpt}</blockquote>}</div></details>)}</div>
  <div className="report-extra"><details><summary>Структура DOCX <Icon name="chevron"/></summary><p>{shown.document.paragraphs} абз. · {shown.document.tables} табл. · {shown.document.figures} встроенных рис.</p><ol>{shown.document.headings.map(h=><li key={h.paragraph}>{h.title} <small>абз. {h.paragraph}</small></li>)}</ol></details><details><summary>Статусы всех правил <Icon name="chevron"/></summary><ul className="checks">{shown.checks.map(c=><li key={c.rule_id}><span>{c.rule_id} · {c.title}</span><b data-status={c.status}>{statusText[c.status]??c.status}</b></li>)}</ul></details></div>
  </section>}
  <section className="panel profile" id="profile"><div className="profile-header"><div><div className="section-no">03 / ПРАВИЛА</div><h2>{resolution?.title??'Профиль правил'}</h2></div><span className="profile-tag"><Icon name="shield"/> Демо · не ГОСТ</span></div><p>{resolution?.description??'Правила для синтетических тестов.'}</p>{resolution&&<div className="rules-meta"><span>Источников: <b>{resolution.source_count}</b></span><span>Активных правил: <b>{resolution.effective_count}</b></span><span>Объединено: <b>{resolution.merged_count}</b></span><span>Конфликтов: <b>{resolution.conflicts.length}</b></span><span title={resolution.ruleset_id}>ID: <code>{resolution.ruleset_id.slice(0,12)}</code></span></div>}<div className="profile-list">{resolution?.entries.map(r=><details key={r.key} className="profile-rule"><summary><span className="code">{r.rule_id}</span><b>{r.title}</b><span className={'pill '+(r.status==='conflict'?'block':r.status==='merged'?'auto':'')}>{r.status==='conflict'?'Конфликт':r.status==='merged'?'Объединено':r.fixable?'Авто':'Активно'}</span><Icon name="chevron" size={14}/></summary><ul>{r.sources.map(x=><li key={x.source_id}>{x.source} · п. {x.clause} · <strong>{x.value}</strong></li>)}</ul></details>)}</div></section>
 </main>
 <footer className="shell footer"><span><Icon name="logo"/> NormControl / прототип 0.4</span><span>Документы обрабатываются локально, без внешних API.</span></footer>
 </>;
}
createRoot(document.getElementById('root')!).render(<App/>);
