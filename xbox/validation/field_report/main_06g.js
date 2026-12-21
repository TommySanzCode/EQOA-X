(() => {
'use strict'
const el = id => document.getElementById(id)
const data = JSON.parse(el('evidence').textContent)
const {fixed, motion, display, release} = data
const worlds = ['Tunaria','Rathe','Odus','Lavastorm','Plane of Sky','Secrets']
const num = x => x.toLocaleString('en-US',{maximumFractionDigits:2})
const fp = x => x.toFixed(2)
const rate = (count,total) => num(100*count/total)+'%'
const span = text => {
  const p = document.createElement('span')
  p.textContent = text
  return p
}
const node = (tag,text='',className='') => {
  const n = document.createElement(tag)
  n.textContent = text
  if (className) n.className = className
  return n
}
const put = (id,text) => el(id).textContent = text
const press = (a,b,left) => {
  el(a).setAttribute('aria-pressed',String(left))
  el(b).setAttribute('aria-pressed',String(!left))
}
const locationName = a => worlds[a.world]+' '+a.zone
function table(headers, rows) {
  const box=node('div','','tablebox'), out=node('table')
  const title=out.createTHead().insertRow()
  for (const h of headers) {
    const th=node('th',h)
    th.scope='col'
    title.append(th)
  }
  const body=out.createTBody()
  for (const line of rows) {
    const row=body.insertRow()
    const th=node('th',line[0])
    th.scope='row'
    row.append(th)
    for(const cell of line.slice(1)) row.append(node('td',String(cell)))
  }
  box.append(out)
  return box
}

let imageIndex=15
function showImage(offset) {
  imageIndex=(imageIndex+offset+data.images.length)%data.images.length
  const view=fixed.images.views[imageIndex], pic=data.images[imageIndex]
  const name=(view.world===0&&imageIndex<30?'Halas':worlds[view.world])+' · '+(imageIndex+1)+' / '+data.images.length
  put('pose',name)
  el('image').alt=name+', unedited Xbox scenery and character test'
  el('image').src=pic.file
  el('original').href=pic.file
  put('poseDetail',num(view.draw.triangles)+' triangles · '+view.delta.count+' pixels changed vs 06f')
}
el('prev').onclick=()=>showImage(-1)
el('next').onclick=()=>showImage(1)
document.querySelector('figure').addEventListener('keydown',e=>{
  if (e.key==='ArrowLeft' || e.key==='ArrowRight') {
    e.preventDefault()
    showImage(e.key==='ArrowLeft'?-1:1)
  }
})
showImage(0)
const w=motion.walks, g=fixed.regions
for (const [value, label] of [[fp(w.median),'Median walk FPS'],[w.target+' / '+w.count,'Walks at 30 FPS or more'],
     [num(g.matching_previous),'Scenery matches with 06f'],[fixed.images.views.length+' / 58','Matching fixed views']]) {
  const tile=node('div')
  tile.append(node('b',value),span(label))
  el('score').append(tile)
}
put('fingerprint','Two passes through '+g.regions+' regions, four directions each. Both passes matched the 06f visibility checks. Open any of the '+data.images.length+' captures above at its original 640 × 480 size.')

const faults=data.repair.images, slider=el('reveal'), fault=el('faultSelect')
for(const [i,f] of faults.entries()){
  const short='Turn '+(f.camera+1)+' · step '+(f.step+1)+' · pass '+(f.block+1)
  fault.append(new Option(short,String(i)))
}
function reveal(value){
  slider.value=value
  el('boundary').hidden=value===0 || value===100
  el('corrected').parentElement.style.setProperty('--share',value+'%')
  for(const [k,state] of [['oldImage',value===100],['splitImage',value>0&&value<100],['newImage',value===0]]){
    el(k).setAttribute('aria-pressed',String(state))
  }
  slider.setAttribute('aria-valuetext',value+'% before, '+(100-value)+'% after')
}
function showFault(){
  const f=faults[Number(fault.value)]
  el('corrected').src=el('openAfter').href=f.after
  el('corrupt').src=el('openBefore').href=f.before
  put('pixelCount',num(f.changed)+' pixels corrected')
  put('compareNote','Drag the slider to reveal the original frame on the left and the repaired version on the right. The menu includes all '+faults.length+' changed pairs from '+data.repair.pairs+' sampled views. Both pictures in this pair were rendered with scenery reuse '+(f.policy?'on.':'off.'))
}
slider.oninput=()=>reveal(Number(slider.value))
el('oldImage').onclick=()=>reveal(100)
el('splitImage').onclick=()=>reveal(50)
el('newImage').onclick=()=>reveal(0)
fault.onchange=showFault
reveal(50)
showFault()
el('worldGains').append(node('h3','Across the six worlds'),
  table(['World','Copy / 60','Reuse / 60','Long holds / 1,000'],data.mixed.worlds.map(d=>[
    worlds[d.world],fp(d.pair[0].changes_per_60),fp(d.pair[1].changes_per_60),
    fp(d.pair[0].holds_per_1000)+' → '+fp(d.pair[1].holds_per_1000)])))
const secret=data.mixed.focus
put('exception','In the initial mixed test, one Secrets view slowed down. Repeating just that turn over '+secret.blocks+' blocks per method gave '+fp(secret.pair[0].changes_per_60)+' changes per 60 refreshes with copying and '+fp(secret.pair[1].changes_per_60)+' with reuse. Long holds rose from '+fp(secret.pair[0].holds_per_1000)+' to '+fp(secret.pair[1].holds_per_1000)+' per 1,000 refreshes. This turn is worth checking on the Xbox.')

let test='184'
function track(value,upper) {
  const root=node('span','','track'), fill=node('span','','fill')
  fill.style.width=(100*Math.min(value/upper,1)).toFixed(3)+'%'
  root.append(fill)
  return root
}
function bars(id,pair,key,high) {
  el(id).replaceChildren()
  pair.forEach((item,i)=>{
    const line=node('div','',i?'bar now':'bar')
    line.append(span(i?'Reuse':'Copy'),track(item[key],high),node('b',fp(item[key])))
    el(id).append(line)
  })
}
function renderDisplay() {
  const trial=fixed.display[test]
  const index=Number(el('camera').value)
  const all=index<0
  const view=all?null:trial.cameras[index]
  const pair=all?trial.totals:view.policies
  bars('displayBars',pair,'changes_per_60',60)
  bars('delayBars',pair,'holds_per_1000',Math.max(40, ...pair.map(v=>v.holds_per_1000))*1.1)
  put('displayHint',all?'Across both runs and 14 cameras. Higher is better.':
    num(view.draw[0])+' triangles · '+num(view.draw[1])+' vertices · '+view.draw[3]+' actors at mid-turn')
  const example=view || trial.cameras[test==='184'?7:5]
  const n=Math.min(60,...example.strips.map(t=>t.length))
  put('windowTitle','Camera '+(example.camera+1)+' · '+n+' consecutive refreshes')
  el('ticks').replaceChildren()
  for(const [side,seq] of example.strips.entries()) {
    const name=side?'Reuse':'Copy'
    const row=node('div','','tickrow'), strip=node('div','','seq')
    const full=seq.slice(0,n)
    for(const [i,[age,late]] of full.entries()) {
      const item=node('i')
      item.dataset.h=Math.min(3,age)
      item.title='Refresh '+(i+1)+' · '+(age===1?'new surface':age+' refreshes on this surface')+(late?' · ready address differs':'')
      strip.append(item)
    }
    strip.setAttribute('role','img')
    strip.setAttribute('aria-label',full.filter(a=>a[0]===1).length+' changes, '+full.filter(a=>a[0]>=3).length+' long holds')
    row.append(span(name),strip)
    el('ticks').append(row)
  }
  put('windowNote','First measured block for each method in run one. Each mark is one recorded refresh. The charts above use both runs. The camera numbers here are independent of the gallery.')
  const v=trial.storage
  put('late',num(v.reused)+' of '+num(v.eligible)+' eligible vertices were already in the right place. This avoided '+num(Math.round(v.bytes_saved/1048576))+' MiB of copies across both runs. All 560 steps matched by RGB hash at both cache sizes.')
}
function choose(id) {
  test=id
  press('odus','mix',test==='184')
  const select=el('camera')
  select.replaceChildren(new Option('All 14 cameras','-1'))
  for(const v of fixed.display[test].cameras) select.append(new Option((v.camera+1)+' · '+worlds[v.world],String(v.camera)))
  select.value='-1'
  renderDisplay()
}
el('odus').onclick=()=>choose('184')
el('mix').onclick=()=>choose('186')
el('camera').onchange=renderDisplay
choose('184')

let matched=false
function areaList() {
  press('all','aligned',!matched)
  const areas=motion.areas.map(a=>{
    const values=matched?a.fps.slice(-2):a.fps
    const current=matched?(values[0]+values[1])/2:a.median
    const prev=matched?a.previous.fps.slice(-2).reduce((x,y)=>x+y)/2:a.previous.median
    return {current,prev,values,name:locationName(a),gain:current-prev}
  })
  if(el('sort').value==='gain') areas.sort((a,b)=>b.gain-a.gain)
  if(el('sort').value==='slow') areas.sort((a,b)=>a.current-b.current)
  el('areas').replaceChildren()
  for (const a of areas) {
    const row=node('tr'),label=node('th',a.name), chart=node('td','','chart')
    label.scope='row'
    const now=node('div','','now')
    now.append(track(a.current,60))
    chart.append(track(a.prev,60),now)
    chart.setAttribute('aria-hidden','true')
    const count=a.values.filter(x=>x>=30).length
    row.append(label,chart,node('td',fp(a.prev)),node('td',fp(a.current),a.current<30?'slow':'now'),node('td',count+' / '+a.values.length))
    el('areas').append(row)
  }
  put('mode',matched?'Median FPS from the two walks with aligned starting directions.':'Median FPS across six visits. The final column counts 06g walks meeting the target.')
  const slow=areas.reduce((a,b)=>a.current<b.current?a:b)
  const angle=Math.max(...motion.headings.map(v=>Math.abs(v.difference)))
  put('routeNote',slow.name+' had the lowest median at '+fp(slow.current)+' FPS. '+(matched?'The largest starting angle difference was '+num(angle)+'°. Time of day and crowds varied.':'The comparison rows show 06f followed by 06g. The lowest individual 06g walk averaged '+fp(w.lowest)+' FPS.'))
}
el('all').onclick=()=>{matched=false;areaList()}
el('aligned').onclick=()=>{matched=true;areaList()}
el('sort').onchange=areaList
areaList()
const covers=motion.coverage
const crossing=motion.crossings
const stats=el('coverage')
stats.append(node('p',crossing.count+' zone crossings from Rathe 13 to 9 and back. The lowest crossing averaged '+fp(crossing.lowest)+' FPS. The minimum free memory sample on a walk was '+num(w.min_kib)+' KiB.'))
const asLoad = (label,r) => [label,num(r.frames),r.long_frames??r.stalls,(r.max_ms??r.peak)+' ms']
stats.append(table(['Activity','Frames','≥100 ms','Longest'],
  [asLoad('Walks',w),asLoad('Crossings',crossing),asLoad('Other in-world',covers.outside),
   asLoad('Menus & loads',covers.menus_and_loading),asLoad('Total',covers.all)]))
stats.append(node('p','Other in-world frames include changing areas and positioning the test character between walks. These setup changes can load a whole world at once. No polling gaps or file errors were recorded.'))
const group=display.groups
const m=group.moving
el('animation').append(node('p','The live recorder counted every completed frame. The display counters cover the same time spans, including a surface held before a walk started.'),
  table(['Scope','Changes / 60','Long holds / 1,000'],[['Walks',group.walking],['Crossings',group.crossing],['Other in-world',group.outside]].map(([key,v])=>[key,fp(v.changes_per_60),fp(v.over_two_per_1000)])),
  node('p','During measured movement the renderer deferred '+num(m.deferred)+' late releases. '+m.missed+' still missed after the extra refresh. The probes recorded '+num(group.all.scan_conflict+group.all.slot_conflict)+' surface conflicts across the entire session.'),
  node('p','Across the full session, characters made '+num(group.all.anim_reads)+' animation table reads and reused '+num(group.all.anim_reuses)+' resident tables ('+num(group.all.anim_bytes)+' bytes). During walks and crossings alone there were '+num(m.anim_reuses)+' reuses. These counts do not measure time saved.'))
const pages=data.traffic
el('animation').append(node('p','During movement, '+num(pages.percent)+'% of eligible scenery vertices were reused. The renderer protected queued triangles on '+num(pages.protected_frames)+' frames. These counters come from the private recording build.'))
const client=release.field_report
el('package').append(node('p','The disc reached the agreement screen with sound in both channels. Only client.xbe changed among '+release.files+' files. The packaged client then entered a private world twice using a separate test launcher.'),
  node('p','The saved gameplay report covers '+num(client.intervals)+' intervals over '+num(client.elapsed_ms/1000)+' seconds. It measured '+client.fps+' FPS, '+client.p99_ms+' ms at the 99th percentile and '+client.worst_ms+' ms at worst, with '+client.errors+' file errors. This is one route, separate from the instrumented walks.'))

const fileIds=['first','second']
const prompts=fileIds.map(id=>el(id+'Msg').textContent)
const reports=[null,null]
const tickets=[0,0]
function updateLocal() {
  const result=el('consoleStats')
  result.replaceChildren()
  const list=reports.filter(Boolean)
  if(!list.length) return
  const headers=['Metric',...fileIds.flatMap((id,i)=>reports[i]?[(i?'Second':'First')+' · '+reports[i].revision]:[])]
  const fields=[['Gameplay FPS',r=>r.fps.toFixed(1)],['Intervals',r=>num(r.intervals)],
    ['Measured seconds',r=>num(r.elapsed_ms/1000)],['Median',r=>num(r.median_ms)+' ms'],
    ['99th percentile',r=>num(r.p99_ms)+' ms'],['Worst',r=>num(r.worst_ms)+' ms'],
    ['Pauses ≥100 ms',r=>num(r.stalls)],['Lowest free memory',r=>num(r.low_kib)+' KiB'],
    ['Read errors',r=>num(r.errors)],['Read time / frame',r=>fp(r.read_ms/r.intervals)+' ms'],
    ['Command reset / frame',r=>r.reset_ms===undefined?'—':fp(r.reset_ms/r.intervals)+' ms']]
  const summary=list.length===2?'Second minus first on these routes':'Recorded gameplay'
  result.append(node('h3',summary))
  if(list.length===2) {
    const signed=(v,n)=> (v>0?'+':'')+v.toFixed(n)
    result.append(node('p',signed(list[1].fps-list[0].fps,1)+' FPS · '+signed(list[1].p99_ms-list[0].p99_ms,0)+' ms at the 99th percentile · '+signed(list[1].worst_ms-list[0].worst_ms,0)+' ms at worst'))
  }
  if(list.some(r=>r.errors>0))result.append(node('p','At least one read failed. Check the game files before comparing performance.','slow'))
  if(list.some(r=>r.elapsed_ms<10000))result.append(node('p','This sample includes less than ten seconds of gameplay. A longer walk is more useful.','caption'))
  result.append(table(headers,fields.map(([name,fn])=>[name,...list.map(fn)])))
  const details=node('details')
  details.append(node('summary','Time in each part of a frame'))
  const names=Object.keys(list[0].total_ms)
  details.append(node('p','Average milliseconds per frame, including waits within that part. The read and reset times above may overlap.'))
  details.append(table(['Average',...headers.slice(1)],names.map(key=>[key,...list.map(r=>fp(r.total_ms[key]/r.intervals)+' ms')])))
  details.append(table(['Worst frame',...headers.slice(1)],names.map(key=>[key,...list.map(r=>num(r.slow_ms[key])+' ms')])))
  result.append(details)
}
function state(i,report,message,bad) {
  reports[i]=report
  const p=el(fileIds[i]+'Msg')
  p.textContent=message
  p.dataset.bad=String(bad)
  updateLocal()
}
fileIds.forEach((id,i)=>{
  el(id).addEventListener('change',async e=>{
    const file=e.target.files[0], attempt=++tickets[i]
    if(!file){state(i,null,prompts[i],false);return}
    state(i,null,'Reading local report…',false)
    try {
      if(file.size>16384)throw Error('File too large. Choose a single Xbox SESSION.TXT.')
      const text=await file.text()
      if(tickets[i]!==attempt)return
      const r=parseSession(text)
      state(i,r,'Build '+r.revision+' · '+num(r.intervals)+' intervals · '+r.fps.toFixed(1)+' FPS',false)
    } catch(error) {
      if(tickets[i]===attempt)state(i,null,error.name==='Error'?error.message:'Could not read this report.',true)
    }
  })
})
el('clear').onclick=()=>{
  fileIds.forEach((id,i)=>{
    tickets[i]++
    el(id).value=''
    state(i,null,prompts[i],false)
  })
}
})()
