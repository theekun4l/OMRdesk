let areas=[]
function editCrops(){
  areas=sheet.grids.map(g=>({...g}))
  const count=exam.answers.length
  dialog('Adjust crops',`<div class="crop-layout">
    <div class="preview">
      <div class="zoom-controls"><button class="icon-btn" id="minus" aria-label="Zoom out">${icon('minus')}</button>
      <span id="scale">100%</span><button class="icon-btn" id="plus" aria-label="Zoom in">${icon('plus')}</button></div>
      <div id="viewport"><div id="paper"><img src="${imageUrl(sheet)}" draggable="false" alt="Sheet to crop"><div id="overlay"></div></div></div>
    </div>
    <div class="settings">
      <h3>Answer areas</h3>
      <p>Drag a box around the bubbles, from just above the first row to just below the last. Draw each column separately in question order.</p>
      <p>Drag a box to move it. Pull its lower right corner to resize.</p>
      <div id="areas"></div>
      <div class="edit-head"><b id="row-count"></b><button class="flat" id="clear">Clear all</button></div>
      <label class="reuse"><input type="checkbox" id="reuse" ${exam.layout?'checked':''}>Use this layout for unmarked sheets and future uploads in this exam</label>
      ${sheet.correct+sheet.incorrect || sheet.finished?'<div class="notice">Saving keeps existing checks. Verify them again after adjusting the crops.</div>':''}
      <button class="btn primary full" data-act="save-crops">Save crops</button>
    </div></div>`,'crop-dialog')
  const overlay=$('#overlay'), paper=$('#paper'), viewport=$('#viewport')
  let zoom=1, drag
  function fit(){
    const im=paper.querySelector('img')
    if(!im.naturalWidth)return
    const base=Math.min(viewport.clientWidth-32,(viewport.clientHeight-32)*im.naturalWidth/im.naturalHeight)
    paper.style.width=Math.round(base*zoom)+'px'
    $('#scale').textContent=Math.round(zoom*100)+'%'
    $('#minus').disabled=zoom<=1
    $('#plus').disabled=zoom>=4
  }
  paper.querySelector('img').onload=fit
  const observer=new ResizeObserver(fit)
  observer.observe(viewport)
  modal.addEventListener('close',()=>observer.disconnect(),{once:true})
  $('#plus').onclick=()=>{zoom=Math.min(4,zoom+.5);fit()}
  $('#minus').onclick=()=>{zoom=Math.max(1,zoom-.5);fit()}
  function total(){
    return areas.reduce((n,g)=>n+g.rows,0)
  }
  function draw(){
    let start=1
    overlay.innerHTML=areas.map((g,i)=>{
      const from=start
      start+=g.rows
      const label=$('#range'+i)
      if(label) label.textContent='Q'+from+(g.rows>1?'–'+(start-1):'')
      return `<div class="area" data-area="${i}" style="left:${100*g.x}%;top:${100*g.y}%;width:${g.w*100}%;height:${g.h*100}%;background-size:100% ${100/Math.max(g.rows,1)}%"><span>${i+1}</span><i></i></div>`
    }).join('')
    $('#row-count').textContent=total()+' / '+count+' rows'
    $('[data-act=save-crops]').disabled=total()!==count || areas.some(g=>g.rows<1 || !Number.isInteger(g.rows))
  }
  function controls(){
    $('#areas').innerHTML=areas.map((g,i)=>`<div class="area-row"><b>${i+1}</b><span id="range${i}"></span><input type="number" data-num="${i}" min="1" max="${count}" aria-label="Rows in area ${i+1}" value="${g.rows}"> rows
      <button class="icon-btn" aria-label="Remove area ${i+1}" data-remove="${i}">${icon('trash',16)}</button></div>`).join('')
    draw()
  }
  $('#areas').oninput=e=>{
    areas[+e.target.dataset.num].rows=Math.max(0,+e.target.value)
    draw()
  }
  $('#areas').onclick=e=>{
    const remove=e.target.closest('[data-remove]')
    if(remove) {areas.splice(+remove.dataset.remove,1);controls()}
  }
  $('#clear').onclick=()=>{areas=[];controls()}
  const clamp=(n,min,max)=>Math.min(max,Math.max(min,n))
  function point(e){
    const r=overlay.getBoundingClientRect()
    return {x:clamp((e.clientX-r.left)/r.width,0,1),y:clamp((e.clientY-r.top)/r.height,0,1)}
  }
  overlay.onpointerdown=e=>{
    if(e.button!==0 || drag) return
    const {x,y}=point(e), el=e.target.closest('.area')
    if(!el && areas.length>=count) return
    const index=el?+el.dataset.area:areas.length
    if(!el) areas.push({x,y,w:0,h:0,rows:Math.max(1,count-total())})
    drag={x,y,index,id:e.pointerId,mode:!el?'add':e.target.tagName==='I'?'resize':'move',orig:{...areas[index]}}
    overlay.setPointerCapture(e.pointerId)
  }
  overlay.onpointermove=e=>{
    if(!drag || e.pointerId!==drag.id) return
    const p=point(e), {x,y,index,mode,orig}=drag, g=areas[index]
    if(mode==='move'){
      g.x=clamp(orig.x+p.x-x,0,1-g.w)
      g.y=clamp(orig.y+p.y-y,0,1-g.h)
    }else if(mode==='resize'){
      g.w=clamp(orig.w+p.x-x,.01,1-g.x)
      g.h=clamp(orig.h+p.y-y,.005,1-g.y)
    }else{
      g.x=Math.min(x,p.x);g.y=Math.min(y,p.y)
      g.w=Math.abs(x-p.x);g.h=Math.abs(y-p.y)
    }
    draw()
  }
  overlay.onlostpointercapture=()=>{
    if(!drag) return
    const g=areas[drag.index]
    if(drag.mode==='add' && (g.w<.005 || g.h<.001))areas.pop()
    drag=null
    controls()
  }
  controls()
  fit()
}
async function saveCrops(){
  await updateSheet(sheet,{grids:areas,reuse:$('#reuse').checked})
  await load(exam.id,sheet.id)
  toast('Crops saved. Verify the question order before marking.')
}
