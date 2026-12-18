(()=>{const b=document.body,q=s=>document.querySelector(s),all=s=>Array.from(document.querySelectorAll(s))
const optionalNote=q('#v-sonpo .hear h2 small')
if(optionalNote){
 const title=optionalNote.closest('h2')
 title.after(optionalNote)
 optionalNote.style.cssText='display:block;margin:0 0 16px;font-size:15px;line-height:1.8;color:#274443'
}
const stop=q('#sunPause')
if(stop&&q('.opening'))q('.opening').append(stop)
const adjust=()=>{
 for(const el of all('.sunTitle,main h2,main h3,.reading .openingCopy,.view.on h1')){
  if(!el.offsetWidth||el.closest('.vh')||el.querySelector('input,select'))continue
  el.style.removeProperty('font-size')
  let s=parseFloat(getComputedStyle(el).fontSize)
  for(let i=0;i<20;i++){
   if(el.offsetHeight<parseFloat(getComputedStyle(el).lineHeight)*3.12+parseFloat(getComputedStyle(el).paddingBlockStart)+parseFloat(getComputedStyle(el).paddingBlockEnd)||s<=16)break
   s-=1;el.style.setProperty('font-size',s+'px','important')
  }
 }
}
document.fonts.ready.then(adjust)
for(const a of all('[data-v]'))a.addEventListener('click',()=>requestAnimationFrame(adjust))
let id
addEventListener('resize',()=>{clearTimeout(id);id=setTimeout(adjust,90)})
const focus=q('[data-focus]')
if(focus){
 let wait=false
 const draw=()=>{wait=false;let y=focus.getBoundingClientRect().top
  const p=Math.min(1,Math.max(0,(innerHeight-y)/(innerHeight+focus.offsetHeight)))
  focus.style.setProperty('--focus',b.classList.contains('sunPause')?0:p.toFixed(3))}
 addEventListener('scroll',()=>{if(!wait){requestAnimationFrame(draw);wait=true}},{passive:true});draw()
}
const a=q('.kind-product .td-step')
if(a){
 const parts=Array.from(a.children)
 parts.forEach((e,i)=>{e.dataset.phase=['準備','操作','確認・出力'][i]})
}
for(const e of all('a[href="#v-desk"],a[href="#v-ninchi"]'))e.addEventListener('click',event=>{
 event.preventDefault();const name=e.hash.slice(3);q('[data-v="'+name+'"]')?.click()
 requestAnimationFrame(()=>document.getElementById('v-'+name)?.scrollIntoView())
})
for(const el of all('header.hd .nv a'))if(el.textContent.trim()==='CONTACT')el.textContent='ご相談'
})()
