import React, {useState} from 'react'

export function ServiceCheck({cfg,headers,run}) {
  const [state,set]=useState('')
  function verify(){
    set('')
    run(async()=>{
      const r=await fetch('/api/staff/check/grader',{method:'POST',headers})
      const result=await r.json()
      if(!r.ok)throw Error(result.detail||'Grader unavailable')
      set('Validated response in '+result.seconds+' s')
    })
  }
  return <div className="services">
    <span>Invitations · {cfg.email_mode==='smtp'?'SMTP enabled':cfg.email_mode==='preview'?'Email preview':'Check settings'}</span>
    {cfg.provider!=='offline'&&<button className="soft" onClick={verify}>Test AI grader</button>}
    <span role="status">{state}</span>
  </div>
}

const dimensions={communication:'Communication',clarity:'Clarity',depth:'Depth',consistency:'Consistency',problem_solving:'Problem solving',collaboration:'Collaboration'}
export function Evidence({details}){
  const turns=details.transcript||[]
  const grade=details.test
  const model=grade?.grader||turns[0]?.grader
  if(!grade&&!turns.length)return null
  return <div className="evidence">
    <small>ASSESSMENT REPORT</small>
    {model&&<span> · {model.provider} / {model.model} / {model.prompt}</span>}
    {grade&&<><h3>Technical test · {grade.score}/100</h3>
    <div className="parts">{Object.entries(grade.parts).map(([k,v])=><b key={k}>{k==='mcq'?'Multiple choice':k==='written'?'Written':'Code'} +{v}</b>)}</div>
    <p>{grade.reason}</p>
    {details.exam&&<details><summary>Check the grade against the submission</summary>
      <p><b>Question</b><br/>{details.exam.items.find(i=>i.id==='written')?.text}</p>
      <p><b>Written answer</b><br/>{details.answers?.written||'No answer submitted'}</p>
      <p><b>Scoring rubric</b><br/>{details.exam.rubric}</p>
      <p><b>Multiple choice</b><br/>{details.answers?.mcq||'No selection'} · Answer key: {details.exam.key}</p>
      <p>Check for omissions or unsupported claims before acting on the grade.</p>
    </details>}</>}
    {turns.length>0&&<><h3>Interview · {turns.length} answers</h3>
      <div className="dimensions">{Object.entries(dimensions).map(([key,label])=>{
        const value=Math.round(turns.reduce((score,turn)=>score+turn.rubric[key],0)/turns.length)
        return <div key={key}><span>{label}</span><b>{value}</b><div><i style={{width:value+'%'}}/></div></div>
      })}</div>
      <p>Mean score per dimension across all answers and follow-ups.</p>
    </>}
  </div>
}
