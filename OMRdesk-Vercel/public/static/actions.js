function help(){
  dialog('How to review sheets',`<div class="guide">
    <h3>1. Set the answer key</h3><p>Choose New exam. Upload an Excel, CSV or TXT list with one answer per row, or type the answers. Set correct marks and a penalty. A penalty of 0 disables negative marking.</p>
    <h3>2. Check the crops</h3><p>Upload one upright scan per student. For a multi-column sheet, check that answers run down each column from left to right. Use Adjust crops to set the order or fix misaligned rows.</p>
    <h3>3. Mark each response</h3><p>Click a crop to enlarge it. Select Correct or Incorrect, or click the selected box again to clear it. Leave both boxes empty for a blank answer.</p>
    <h3>4. Finish and export</h3><p>Marks save automatically on this device. Finish review locks the score until you reopen it. Download all scores from Results.</p>
    <div class="buttons"><a class="btn full" href="/static/demo-80/maths-demo-80.zip" download="maths-demo-80.zip">${icon('download')} Download 80-question demo</a></div></div>`)
}
function finish(){
  dialog('Finish review?',`<p><b>${esc(sheet.name)}</b> will be saved with a score of <b>${sheet.score} / ${sheet.maximum}</b>.</p>
    <p class="notice">${sheet.correct} correct · ${sheet.incorrect} incorrect · ${sheet.blank} blank</p>
    <p>Every unchecked response counts as blank and earns 0 marks. You can reopen the review later.</p>
    ${footer('confirm-finish','Finish review')}`)
}
function zoom(i){
  const src=$('#row-'+i+' canvas')
  dialog('Question '+(i+1),`<img class="enlarged" src="${src.toDataURL()}" alt="Response ${i+1}">
    <div class="zoom-key"><h3>Answer key</h3><span class="answer">${esc(exam.answers[i])}</span></div>`,'zoom')
}
function details(){
  dialog('Sheet details',`<label>Sheet or student name<input id="rename" maxlength="150" value="${esc(sheet.name)}"></label>
    <div class="buttons"><button class="flat red" data-act="delete">${icon('trash',17)} Remove</button>
    <button class="btn primary" data-act="rename">Save name</button></div>`)
}
function switcher(){
  dialog('Switch exam',`<div class="picker">${exams.map(e=>`<button data-act="choose" data-id="${e.id}">${esc(e.name)} ${exam.id===e.id?icon('check'):''}</button>`).join('')}</div>
  <button class="btn full" data-act="new">${icon('plus')} New exam</button>`)
}
let busy=false
async function act(b){
  const {act,id,index,value}=b.dataset
  if(busy || uploading) return
  if(act==='mark') return mark(+index,value)
  if(act==='close') return modal.close()
  if(act==='help') return help()
  if(act==='view') return dialog(sheet.name,`<img id="source" src="${imageUrl(sheet)}" alt="Full OMR sheet"><div class="buttons"><button class="btn" data-act="crops">${icon('crop')} Adjust crops</button></div>`,'view')
  if(act==='zoom') return zoom(+index)
  if(act==='details') return details()
  if(act==='switch') return switcher()
  if(act==='delete') return dialog('Remove sheet?',`<p>This will permanently delete <b>${esc(sheet.name)}</b> and its marks from this exam.</p>${footer('confirm-delete','Remove sheet','danger')}`)
  if(act==='browse') return $('#files').click()
  if(failed) return toast('Reload to see saved marks before continuing.',true)
  if(keyDraft?.dirty && !confirm('Discard unsaved changes to the answer key?')) return
  busy=true
  try {
    await saving
    if(failed) return
    switch(act){
      case 'choose': await load(+id); break
      case 'range':jump(+b.dataset.start);break
      case 'new': show('key');editKey(true); break
      case 'key': case 'review': case 'results':show(act);break
      case 'select': sheet=sheets.find(s=>s.id===+id);show('review');break
      case 'back':case 'next': sheet=sheets[sheets.indexOf(sheet)+(act==='next'?1:-1)] || sheet;show('review');break
      case 'upload': uploadDialog(); break
      case 'send': await uploadFiles();break
      case 'crops': editCrops();break
      case 'save-crops': await saveCrops();break
      case 'finish': finish();break
      case 'confirm-finish':case 'reopen': {
        const done=act==='confirm-finish'
        Object.assign(sheet,await updateSheet(sheet,{finished:done}))
        show('review')
        if(done) {
          const next=sheets.find(s=>!s.finished)
          dialog('Review complete',`<p><b>${esc(sheet.name)}</b> scored <b>${sheet.score} / ${sheet.maximum}</b>.</p>
          <div class="buttons"><button class="btn ${next?'':'primary'}" data-act="results">View results</button>
          ${next?`<button class="btn primary" data-act="select" data-id="${next.id}">Next sheet ${icon('arrow')}</button>`:''}</div>`)
        }
        break
      }
      case 'rename':Object.assign(sheet,await updateSheet(sheet,{name:$('#rename').value}));show('review');break
      case 'confirm-delete': await updateSheet(sheet,{},'DELETE');await load(exam.id);break
    }
  } finally {busy=false}
}
document.addEventListener('click',e=>{
  const button=e.target.closest('[data-act]')
  if(button && !button.disabled) act(button).catch(fail)
})
$('#new').innerHTML=icon('plus',17)+' New exam'
$('#help').innerHTML=icon('help',21)
load().catch(err=>{
  $('#main').innerHTML=`<section class="card empty"><h2>Unable to open the workspace</h2><p>${esc(err.message)}</p><a class="btn" href="/">Try again</a></section>`
})
