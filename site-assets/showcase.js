/* Desktop and phone share the same silent film and an optional real-time 3D model. */
;(()=>{
 const panel=document.querySelector('.takeoff')
 if(!panel)return
 const $=s=>panel.querySelector(s),player=$('video'),stage=$('.takeoffStage'),art=$('.flight'),bar=$('.takeoffControls'),change=$('.changeArt'),expand=$('.expandFilm'),caption=$('.takeoffDesc'),master=document.getElementById('sunPause')
 if(!player||!master)return
 const paused=()=>document.body.classList.contains('sunPause')
 const movieText=caption.textContent,artText='ドラッグまたは左右の矢印キーで'+(art.querySelector('.sailMark')?'帆':'紙飛行機')+'を回せます。'
 const land=panel.dataset.onEnd==="flight"
 let finished=false
 let inView=true,spatial=false,wanted=0,broken=false,hideTimer=0
 player.muted=true;player.defaultMuted=true;bar.prepend(master)
// In portrait, follow the plane's launch and turn instead of always cropping both edges.
 const portrait=matchMedia('(max-width:720px) and (orientation:portrait)')
 const camera=art.querySelector('.sailMark')
  ?[[0,50],[2.4,55],[4.5,55],[5.9,56],[7.3,62],[8.3,66],[8.9,67],[9.5,50]]
  :[[0,34],[.42,33],[1.45,13],[2.2,16],[3.33,1],[3.68,4],[4.04,68],[4.25,100],[4.68,100],[4.84,82],[5,53],[5.29,19],[5.76,1],[6.33,1],[7.21,35],[8,34]]
 let callback=0
 function align(t){
  if(!portrait.matches)return
  const k=Math.max(1,camera.findIndex(pair=>pair[0]>=Math.min(t,camera[camera.length-1][0])))
  const [a,y]=camera[k-1],[b,z]=camera[k]
  const p=Math.min(1,Math.max(0,(t-a)/(b-a)))
  stage.style.setProperty('--frame-x',(y+(z-y)*p).toFixed(2)+'%')
 }
 function follow(){
  if(callback&&player.cancelVideoFrameCallback)player.cancelVideoFrameCallback(callback)
  callback=0
  if(!portrait.matches){stage.style.removeProperty('--frame-x');return}
  align(player.currentTime)
  if(!player.requestVideoFrameCallback||player.paused)return
  const next=(_,v)=>{
   callback=0
   if(!portrait.matches)return
   align(v.mediaTime)
   if(!player.paused)callback=player.requestVideoFrameCallback(next)
  }
  callback=player.requestVideoFrameCallback(next)
 }
 player.addEventListener('playing',follow)
 player.addEventListener('seeked',()=>align(player.currentTime))
 if(!player.requestVideoFrameCallback)player.addEventListener('timeupdate',()=>align(player.currentTime))
 portrait.addEventListener('change',follow)
 follow()

 function tools(auto=false){
  clearTimeout(hideTimer)
  panel.classList.add('showTools')
  if(auto&&!paused()&&!spatial)hideTimer=setTimeout(()=>panel.classList.remove('showTools'),1550)
 }
 function quiet(){if(!spatial)panel.classList.remove('showTools')}
 function label(){
  const word=spatial?(paused()?'動かす':'動きを止める'):(paused()?'再生':'一時停止')
  master.dataset.action=word
  master.title=word;master.setAttribute('aria-label',word)
 }
 panel.addEventListener('pointermove',e=>{if(e.pointerType==='mouse'&&(e.movementX||e.movementY))tools(true)})
 panel.addEventListener('pointerleave',e=>{if(e.pointerType==='mouse')quiet()})
 bar.addEventListener('pointerenter',e=>{if(e.pointerType==='mouse')clearTimeout(hideTimer)})
 bar.addEventListener('pointerleave',e=>{if(e.pointerType==='mouse')tools(true)})
 master.addEventListener('click',()=>{label();if(paused())tools();else quiet()})
 player.addEventListener('keydown',e=>{
  if(e.key===' '||e.key==='Enter'){e.preventDefault();master.click()}
  if(['ArrowLeft','ArrowRight'].includes(e.key)&&Number.isFinite(player.duration)){
   e.preventDefault();player.currentTime=Math.max(0,Math.min(player.duration-.04,player.currentTime+(e.key==='ArrowLeft'?-1:1)))
  }
 })
 function setMode(on){
  spatial=on;panel.classList.toggle('spatial',on)
  art.inert=!on;art.setAttribute('aria-hidden',String(!on));player.inert=on;player.setAttribute('aria-hidden',String(on))
  change.setAttribute('aria-pressed',String(on))
  change.querySelector('span').textContent=on?'映像に戻る':'3Dを操作'
  caption.textContent=on?artText:movieText
  change.hidden=broken
  if(on){art.dispatchEvent(new Event('resize'));tools()}else quiet()
  sync()
 }
 function sync(){
  let n=++wanted;label()
  if(!inView||document.hidden||spatial||paused()||broken){player.pause();return}
  player.play().catch(error=>{
   if(n!==wanted||player.error||error.name==='AbortError'||paused())return
   master.click()
  })
 }
 new MutationObserver(sync).observe(document.body,{attributes:true,attributeFilter:['class']})
 new IntersectionObserver(items=>{inView=items[0].isIntersecting;sync()},{threshold:.04}).observe(stage)
 document.addEventListener('visibilitychange',sync)
 player.addEventListener('click',()=>master.click())
 // A manual 3D preview keeps the playhead. The automatic handoff replays from the beginning.
 player.addEventListener('ended',()=>{
  if(!land||broken||spatial)return
  finished=true
  if(player.webkitDisplayingFullscreen&&player.webkitExitFullscreen)player.webkitExitFullscreen()
  const focus=document.activeElement===player
  art.dispatchEvent(new Event('flight-arrival'))
  setMode(true)
  if(focus)art.focus({preventScroll:true})
 })
 change.addEventListener('click',()=>{
  if(!finished||!spatial){setMode(!spatial);return}
  finished=false;player.currentTime=0
  setMode(false)
  if(paused())master.click()
  if(change.matches(':focus-visible'))player.focus({preventScroll:true})
 })
 function resize(){
  const active=!!document.fullscreenElement||panel.classList.contains('asFull')
  expand.textContent=active?'元に戻す':'全画面'
  if(active&&paused()&&!spatial)master.click()
  if(active)tools(true);else quiet()
 }
 function toggleFallback(){
  if(panel.classList.contains('asFull')){
   anchor.after(panel);anchor.remove();panel.classList.remove('asFull')
  }else{
   panel.before(anchor);document.body.append(panel);panel.classList.add('asFull')
  }
  resize()
 }
 const anchor=document.createComment('film')
 document.addEventListener('keydown',e=>{if(e.key==='Escape'&&panel.classList.contains('asFull'))toggleFallback()})
 expand.addEventListener('click',async()=>{
  if(spatial&&!document.fullscreenElement&&!panel.classList.contains('asFull'))return
  if(panel.classList.contains('asFull'))return toggleFallback()
  try{
   if(document.fullscreenElement)await document.exitFullscreen()
   else if(panel.requestFullscreen)await panel.requestFullscreen()
   else if(player.webkitEnterFullscreen){if(paused())master.click();player.webkitEnterFullscreen()}
   else toggleFallback()
  }catch{toggleFallback()}
 })
 document.addEventListener('fullscreenchange',resize)
 player.addEventListener('webkitendfullscreen',()=>{if(!finished&&!player.ended&&player.paused&&!paused())master.click()})
 player.addEventListener('error',()=>{broken=true;setMode(true)})
 if(player.error){broken=true;setMode(true)}else setMode(false)
})()
