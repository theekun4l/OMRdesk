function editKey(create, imported) {
  const draft = keyDraft = {
    create, dirty:!!imported,
    answers:imported || (create?Array(20).fill(''):[...exam.answers])
  }
  const disabled = !create && sheets.length ? 'disabled' : ''
  if(create) {
    $('.titlebar').innerHTML='<h1>New exam</h1>'
    $('nav .active')?.classList.remove('active')
    $('nav [data-act="key"]').classList.add('active')
  }
  $('#workspace').innerHTML=`<form class="card editor">
    <div class="edit-head"><h2>Answer key</h2><span class="sub">Blank responses always score 0.</span></div>
    <div class="list-upload">
      <input id="list-file" type="file" accept=".xlsx,.csv,.txt" hidden>
      <button type="button" class="btn" id="import">${icon('upload')} Upload answer list</button>
      <div><b>Excel (.xlsx), CSV or TXT</b><p>Use one answer per row, with optional question numbers. The list sets the question count.</p></div>
      <a download href="/static/answer-key.csv">${icon('download',16)} Template</a>
    </div>
    <div class="parameters">
    <label>Exam name<input id="examname" maxlength="150" placeholder="e.g. Chemistry Test 02" required value="${create?'':esc(exam.name)}"></label>
    <label>Questions<input id="count" type="number" min="1" value="${draft.answers.length}" required ${disabled}></label>
    <label>Options per row<select id="options" ${disabled}>${[2,3,4,5,6,7,8].map(n=>`<option ${n===(create?4:exam.options)?'selected':''}>${n}</option>`).join('')}</select></label>
    <label>Correct marks (+)<input id="reward" type="number" min="0.01" max="1000" step=".01" value="${create?1:exam.reward/100}" required></label>
    <label>Penalty (−)<input id="penalty" type="number" min="0" max="1000" step=".01" value="${create?0:exam.penalty/100}" required></label></div>
    ${disabled?'<p class="sub">To change the question count or options after uploading sheets, create a new exam.</p>':''}
    <div class="edit-head second"><div><h3>Correct answers</h3><p class="sub">Type one answer per box or paste a list separated by spaces or commas.</p></div><span id="entered"></span></div>
    <div id="answers"></div><div id="page-buttons"></div>
    <div class="buttons"><button type="button" class="btn" data-act="review">Cancel</button><button class="btn primary" type="submit">${icon('check')} ${create?'Create exam':'Save answer key'}</button></div>
  </form>`
  const count=$('#count'), answers=$('#answers')
  let page=0
  const pageSize=100
  function progress(){
    $('#entered').textContent = Object.values(draft.answers).filter(s=>s.trim()).length + ' / ' + draft.answers.length + ' entered'
  }
  function draw(){
    const start=page*pageSize
    answers.innerHTML=Array.from({length:Math.min(draft.answers.length-start,pageSize)},(_,offset)=>{
      const i=offset+start
      return `<label>Q${i+1}<input maxlength="12" autocomplete="off" autocapitalize="characters" data-i="${i}" value="${esc(draft.answers[i]||'')}" aria-label="Answer ${i+1}"></label>`
    }).join('')
    const pages=Math.ceil(draft.answers.length/pageSize)
    $('#page-buttons').innerHTML=pages>1?`<button type="button" class="btn small" data-step="-1" ${page?'':'disabled'}>Previous</button> Page ${page+1} of ${pages} <button type="button" class="btn small" data-step="1" ${page+1<pages?'':'disabled'}>Next</button>`:''
    progress()
  }
  $('#page-buttons').onclick=e=>{
    if(!e.target.dataset.step) return
    page+=+e.target.dataset.step
    draw()
    $('.second').scrollIntoView()
  }
  function fill(list){
    if(disabled && list.length!==draft.answers.length){
      if(confirm(`This list has ${list.length} answers. The current exam has sheets for ${draft.answers.length} questions. Start a new exam with this list?`)) editKey(true,list)
      return
    }
    draft.answers=list
    count.value=list.length
    page=0
    draft.dirty=true
    draw()
    toast(`${list.length} answers imported. Check the key and save.`)
  }
  $('#import').onclick=()=>$('#list-file').click()
  async function importAnswers(file){
    if(file.size>4200000) return toast('Use a list under 4 MB. Export a large spreadsheet as CSV.',true)
    const body=new FormData()
    body.append('file',file)
    const button=$('#import')
    const submit=$('.editor [type=submit]')
    submit.disabled=true
    button.disabled=true
    try{
      const data=await request('answer-list','POST',body)
      if(keyDraft===draft) fill(data.answers)
    } catch(err){fail(err)}
    finally{button.disabled=false; submit.disabled=false}
  }
  $('#list-file').onchange=e=>{
    const file=e.target.files[0]
    if(!file) return
    e.target.value=''
    importAnswers(file)
  }
  count.onchange=()=>{
    if(!count.validity.valid) return
    if(+count.value>4294967295) {count.value=draft.answers.length;return}
    draft.answers.length=+count.value
    page=0
    draw()
  }
  $('.editor').oninput=e=>{if(e.target.type!=='file')draft.dirty=true}
  answers.oninput=e=>{
    const input=e.target
    draft.answers[+input.dataset.i]=input.value.toUpperCase()
    progress()
  }
  answers.onkeydown=e=>{
    if(e.key==='Enter'){
      e.preventDefault()
      const next=+e.target.dataset.i+1
      if(next%pageSize===0 && next<draft.answers.length){page++;draw()}
      answers.querySelector('[data-i="'+next+'"]')?.focus()
    }
  }
  answers.onpaste=e=>{
    const text=e.clipboardData.getData('text').trim()
    const start=+e.target.dataset.i
    if(start===0 && /[\n\t]/.test(text)){
      e.preventDefault()
      return importAnswers(new File([text],'clipboard.txt'))
    }
    const list=text.split(/[\s,;]+/)
    if(list.length===1) return
    e.preventDefault()
    if(start===0 && !disabled && list.every(a=>a && a.length<=12)) return fill(list.map(a=>a.toUpperCase()))
    if(list.length+start>draft.answers.length || list.some(a=>!a || a.length>12)) {
      toast('Check the answer count and use up to 12 characters per answer.',true)
      return
    }
    list.forEach((a,i)=>draft.answers[start+i]=a.toUpperCase())
    draft.dirty=true
    draw()
    answers.querySelector('[data-i="'+Math.min(start+list.length,draft.answers.length-1)+'"]')?.focus()
  }
  $('.editor').onsubmit=async e=>{
    e.preventDefault()
    const empty=draft.answers.findIndex(a=>!a?.trim())
    if(empty!==-1){
      page=Math.floor(empty/pageSize)
      draw()
      answers.querySelector('[data-i="'+empty+'"]').focus()
      toast(`Enter the answer for Q${empty+1}.`,true)
      return
    }
    const data={name:$('#examname').value,options:+$('#options').value,answers:draft.answers,reward:$('#reward').value,penalty:$('#penalty').value}
    if(!create) {
      data.id=exam.id
      data.revision=exam.revision
      if(sheets.length && draft.answers.some((a,i)=>a.trim()!==exam.answers[i]) &&
        !confirm('Changing answers clears the checks for those questions on every sheet and reopens completed reviews. Save changes?')) return
    }
    const submit=$('.editor [type=submit]')
    submit.disabled=true
    try {
      const result=await request('exams','POST',data)
      await load(result.id)
      toast(create?'Exam created. Your answer key is saved.':'Answer key saved.')
    } catch(err) {fail(err)}
    finally {submit.disabled=false}
  }
  draw()
  if(create) $('#examname').focus()
}

