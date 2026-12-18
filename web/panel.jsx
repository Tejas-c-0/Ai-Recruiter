import React from 'react'

export function slotTime(when) {
  return new Date(when).toLocaleString('en-IN', {
    dateStyle: 'medium', timeStyle: 'short', timeZone: 'Asia/Kolkata'
  }) + ' IST'
}

function calendar(panel) {
  const stamp = ms => new Date(ms).toISOString().replace(/[-:]/g,'').split('.')[0] + 'Z'
  const start = Date.parse(panel.when)
  const location = panel.location.replace(/\\/g,'\\\\').replace(/[\r\n]+/g,' ').replace(/[,;]/g,'\\$&')
  const data = ['BEGIN:VCALENDAR','VERSION:2.0','PRODID:-//Relay//Interview//EN',
    'BEGIN:VEVENT','UID:'+panel.slot+'@relay.local','DTSTAMP:'+stamp(Date.now()),
    'DTSTART:'+stamp(start),'DTEND:'+stamp(start+panel.minutes*60000),
    'SUMMARY:Hiring team interview','LOCATION:'+location,'END:VEVENT','END:VCALENDAR',''].join('\r\n')
  const link=document.createElement('a')
  link.href=URL.createObjectURL(new Blob([data],{type:'text/calendar;charset=utf-8'}))
  link.download='interview.ics'
  link.click()
  setTimeout(()=>URL.revokeObjectURL(link.href),5000)
}

export function Invitation({panel,act}) {
  const change=panel.status==='reschedule'
  return <div className="meeting">
    <small>ROUND 4 / LIVE INTERVIEW</small>
    <h3>{slotTime(panel.when)} · {panel.minutes} min</h3>
    <p>{panel.location}</p>
    {change ? <p>New time requested. Check back for an updated invitation.</p> :
      <>
        {panel.status==='confirmed' ? <b>Confirmed ✓ </b> :
          act && <button onClick={()=>act('confirm')}>Confirm attendance</button>}
        {act && <button className="soft" onClick={()=>act('reschedule')}>Request a new time</button>}
        <button className="ghost" onClick={()=>calendar(panel)}>Save to calendar ↓</button>
      </>}
  </div>
}

export function PanelTools({item,submit}) {
  const panel=item.details.panel
  const feedback=item.details.panel_feedback
  if(feedback) return <div className="meeting">
    <small>LIVE INTERVIEW / STAFF ONLY</small>
    <h3>{feedback.rating} / 5 · {slotTime(panel.when)}</h3><p>{feedback.notes}</p>
  </div>
  if(!['recommended','panel'].includes(item.stage))return null
  function schedule(event){
    event.preventDefault()
    const fields=new FormData(event.currentTarget)
    submit('panel',{when:fields.get('when')+':00+05:30',minutes:Number(fields.get('minutes')),location:fields.get('location')})
  }
  function finish(event){
    event.preventDefault()
    const fields=new FormData(event.currentTarget)
    submit('feedback',{slot:panel.slot,rating:Number(fields.get('rating')),notes:fields.get('notes')})
  }
  return <>
    {panel && <Invitation panel={panel}/>}
    <details className="meeting" open={!panel||panel.status==='reschedule'}>
      <summary>{panel?'Change interview time':'Schedule live interview'}</summary>
      <form onSubmit={schedule}>
        <div className="fields">
          <label>Start in India (IST)<input type="datetime-local" name="when" required/></label>
          <label>Duration<select name="minutes" defaultValue={panel?.minutes||30}>{[15,30,45,60,90].map(m=><option key={m} value={m}>{m} minutes</option>)}</select></label>
        </div>
        <label>Meeting link or address<input name="location" required minLength={3} maxLength={500} defaultValue={panel?.location||''}/></label>
        <p>Visible in the applicant portal. No email will be sent.</p>
        <button>Publish invitation</button>
      </form>
    </details>
    {panel && panel.status!=='reschedule' && <details className="meeting">
      <summary>Record interviewer feedback</summary>
      <form onSubmit={finish}>
        <label>Job evidence rating<select required name="rating" defaultValue=""><option value="">Choose 1–5</option>
          {['Insufficient','Limited','Meets requirements','Strong','Exceptional'].map((v,i)=><option key={v} value={i+1}>{i+1} · {v}</option>)}</select></label>
        <label>Private notes<textarea name="notes" required minLength={3} maxLength={2000} rows={4} placeholder="Describe specific examples and remaining concerns."/></label>
        <p>Complete after the live interview. The rating stays separate from automated scores.</p>
        <button>Move to finalists</button>
      </form>
    </details>}
  </>
}
