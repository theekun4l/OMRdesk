const $ = s => document.querySelector(s)
const $$ = s => Array.from(document.querySelectorAll(s))
const modal = $('#modal')
const esc = value => String(value).replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]))
const apiBase = document.body.dataset.api
const imageUrl = s => apiBase+'sheets/'+s.id+'/image'
let exam, exams, sheets, sheet, tab = 'review', toastTimer, keyDraft
let saving = Promise.resolve(), pending = 0, failed = false
const reviewSize = 100
let firstQuestion = 0

async function request(url, method='GET', body) {
  const headers = {'X-OMR':'1'}
  if (body && !(body instanceof FormData)) {
    headers['Content-Type'] = 'application/json'
    body = JSON.stringify(body)
  }
  const res = await fetch(apiBase+url, {method, body, headers})
  const data = await res.json().catch(()=>({error:'Server error. Please try again.'}))
  if (!res.ok) throw new Error(data.error || 'Unable to save.')
  return data
}
function toast(text, isError=false) {
  clearTimeout(toastTimer)
  const el = $('#toast')
  el.hidden = false
  el.className = isError ? 'error' : ''
  el.textContent = text
  toastTimer = setTimeout(()=>el.hidden=true, isError ? 6500 : 2900)
}
function fail(error) {
  if (modal.open && $('#dialog-error')) {
    $('#dialog-error').textContent = error.message
  } else toast(error.message, true)
}
function dialog(title, content, kind='') {
  modal.className = kind
  modal.innerHTML = `<div class="dialogbar"><h2>${esc(title)}</h2><button class="icon-btn" data-act="close" aria-label="Close">${icon('x',20)}</button></div>
    <div class="dialogbody">${content}<div id="dialog-error" role="alert"></div></div>`
  if (!modal.open) modal.showModal()
}
function footer(action, label, extra='') {
  return `<div class="buttons"><button type="button" class="btn" data-act="close">Cancel</button><button class="btn primary ${extra}" data-act="${action}">${label}</button></div>`
}
async function load(eid=localStorage[apiBase+'exam'], sid=localStorage[apiBase+'sheet'], page='review') {
  const data = await request('state?exam=' + encodeURIComponent(eid || ''))
  exams = data.exams
  exam = data.exam
  sheets = data.sheets
  sheet = sheets.find(s=>s.id===Number(sid)) || sheets[0]
  localStorage[apiBase+'exam'] = exam.id
  show(page)
}
function show(page) {
  modal.close()
  tab = page
  firstQuestion = 0
  keyDraft = null
  if (sheet) localStorage[apiBase+'sheet'] = sheet.id
  render()
  window.scrollTo(0,0)
}
const pages = {review:'Sheet review', key:'Answer key', results:'Results'}
function render() {
  document.title = pages[tab] + ' · OMRdesk'
  $('nav').innerHTML = Object.entries(pages).map(([id, title])=>`<button data-act="${id}" class="${id===tab?'active':''}">${icon(id)}${title}</button>`).join('')
  const action = tab==='review' ? `<button data-act="upload" class="btn primary">${icon('upload')} Upload sheets</button>` :
    tab==='results' && sheets.length ? `<a class="btn primary" href="${apiBase}exams/${exam.id}/results.csv">${icon('download')} Export CSV</a>` : ''
  $('#main').innerHTML = `<section class="titlebar">
    <div><div class="examtitle"><h1><button data-act="switch" title="Switch exam">${esc(exam.name)} ${icon('down',22,2.3)}</button></h1>
    ${exam.sample?'<span class="sample">Demo</span>':''}</div>
    <div class="scheme"><span>${exam.answers.length} questions</span><i></i><span><b class="green">+${exam.reward/100}</b> correct</span><i></i><span><b class="red">${exam.penalty?'−'+exam.penalty/100:0}</b> incorrect</span><i></i><span>0 blank</span></div></div>
    ${action}</section><section id="workspace"></section>`
  if (tab==='review') review()
  if (tab==='key') editKey(false)
  if (tab==='results') results()
}
function emptyState(){
  return `<section class="card empty"><span class="fileicon">${icon('layers',30)}</span><h2>Ready for your first sheet</h2>
  <p>Your answer key is saved. Upload one image per student to start reviewing.</p>
  <button class="btn primary" data-act="upload">${icon('upload')} Upload sheets</button></section>`
}
function review() {
  if (!sheet) {
    $('#workspace').innerHTML=emptyState()
    return
  }
  const ready=sheet.grids.length>0
  const end=Math.min(exam.answers.length,firstQuestion+reviewSize)
  const ranges=exam.answers.length>reviewSize?`<div class="ranges">
    <button class="icon-btn" data-act="range" data-start="${firstQuestion-reviewSize}" aria-label="Previous questions" ${firstQuestion?'':'disabled'}>${icon('back')}</button>
    <select aria-label="Question range">${Array.from({length:Math.ceil(exam.answers.length/reviewSize)},(_,i)=>{
      const start=i*reviewSize
      return `<option value="${start}" ${start===firstQuestion?'selected':''}>Q${start+1} – Q${Math.min(start+reviewSize,exam.answers.length)}</option>`
    }).join('')}</select>
    <button class="icon-btn" data-act="range" data-start="${end}" aria-label="Next questions" ${end===exam.answers.length?'disabled':''}>${icon('next')}</button>
  </div>`:''
  $('#workspace').innerHTML = `<div class="layout">
    <section class="card review">
      <div class="toolbar"><div class="filename"><span class="fileicon">${icon('file',20)}</span>
        <button class="name" data-act="details" title="Rename or remove sheet">${esc(sheet.name)} ${icon('down',16)}</button>
      </div>
      <div class="row-actions"><button class="flat" data-act="view">${icon('eye',17)} View sheet</button>
      <button class="flat" data-act="crops">${icon('crop',17)} Adjust crops</button></div></div>
      ${ready ? `${ranges}<div class="qgrid headings"><div>Question</div><div>OMR response</div><div>Answer key</div><div>Correct</div><div>Incorrect</div></div>
      <div id="rows">${exam.answers.slice(firstQuestion,end).map((a,index)=>{
      const i=index+firstQuestion
      return `<div class="qgrid question" id="row-${i}">
      <span class="qno">Q${i+1}</span>
      <button class="scan" data-act="zoom" data-index="${i}" aria-label="Enlarge response ${i+1}"><canvas></canvas>${icon('zoom',17)}</button>
      <div><span class="answer">${esc(a)}</span></div>
      ${['C','I'].map((m,j)=>`<button role="checkbox" data-act="mark" data-index="${i}" data-value="${m}" aria-checked="${sheet.marks[i]===m}" aria-label="Question ${i+1} ${j?'incorrect':'correct'}" class="box ${m}" ${sheet.finished?'disabled':''}><span>${icon(j?'x':'check',17,3.1)}</span></button>`).join('')}
      </div>`}).join('')}</div><div class="review-end">${ranges}<button class="btn small" data-act="${sheet.finished?'results':'finish'}">${sheet.finished?'View results':'Finish review'} ${icon('arrow',16)}</button></div>` : `<div class="empty"><img class="setup-thumb" src="${imageUrl(sheet)}?thumb" alt=""><h2>Outline the answer rows</h2><p>We couldn't identify every row on this sheet. Select the answer areas to create ${exam.answers.length} crops.</p><button class="btn primary" data-act="crops">${icon('crop')} Set up crops</button></div>`}
    </section>
    <aside><section class="card score" id="score"></section>
    <section class="card queue"><div class="queue-header"><h2>Sheet queue <span>${sheets.length}</span></h2>
      <div class="steps">${['back','next'].map((way,i)=>`<button class="icon-btn" data-act="${way}" aria-label="${i?'Next':'Previous'} sheet" ${sheets[sheets.indexOf(sheet)+(i?1:-1)]?'':'disabled'}>${icon(way,17,2)}</button>`).join('')}</div></div>
      <div class="queue-body">${sheets.map(s=>`<button class="sheet-item ${s===sheet?'current':''}" data-act="select" data-id="${s.id}">
        <img loading="lazy" src="${imageUrl(s)}?thumb" alt="">
        <span class="item-text"><strong>${esc(s.name)}</strong><small>${status(s)}</small></span>
        ${s.finished?icon('complete',18):s===sheet?icon('next',18,2):''}</button>`).join('')}</div>
    </section>
    <div id="saved"></div>
    </aside></div>`
  score()
  $$('.ranges select').forEach(select=>select.onchange=()=>jump(+select.value))
  const item = $('.current'), queue = $('.queue-body')
  if(item) queue.scrollTop = item.offsetTop - queue.offsetTop - 10
  if (ready) drawCrops(sheet)
}
function jump(start){
  firstQuestion=start
  review()
  $('.review').scrollIntoView()
}
function status(s) {
  if (s.finished) return 'Completed'
  if (!s.grids.length) return 'Needs crops'
  return s===sheet && tab==='review' || s.correct+s.incorrect>0 ? 'In review' : 'Pending'
}
async function drawCrops(s) {
  const scan = new Image()
  scan.src=imageUrl(s)
  try { await scan.decode() } catch { toast('Scan unavailable. Reload the page.',true);return }
  if (sheet!==s || !$('#rows')) return
  let i=0
  for (const g of s.grids) {
    const w=scan.width*g.w, h=scan.height*g.h/g.rows
    for(let r=Math.max(0,firstQuestion-i);r<g.rows && i+r<firstQuestion+reviewSize;r++) {
      const canvas=$('#row-'+(i+r)+' canvas')
      canvas.width=Math.max(1,Math.round(w))
      canvas.height=Math.max(1,Math.round(h))
      canvas.getContext('2d').drawImage(scan,scan.width*g.x,scan.height*g.y+r*h,w,h,0,0,canvas.width,canvas.height)
    }
    i+=g.rows
  }
}
function score() {
  if(!$('#score')) return
  const total=exam.answers.length
  const s=sheet
  let offset=0
  const data=[['Correct',s.correct,'green'],['Incorrect',s.incorrect,'red'],['Blank',s.blank,'gray']]
  const segments=data.map(([,count,color])=>{
    if(!count) return ''
    const length=count*100/total
    const gap=length===100?0:Math.min(1,length*.12)
    const ring=`<circle cx="64" cy="64" r="56" pathLength="100" stroke="var(--${color})" stroke-dasharray="${length-gap} 100" stroke-dashoffset="${-offset}" />`
    offset+=length
    return ring
  }).join('')
  $('#score').innerHTML = `<div class="score-header"><h2>Score summary</h2><span class="live">${s.finished ? icon('check',14)+' Final':'<i></i> Live'}</span></div>
    <div class="score-flex"><div class="ring"><svg viewBox="0 0 128 128" fill="none" stroke-width="11">${segments}</svg>
    <div class="score-number" aria-live="polite"><strong style="font-size:${Math.min(33,110/Math.max(1,String(s.score).length))}px">${s.score}</strong><span>out of ${s.maximum}</span></div></div>
    <div class="legend">${data.map(([name,count,color])=>`<div><i style="background:var(--${color})"></i>${name}<b>${count}</b></div>`).join('')}</div></div>
    <div class="score-footer"><button data-act="${s.finished?'reopen':s.grids.length?'finish':'crops'}" class="btn primary full">${s.finished?'Reopen review':s.grids.length?'Finish review':'Set up crops'} ${icon('arrow',18)}</button>
    <p>${s.finished?'Review complete. Marks are locked.':'Leave blank responses unchecked.'}</p></div>`
  savedStatus()
}
function savedStatus(){
  if ($('#saved')) $('#saved').innerHTML = failed?'Save failed. Reload to retry.':pending?'Saving…':icon('cloud',17)+' All changes saved'
}
async function updateSheet(s, data, method='PATCH') {
  return request('sheets/'+s.id, method, {revision:exam.revision, version:s.version,...data})
}
function mark(i,value) {
  if(sheet.finished || failed) return
  const s=sheet
  const checked=s.marks[i]===value?'-':value
  const marks=s.marks.slice(0,i)+checked+s.marks.slice(i+1)
  s.marks=marks
  $$('#row-'+i+' .box').forEach(b=>b.setAttribute('aria-checked',b.dataset.value===checked))
  pending++
  savedStatus()
  saving=saving.then(async ()=>{
    if(failed) return
    const result=await updateSheet(s,{marks})
    Object.assign(s,result,{marks:s.marks})
    score()
  }).catch(err=>{
    failed=true
    fail(err)
  }).finally(()=>{
    pending--
    savedStatus()
  })
}
window.addEventListener('beforeunload',e=>{
  if (pending || keyDraft?.dirty) {e.preventDefault(); e.returnValue=true}
})
