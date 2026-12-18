for(const link of document.querySelectorAll('[data-previous]')){
 link.addEventListener('click',e=>{
   const viewer=document.getElementById('sunModal'), image=link.querySelector('img')
   if(!viewer || !image)return
   e.preventDefault()
   const dest=viewer.querySelector('img')
   dest.src=image.src; dest.alt=image.alt;viewer.setAttribute('aria-label',image.alt)
   viewer.showModal()
 })
}