function results(){
  if (!sheets.length) {
    $('#workspace').innerHTML=emptyState()
    return
  }
  $('#workspace').innerHTML=`<section class="card results">
    <div class="edit-head"><h2>Results</h2><span class="sub">${sheets.filter(s=>s.finished).length} of ${sheets.length} sheets completed</span></div>
    <div class="scroll"><table><thead><tr><th>Sheet</th><th>Status</th><th>Correct</th><th>Incorrect</th><th>Blank</th><th>Score</th><th></th></tr></thead>
    <tbody>${sheets.map(s=>`<tr><td>${esc(s.name)}</td><td><span class="${s.finished?'green':''}">${status(s)}</span></td>
    <td>${s.correct}</td><td>${s.incorrect}</td><td>${s.blank}</td><td><b>${s.score}</b> / ${s.maximum}</td>
    <td><button class="btn small" data-act="select" data-id="${s.id}">Review ${icon('next',15)}</button></td></tr>`).join('')}</tbody></table></div>
    <p class="sub">Only completed sheets have final scores. CSV exports include drafts and individual question marks.</p>
  </section>`
}

let uploads=[], uploading=false
async function prepareScan(file){
  if(file.size<=4200000) return file
  const img=await createImageBitmap(file)
  try{
    if(img.width*img.height>36000000)throw new Error('The image exceeds 36 megapixels.')
    const canvas=document.createElement('canvas')
    const ratio=Math.min(1,3200/img.width,4000/img.height)
    for(const scale of [1,.83,.66,.5]){
      canvas.width=Math.round(img.width*ratio*scale)
      canvas.height=Math.round(img.height*ratio*scale)
      const ctx=canvas.getContext('2d')
      ctx.fillStyle='white'
      ctx.fillRect(0,0,canvas.width,canvas.height)
      ctx.drawImage(img,0,0,canvas.width,canvas.height)
      const jpeg=await new Promise(done=>canvas.toBlob(done,'image/jpeg',.9))
      if(jpeg && jpeg.size<=4200000) return new File([jpeg],file.name,{type:'image/jpeg'})
    }
    throw new Error('Use a smaller scan.')
  } finally {img.close()}
}
function uploadDialog(){
  uploads=[]
  dialog('Upload sheets',`<p>Choose one image per student for <b>${esc(exam.name)}</b>. Use upright scans with all answer rows visible.</p>
    ${exam.sample?'<div class="notice">This is the demo exam. <button data-act="new">Create your own exam</button> to use a different answer key.</div>':''}
    <input id="files" type="file" multiple accept="image/png,image/jpeg,image/webp,image/bmp" hidden>
    <button class="drop" data-act="browse">${icon('upload',28)}<b>Choose files or drop them here</b><small>JPG, PNG, WebP or BMP · Up to 25 MB each</small></button>
    <div id="selected" class="sub"></div>
    <p class="sub">${exam.layout?'Your saved crop layout will be applied to every sheet.':'We’ll look for the bubble rows automatically. You can adjust the crops before marking.'}</p>
    ${footer('send','Upload sheets')}`)
  const drop=$('.drop')
  const change=files=>{
    uploads=Array.from(files)
    $('#selected').textContent=uploads.length?uploads.length+' selected · '+uploads.map(f=>f.name).join(', '):''
    $('[data-act=send]').disabled=!uploads.length
  }
  change([])
  $('#files').onchange=e=>change(e.target.files)
  drop.ondragover=e=>{e.preventDefault();drop.classList.add('over')}
  drop.ondragleave=()=>drop.classList.remove('over')
  drop.ondrop=e=>{e.preventDefault();drop.classList.remove('over');change(e.dataTransfer.files)}
}
async function uploadFiles(){
  if(!uploads.length || uploading) return
  uploading=true
  const ids=[], errors=[]
  modal.querySelectorAll('button').forEach(b=>b.disabled=true)
  try {
    for (const f of uploads) {
      $('#selected').textContent=`Uploading ${ids.length+errors.length+1} of ${uploads.length}…`
      try{
        if (f.size>25*1024*1024) throw new Error('Choose a file under 25 MB.')
        const body=new FormData()
        body.append('file',await prepareScan(f))
        body.append('revision',exam.revision)
        const s=await request('exams/'+exam.id+'/sheets','POST',body)
        ids.push(s.id)
      } catch(err) {errors.push(f.name+' — '+err.message)}
    }
    if (ids.length) await load(exam.id, ids[0])
    if(errors.length) {
      dialog(`${ids.length} uploaded, ${errors.length} failed`,`<p>${errors.map(esc).join('<br>')}</p><div class="buttons"><button data-act="close" class="btn">Close</button><button class="btn primary" data-act="upload">Choose files</button></div>`)
    } else {
      toast(ids.length+' uploaded. Verify the crops before marking.')
      if (!sheet.grids.length) editCrops()
    }
  } finally {
    uploading=false
    uploads=[]
    if ($('#files')) modal.querySelectorAll('button').forEach(b=>b.disabled=false)
  }
}
modal.oncancel=e=>{if(uploading)e.preventDefault()}
