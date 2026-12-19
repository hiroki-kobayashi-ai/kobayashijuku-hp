document.addEventListener('DOMContentLoaded',()=>{
const reduced=matchMedia('(prefers-reduced-motion: reduce)').matches
const figures=[...document.querySelectorAll('figure.edition-photo:not(.wide-intro),.process-block, .casephoto,.journey,.metricNumber')];
if(!reduced&&window.IntersectionObserver){
 const obs=new IntersectionObserver(items=>items.forEach(r=>{
 if(!r.isIntersecting)return;obs.unobserve(r.target);const item=r.target
 const pic=item.querySelector('.edshot');
 if(pic)pic.animate([{clipPath:'inset(0 2% 0 0)',opacity:.68},{clipPath:'inset(0)',opacity:1}],{duration:630,easing:'cubic-bezier(.16,.6,.2,1)'});
 if(item.classList.contains('journey'))item.querySelectorAll('li').forEach((el,i)=>el.animate([{opacity:.56,transform:'translateX(-6px)'},{opacity:1,transform:'translateX(0)'}],{duration:430,delay:i*90}));
 }),{rootMargin:'0px 0px -3%'});figures.forEach(el=>obs.observe(el));
 const numbers=document.querySelectorAll('.bizPlot strong,.bizPlot .num,.businessData strong,.bizEvidence b,.bizEvidence strong');
 const counts=new IntersectionObserver(rows=>rows.forEach(({isIntersecting,target:t})=>{if(!isIntersecting)return;counts.unobserve(t);if(t.children.length||!/^[0-9][0-9,.]*(%|歳|件|社)?$/.test(t.innerText.trim()))return;const s=t.innerText.trim(),v=parseFloat(s.replaceAll(',','')),d=s.match(/\.(\d+)/)?.[1].length||0,u=s.replace(/[\d,.]/g,''),start=performance.now();function tick(time){const x=Math.min(1,(time-start)/720);t.textContent=x===1?s:(v*(1-(1-x)**3)).toLocaleString('ja-JP',{maximumFractionDigits:d,minimumFractionDigits:d})+u;if(x<1)requestAnimationFrame(tick)}requestAnimationFrame(tick)}));numbers.forEach(el=>counts.observe(el))
}
document.querySelectorAll('.journey a').forEach(a=>a.addEventListener('click',()=>{let t=document.getElementById(a.hash.slice(1));for(let e=t;e;e=e.parentElement)if(e.tagName=='DETAILS')e.open=true}))
})

document.addEventListener('DOMContentLoaded',()=>{
function unfold(){if(!location.hash)return;let el=document.getElementById(decodeURIComponent(location.hash.slice(1)));if(!el)return;let par=el.closest('details.ed-group');if(par){par.open=true;setTimeout(()=>par.scrollIntoView({block:'start'}),40)}}
window.addEventListener('hashchange',unfold);unfold()
})

document.addEventListener('DOMContentLoaded',()=>{const btn=document.querySelector('.all18');if(!btn)return;const list=[...document.querySelectorAll('.ed-group')];function sync(){btn.textContent=list.every(e=>e.open)?'すべての項目を閉じる':'すべての項目を開く'}list.forEach(e=>e.addEventListener('toggle',sync));btn.addEventListener('click',()=>{const open=!list.every(e=>e.open);list.forEach(e=>e.open=open);sync()});window.addEventListener('beforeprint',()=>list.forEach(e=>e.open=true))})
// chapter18

;document.addEventListener('DOMContentLoaded', function avoidCoveringTable28(){
 const toTop=document.querySelector('a.totop');
 if(!toTop)return;
 const fields=[...document.querySelectorAll('table,.rates,.calculator,form,.orderArea,.credentialList,.bizPlot,.regionZoom')];
 let queued=false;
 function check(){
  queued=false;
  const t=toTop.getBoundingClientRect();
  const blocked=fields.some(el=>{
   const r=el.getBoundingClientRect();
   return r.width>0&&r.height>0&&r.left<t.right+6&&r.right>t.left-6&&r.bottom>t.top-6&&r.top<t.bottom+6;
  });
  if(blocked)toTop.style.setProperty('visibility','hidden','important');
  else toTop.style.removeProperty('visibility');
 }
 const update=()=>{if(!queued){queued=true;requestAnimationFrame(check)}};
 ['scroll','resize','load'].forEach(n=>window.addEventListener(n,update,{passive:true}));
 document.addEventListener('toggle',update,true);
 check();
});

;document.addEventListener('DOMContentLoaded',function moveMotionControl30(){
 const btn=document.getElementById('sunPause');
 const f=document.querySelector('.sunHero.photoHead .wide-intro');
 if(!btn||!f||btn.closest('.opening'))return;
 f.classList.add('motionControl30');
 f.append(btn);
});