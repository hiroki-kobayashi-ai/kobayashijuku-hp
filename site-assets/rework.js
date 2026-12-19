(()=>{
 const q=(s,c=document)=>c.querySelector(s),all=(s,c=document)=>Array.from(c.querySelectorAll(s))
 function deep(){
  if(!location.hash||location.hash.length<2)return
  const e=document.getElementById(decodeURIComponent(location.hash.slice(1)))
  if(!e)return
  let found=false
  for(let node=e;node;node=node.parentElement)if(node.matches('details.moreCopy')){node.open=true;found=true}
  if(found)requestAnimationFrame(()=>e.scrollIntoView({block:'start',behavior:'instant'}))
 }
 if(q('.catalogueGuide')){
  const input=q('#catalogueFind'),groups=all('.catalogueGroup')
  const normalize=t=>t.normalize('NFKC').replace(/\s/g,'').toLowerCase()
  function filter(){
   let n=0,video=false
   const key=normalize(input.value)
   for(const group of groups){
    const cards=all('.catalogueItem',group)
    if(!cards.length && group.querySelector('.vd[data-id]')){
     group.hidden=!!key&&!normalize(group.textContent).includes(key)
     if(!group.hidden)video=true
     continue
    }
    for(const card of cards){
     card.hidden=!!key&&!normalize(card.textContent+q('h2',group).textContent).includes(key)
     if(!card.hidden)n++
    }
    group.hidden=cards.every(c=>c.hidden)
   }
   q('#catalogueCount').textContent=key?(n?n+'件':video?'研修動画の見本':'該当なし'):'全'+n+'件'
  }
  input.addEventListener('input',filter)
  for(const link of all('.quickCategories a'))link.addEventListener('click',()=>{input.value='';filter()})
  for(const a of all('a[href^="#detail-"]'))a.addEventListener('click',()=>{const target=document.getElementById(a.hash.slice(1));if(target)target.open=true})
  filter()
 }
 deep();window.addEventListener('hashchange',deep)
 const dialog=q('.cropDialog')
 if(dialog){
  q('button',dialog).onclick=()=>dialog.close()
  dialog.addEventListener('click',e=>{if(e.target===dialog)dialog.close()})
  all('.regionZoom').forEach(btn=>btn.onclick=()=>{
   const part=q('svg',btn).cloneNode(true)
   q('div',dialog).replaceChildren(part)
   dialog.setAttribute('aria-label',btn.getAttribute('aria-label'))
   dialog.showModal()
  })
 }
 const reduce=matchMedia('(prefers-reduced-motion:reduce)')
 const active=new Set(),disabled=()=>reduce.matches||document.body.classList.contains('sunPause')
 function plate(fig) {
  const thumb=q('img',fig),data=thumb&&window.localPlates?.[thumb.src.split('/').pop()]
  if(!data||disabled())return
  const svg=new DOMParser().parseFromString(data,'image/svg+xml').documentElement
  if(svg.localName!=='svg')return
  svg.classList.add('drawing')
  svg.setAttribute('role','img');svg.setAttribute('aria-label',thumb.alt)
  thumb.replaceWith(svg)
  const segments=all('.plate>*',svg)
  for(const [i,part] of segments.entries()){
   const path=part.localName==='path'&&part.getAttribute('stroke')!=='none'
   const bar=part.localName==='rect'&&part.height.baseVal.value>part.width.baseVal.value
   const delta=Math.min(24,i)*39
   let frames
   if(path){
    const len=part.getTotalLength()
    frames=[{strokeDasharray:String(len),strokeDashoffset:String(len)},{strokeDasharray:String(len),strokeDashoffset:'0'}]
   }else if(bar)frames=[{transform:'scaleY(.04)'},{transform:'scaleY(1)'}]
   else if(part.localName==='g')frames=[{opacity:0},{opacity:1}]
   else frames=[{opacity:.18,transform:'translateX(-9px)'},{opacity:1,transform:'translateX(0)'}]
   const anim=part.animate(frames,{delay:delta,duration:path?720:510,fill:'backwards',easing:'cubic-bezier(.16,.69,.35,1)'})
   active.add(anim);anim.onfinish=()=>active.delete(anim)
  }
  fig.addEventListener('pointermove',ev=>{
   if(disabled()||ev.pointerType==='touch')return
   const r=fig.getBoundingClientRect()
   svg.style.setProperty('--rx',((.5-(ev.clientY-r.top)/r.height)*11)+'deg')
   svg.style.setProperty('--ry',(((ev.clientX-r.left)/r.width-.5)*16)+'deg')
  })
  fig.addEventListener('pointerleave',()=>{svg.style.removeProperty('--rx');svg.style.removeProperty('--ry')})
 }
 function end(){if(disabled())for(const anim of active)anim.finish()}
 reduce.addEventListener('change',end)
 new MutationObserver(end).observe(document.body,{attributeFilter:['class']})
 const draw=new IntersectionObserver(entries=>entries.forEach(o=>{
   if(o.isIntersecting){o.target.classList.add('diagramShown');draw.unobserve(o.target);plate(o.target)}
 }),{threshold:.12})
 for(const a of all('.diagram,.jobRoute')){if(reduce.matches)a.classList.add('diagramShown');else draw.observe(a)}
})()
