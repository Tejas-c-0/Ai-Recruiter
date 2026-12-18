import {Evidence,ServiceCheck} from './evidence.jsx'
import {Invitation,PanelTools,slotTime} from './panel.jsx'
import React,{useEffect,useState} from 'react'
import {createRoot} from 'react-dom/client'
import './main.css'

async function api(path,opts={}){
 const r=await fetch('/api/'+path,opts)
 if(!r.ok){const detail=(await r.json().catch(()=>({}))).detail;throw Error(Array.isArray(detail)?detail.map(e=>e.msg).join(' · '):detail||'Request failed. Please retry.')}
 return r.json()
}
function save(blob,name){
 const a=document.createElement('a')
 a.href=URL.createObjectURL(blob); a.download=name; a.click()
 setTimeout(()=>URL.revokeObjectURL(a.href),5000)
}
function App(){
 const [cfg,set]=useState(),[staff,mode]=useState(false),[key,login]=useState(''),[error,warn]=useState(''),[busy,wait]=useState(false)
 async function run(fn){
  warn(''); wait(true)
  try{await fn()}catch(e){warn(e.message)}finally{wait(false)}
 }
 useEffect(()=>{run(async()=>set(await api('config')))},[])
 const props={cfg,run,staff,headers:staff?{Authorization:'Bearer '+key}:{}}
 return <><header><strong><i>↗</i> Relay</strong><nav>{['Candidate','Recruiter'].map((s,i)=><button key={s} className={staff===!!i?'active':'ghost'} onClick={()=>{mode(!!i);warn('');login('')}}>{s}</button>)}</nav></header>
 <main>{cfg?.provider==='offline'&&<aside>Practice mode · Question bank and simulated written and interview grades. Do not use for hiring. {cfg.practice_only && 'Docker-free mode · No code execution. Multiple choice and written answers are worth 50 points each.'}</aside>}
 {cfg&&cfg.provider!=='offline'&&<div className="live"><b>AI grading · {cfg.model}</b><span>{cfg.provider} · {cfg.practice_only?'Written + multiple choice':'Includes code tests'} · Human decision</span></div>}
 {error&&<aside role="alert">{error}</aside>}
 {busy&&<progress/>}
 {cfg&&<fieldset disabled={busy}>{staff?!key?<form className="card" onSubmit={e=>{e.preventDefault();let k=e.target.key.value;run(async()=>{await api('staff',{headers:{Authorization:'Bearer '+k}});login(k)})}}><h2>Hiring team access</h2><input required type="password" name="key" placeholder="Staff key"/> <button>Sign in</button></form>:<Dashboard {...props}/>:<Candidate {...props}/>}</fieldset>}
 </main></>
}
function Roles({cfg}){return Object.entries(cfg.roles).map(([k,r])=><option value={k} key={k}>{r.title}</option>)}
function Intake({cfg,staff,run,headers,onDone}){
 const [files,select]=useState([]),[role,set]=useState('swe'),[consent,agree]=useState(false),[ranks,rank]=useState([]),[count,progress]=useState(0)
 function submit(compare){
  run(async()=>{
   const list=Array.from(files)
   let receipts=[]
   try{
    for(let i=0;i<list.length;i+=25){
     let body=new FormData()
     body.set('consent',consent);body.set('role',role)
     for(let file of list.slice(i,i+25))body.append(compare?'file':'files',file)
     let result=await api(compare?'match':'apply',{method:'POST',headers,body})
     if(compare){rank(result);set(result[0].role);return}
     receipts.push(...result);progress(receipts.length)
    }
   }finally{
    if(receipts.length){
     if(staff)save(new Blob([JSON.stringify(receipts,null,2)]),'private-invitations.json')
     onDone(receipts[0])
    }
   }
  })
 }
 return <div className="card"><h2>{staff?'Bulk intake':'Your résumé'}</h2>
 <label className="upload">Choose {staff?'files':'a file'} · PDF or DOCX up to 5 MB each<input type="file" multiple={staff} accept=".pdf,.docx" onChange={e=>{select(e.target.files);rank([])}}/></label>
 <label>Apply for<select value={role} onChange={e=>set(e.target.value)}><Roles cfg={cfg}/></select></label>
 <label className="consent"><input type="checkbox" checked={consent} onChange={e=>agree(e.target.checked)}/>{staff?'I confirm each applicant consented':'I consent'} to screening for this role, including interview invitations by email, assessment by {cfg.provider} and retention for {cfg.days} days. Role comparison is temporary. Applicants can delete records or request review.</label>
 {!staff&&<button className="soft" disabled={!consent||!files.length} onClick={()=>submit(true)}>Compare all roles ↗</button>}
 <button disabled={!consent||!files.length} onClick={()=>submit(false)}>{staff?'Import applications':'Submit application'} →</button>
 {staff&&<p>{count} applications imported. Keep the downloaded invitations private.</p>}
 {ranks.map(m=><button key={m.role} className={'match '+(m.role===role?'chosen':'')} onClick={()=>set(m.role)}><b>{cfg.roles[m.role].title} · {m.score}/100</b><meter value={m.score} max="100"/><small>Matched · {m.strengths.join(', ')||'None'}<br/>Gaps · {m.gaps.join(', ')||'None'}</small></button>)}
 </div>
}
function Candidate(props){
 const [code,connect]=useState(''),[a,set]=useState(),[answers,edit]=useState({}),[text,type]=useState(''),[now,tick]=useState(Date.now())
 const [id,token]=code.split('.')
 const path='me/'+id,headers={'X-Token':token}
 const refresh=()=>props.run(async()=>set(await api(path,{headers})))
 function act(action){props.run(async()=>{
 const res=await api(path,{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify({action,answers,text,slot:a.panel?.slot,question:a.question||''})})
 if(res.deleted){connect('');set(null)}else set(res)
 type('');edit({})
 })}
 useEffect(()=>{if(code)refresh()},[code])
 useEffect(()=>{
 if(a?.stage!=='queued')return
 const t=setInterval(refresh,3500);return()=>clearInterval(t)
 },[a])
 const e=a?.exam
 useEffect(()=>{
 if(!e?.deadline)return
 const t=setInterval(()=>tick(Date.now()),1000)
 const log=()=>{if(document.hidden)api(path,{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify({action:'switch'}),keepalive:true}).catch(()=>{})}
 document.addEventListener('visibilitychange',log)
 return()=>{clearInterval(t);document.removeEventListener('visibilitychange',log)}
 },[e?.deadline])
 if(!a)return <div className="grid"><section><small>01 / FIND YOUR ROLE</small><h1>One résumé.<br/><em>More ways in.</em></h1><p>Compare your experience with {Object.keys(props.cfg.roles).length} open roles, see where you match and choose where to apply.</p>
 <form onSubmit={ev=>{ev.preventDefault();connect(ev.target.code.value.trim())}}><label>Already applied? Enter your private access code<input name="code" required placeholder="Application ID.access token"/></label><button className="soft">Resume application</button></form></section>
 <Intake {...props} onDone={r=>connect(r.id+'.'+r.token)}/></div>
 return <div className="card"><small>{props.cfg.roles[a.role].title}</small><h2>{a.stage.toUpperCase()} · {a.score}/100</h2><p>{a.reason}</p>
 <label>Save this private access code before leaving<input readOnly onFocus={ev=>ev.target.select()} value={code}/></label>
 {a.stage==='recommended'&&<p>The hiring team can now invite you to a live interview. Check here for updates.</p>}
 {a.panel&&<Invitation panel={a.panel} act={act}/>}
 {a.stage==='test'&&(!e?.items?<><p>Timed assessment. Tab changes are recorded. Keep this page open. Draft answers are not saved.</p><button onClick={()=>act('start')}>Start test</button></>:<>
 <h3>{Math.max(0,e.deadline-Math.floor(now/1000))} seconds remaining</h3>
 {e.items.map(q=><label key={q.id}>{q.text}{q.options?<select value={answers[q.id]||''} onChange={ev=>edit({...answers,[q.id]:ev.target.value})}><option value="">Choose answer</option>{q.options.map(x=><option key={x}>{x}</option>)}</select>:<textarea maxLength={8000} rows={7} value={answers[q.id]||''} onChange={ev=>edit({...answers,[q.id]:ev.target.value})}/>}</label>)}
 <button onClick={()=>act('submit')}>Submit answers</button></>)}
 {a.question&&<><p>{a.question}</p><textarea rows={6} maxLength={4000} value={text} onChange={ev=>type(ev.target.value)}/><button disabled={!text.trim()} onClick={()=>act('answer')}>Send answer</button></>}
 {['declined','rejected','needs_input'].includes(a.stage)&&<button disabled={a.review} onClick={()=>act('review')}>{a.review?'Review requested':'Request human review'}</button>}
 <button className="ghost" onClick={refresh}>Refresh</button><button className="ghost" onClick={()=>confirm('Permanently delete application and history?')&&act('delete')}>Delete application</button></div>
}
function Dashboard(props){
 const {headers,cfg,run}=props
 const [filters,filter]=useState({role:'',stage:'recommended',minimum:0,offset:0}),[list,set]=useState([]),[item,open]=useState()
 const query=new URLSearchParams(filters)
 async function reload(){set(await api('staff?'+query,{headers}))}
 useEffect(()=>{run(reload)},[filters])
 const change=e=>{open(null);filter({...filters,offset:0,[e.target.name]:e.target.value|| (e.target.name==='minimum'?0:'')})}
 const report=id=>run(async()=>open(await api('staff/'+id,{headers})))
 function submitPanel(endpoint,data){
  run(async()=>{
    const updated=await api('staff/'+item.id+'/'+endpoint,{method:'POST',headers:{...headers,'Content-Type':'application/json'},body:JSON.stringify(data)})
    open(await api('staff/'+item.id,{headers}))
    filter({role:'',minimum:0,offset:0,stage:updated.stage})
  })
 }
 function decide(decision){
 const reason=prompt('Reason shown to the candidate (at least 3 characters)')
 if(reason)run(async()=>{await api('staff/'+item.id,{headers:{...headers,'Content-Type':'application/json'},method:'POST',body:JSON.stringify({decision,reason})});open(null);await reload()})
 }
 return <><h2>Hiring pipeline</h2>
 <ServiceCheck {...props}/>
 <nav>{[['recommended','Recommended'],['panel','Live interviews'],['finalist','Finalists'],['review','Review requests']].map(([stage,label])=><button key={stage} className={stage===filters.stage?'active':'soft'} onClick={()=>{open(null);filter({...filters,stage,offset:0})}}>{label}</button>)}</nav><details><summary>Import résumés</summary><Intake {...props} onDone={reload}/></details>
 <div className="bar"><select name="role" value={filters.role} onChange={change}><option value="">All roles</option><Roles cfg={cfg}/></select>
 <select name="stage" value={filters.stage} onChange={change}><option value="">All stages</option>{'recommended panel finalist review queued needs_input test interview rejected hired declined'.split(' ').map(s=><option key={s} value={s}>{s==='panel'?'Live interviews':s==='finalist'?'Finalists':s}</option>)}</select>
 Minimum score <input name="minimum" type="number" min="0" max="100" value={filters.minimum} onChange={change}/><button onClick={()=>run(reload)}>Refresh</button></div>
 {['csv','xlsx','pdf','labels'].map(fmt=><button className="soft" key={fmt} onClick={()=>run(async()=>{let r=await fetch('/api/staff?'+query+'&format='+fmt,{headers});if(!r.ok)throw Error('Export failed');save(await r.blob(),'relay.'+(fmt==='labels'?'csv':fmt))})}>{fmt.toUpperCase()} ↓</button>)}
 <p>Labels include completed hiring decisions within your filters. Select all stages to export both outcomes.</p>
 {item&&<div className="card"><button className="soft" onClick={()=>open(null)}>Close ×</button><h2>{item.name} · {item.stage}</h2><p>{item.reason}</p>
 <p>Résumé {item.resume??'–'} / Test {item.test??'–'} / Interview {item.interview??'–'}</p>
 <Evidence details={item.details}/>
 <PanelTools mode={cfg.email_mode} download={()=>run(async()=>{
 const r=await fetch('/api/staff/'+item.id+'/invitation.eml',{headers})
 if(!r.ok)throw Error('Refresh this report before downloading.')
 save(await r.blob(),'interview.eml')
 })} key={item.id+item.details.panel?.slot} item={item} submit={submitPanel}/>
 <p>{item.details.summary}</p><p>Strengths · {item.details.match?.strengths.join(', ')}<br/>Gaps · {item.details.match?.gaps.join(', ')}</p>
 {item.details.transcript?.map((t,i)=><details key={i}><summary>{t.score} · {t.question}</summary><p>{t.answer}</p><p>{t.rubric.reason}</p></details>)}
 <details><summary>Evidence and history</summary><pre>{JSON.stringify(item,null,2)}</pre></details>
 {['hire','decline',...(item.stage==='rejected'?['override']:[]),...(item.stage==='needs_input'?['retry']:[])].map(x=><button key={x} onClick={()=>decide(x)}>{x}</button>)}</div>}
 {!list.length&&<p>No applications match these filters.</p>}
 {list.slice(0,50).map((x,i)=><button className="row" key={x.id} onClick={()=>report(x.id)}><b>{filters.offset+i+1}　{x.name}</b><span>{cfg.roles[x.role].title}</span><span>{x.review?'Review requested':x.stage==='panel'?x.panel_status+' · '+slotTime(x.panel_time):x.stage}</span><b>{x.score} →</b></button>)}
 {[-50,50].map(n=><button key={n} disabled={n<0?!filters.offset:list.length<51} onClick={()=>filter({...filters,offset:filters.offset+n})}>{n<0?'Previous':'Next'}</button>)}</>
}
createRoot(document.getElementById('root')).render(<App/>)
