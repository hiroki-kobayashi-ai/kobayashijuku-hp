;(()=>{
 const one=s=>document.querySelector(s),all=s=>Array.from(document.querySelectorAll(s)),B=document.body,domain=Number(B.dataset.domain)
 const base=B.dataset.root+'site-assets/',quiet=matchMedia('(prefers-reduced-motion:reduce)'),phone=matchMedia('(max-width:760px)')
 const connected=false,site=['Kobayashi','Lasalle','Hoken'][domain],header=one('header.hd'),orb=one('.sunOrb')
 let paused=quiet.matches,playing=[],scene=null,previous='',locked=false,items={},settings={Kobayashi:'K1',Lasalle:'L1',Secondary:'A1'}
 const load=path=>new Promise((ok,fail)=>{const s=document.createElement('script');s.onload=ok;s.onerror=fail;s.src=base+path;document.head.append(s)})
 const initOrb=async code=>{
   if(!orb)return
   try{
    if(!window.THREE)await load('three.min.js')
    if(!window.sculpture)await load('crystal.js')
    await load(code+'.js')
    if(scene){scene.stop();scene.canvas.remove()}
    scene=window.sculpture(orb,window.emblemData,site,()=>paused)
    if(scene){orb.classList.add('ready');window.sunScene=scene}
   }catch(e){orb.classList.remove('ready')}
 }
 let logo=''
 function marks(active){
  active={Kobayashi:'K1',Lasalle:'L1'}
  settings=active
  for(const el of all('[data-logo]')){
   const c=active[el.dataset.logo==='Hoken'?'Lasalle':el.dataset.logo]
   if(c&&/^[LKA][1-3]$/.test(c)&&!el.src.endsWith('/'+c+'.svg'))el.src=base+c+'.svg'
  }
  const current=active[domain?'Lasalle':'Kobayashi']
  if(current&&logo!==current){logo=current;initOrb(current)}
 }
 // Use the full-size company screenshot in the zoom view.
 const dlg=one('#sunModal')
 all('.sunZoom').forEach(button=>button.onclick=()=>{dlg.querySelector('img').src=button.querySelector('img').src;dlg.showModal()})
 dlg.onclick=e=>{if(e.target===dlg||e.target.tagName==='BUTTON')dlg.close()}
 const viewport=new IntersectionObserver(rows=>rows.forEach(r=>{
  if(r.isIntersecting){r.target.classList.add('sunSeen','in');viewport.unobserve(r.target)}
 }),{rootMargin:'80px 0px',threshold:0})
 all('[data-rise],.rv').forEach(el=>viewport.observe(el))
 let scheduled=false
 function scroll(){
  scheduled=false;let t=scrollY
  one('.sunProgress').style.transform='scaleX('+Math.min(1,t/Math.max(1,document.documentElement.scrollHeight-innerHeight))+')'
  if(!paused&&t<innerHeight*1.35){
   const z=Math.max(0,Math.min(t/innerHeight,1))
   B.style.setProperty('--drift',Math.round(z*22)+'px')
  }
  if(header)header.classList.toggle('solid',t>24)
  one('.totop')?.classList.toggle('on',t>600)
 }
 addEventListener('scroll',()=>{if(!scheduled){scheduled=true;requestAnimationFrame(scroll)}},{passive:true})
 scroll()
 const watch=new IntersectionObserver(rows=>rows.forEach(r=>{r.target._inside=r.isIntersecting;sync()}),{threshold:.08})
 function sync(){
  B.classList.toggle('sunPause',paused)
  const btn=one('#sunPause')
  btn.setAttribute('aria-pressed',String(paused));btn.textContent=paused?'▶':'Ⅱ'
  btn.title=paused?'動かす':'動きを止める';btn.setAttribute('aria-label',btn.title)
  for(const v of playing){
   if(paused||document.hidden||!v._inside){v.pause();continue}
   v.play().catch(()=>{})
  }
 }
 quiet.onchange=()=>{paused=quiet.matches;sync()}
 one('#sunPause').onclick=()=>{paused=!paused;sync()}
 document.addEventListener('visibilitychange',sync)
 function draw(){
  for(const v of playing){watch.unobserve(v);v.pause();v.removeAttribute('src');v.load();v.remove()}
  playing=[]
  for(const el of all('[data-slot]')){
   const chosen=phone.matches&&el.dataset.small&&items[el.dataset.small]?el.dataset.small:el.dataset.slot
   const a=items[chosen]||{}
   let img=el.querySelector('.sunStill')
   if(!img)continue
   if(!img.dataset.start)img.dataset.start=img.src
   const uri=a.still||img.dataset.start
   if(uri!==img.src){img.onerror=()=>{img.onerror=null;img.src=img.dataset.start};img.src=uri}
   el.dataset.applied=a.still||a.film?chosen:''
   if(a.film){
    const v=document.createElement('video')
    v.muted=true;v.defaultMuted=true;v.loop=true;v.playsInline=true;v.preload='metadata';v.src=a.film
    v.className='sunFootage';v.setAttribute('aria-hidden','true')
    v.onplaying=()=>v.classList.add('available');v.onerror=()=>v.remove()
    el.append(v);playing.push(v);watch.observe(v)
   }
  }
  sync()
 }
 phone.addEventListener('change',draw)
 sync();marks(settings);draw()
 for(const a of all('a[href^="#"]')){
  a.addEventListener('click',()=>{if(one('#mn'))one('#mn').checked=false
   const el=document.getElementById(a.hash.slice(1))
   if(el&&el.closest('details'))el.closest('details').open=true
   if(el&&el.closest('.view')&&!el.closest('.view').offsetHeight){
    const nav=one('[data-v="'+el.closest('.view').dataset.name+'"]');if(nav)nav.click()
    setTimeout(()=>el.scrollIntoView(),150)
   }
  })
 }
 for(const btn of all('.taglist button')){
  btn.addEventListener('click',()=>{
   for(const el of all('.taglist button'))el.classList.toggle('on',el===btn)
   for(const card of all('.cols .col'))card.hidden=!!btn.dataset.tag&&card.dataset.tag!==btn.dataset.tag
  })
 }
 for(const a of all('header.hd nav a'))a.addEventListener('click',()=>{if(one('#mn'))one('#mn').checked=false})
 const toggle=one('label.mnb')
 if(toggle&&one('#mn')){
  toggle.tabIndex=0;toggle.setAttribute('role','button')
  const reflect=()=>toggle.setAttribute('aria-expanded',String(one('#mn').checked))
  reflect();one('#mn').addEventListener('change',reflect)
  toggle.addEventListener('keydown',e=>{if(['Enter',' '].includes(e.key)){e.preventDefault();toggle.click()}})
  addEventListener('keydown',e=>{if(e.key==='Escape'){one('#mn').checked=false;reflect()}})
 }
 // Render the informational numbers independently of remote analytics.
 for(const number of all('[data-count]')){
  const goal=Number(number.dataset.count)
  if(Number.isFinite(goal)&&goal>0){
   number.textContent=goal.toLocaleString('ja-JP')
   if(!paused){
    const ob=new IntersectionObserver(entries=>{if(entries.some(v=>v.isIntersecting)){
     ob.disconnect()
     const start=performance.now()
     function step(t){const f=paused?1:Math.min(1,(t-start)/1100);number.textContent=Math.round(goal*(1-(1-f)**3)).toLocaleString('ja-JP');if(f<1)requestAnimationFrame(step)}
     requestAnimationFrame(step)
    }})
    ob.observe(number)
   }
  }
 }
 for(const table of all('table'))if(table.scrollWidth>table.parentElement.clientWidth&&table.parentElement.tagName!=='TD'){
   const parent=document.createElement('div');parent.className='sunTable';parent.tabIndex=0;table.replaceWith(parent);parent.append(table)
 }
 if(B.dataset.forward&&connected&&!location.search.includes('review-root'))location.replace(B.dataset.forward+location.search+location.hash)
})()
