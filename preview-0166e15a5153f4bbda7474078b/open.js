(async()=>{
'use strict';
const $=s=>document.querySelector(s),num=$('#number'),msg=$('#msg'),go=$('#unlock'),save=$('#remember');
const enc=new TextEncoder(),bytes=x=>Uint8Array.from(atob(x.replaceAll('-','+').replaceAll('_','/')),v=>v.charCodeAt(0));
const path=location.pathname.replace(/index\.html$/,''),scope='r-'+path.split('/').filter(Boolean).pop();
let seed=location.hash.slice(1),fromLink=/^[a-zA-Z0-9_-]{43}$/.test(seed),data=null,assets={},urls=[],db,k,locked=false;
if(fromLink)history.replaceState(null,'',path);
const request=r=>new Promise((ok,no)=>{r.onsuccess=()=>ok(r.result);r.onerror=()=>no(r.error)});
const connect=async()=>{let q=indexedDB.open(scope,1);q.onupgradeneeded=()=>q.result.createObjectStore('keys');return request(q)};
const tx=async(key)=>{let t=db.transaction('keys','readwrite'),store=t.objectStore('keys');await request(key?store.put(key,'session'):store.delete('session'));await new Promise((ok,no)=>{t.oncomplete=ok;t.onabort=t.onerror=no})};
const derive=async code=>{
 const raw=await crypto.subtle.importKey('raw',enc.encode(seed+'|'+code),'PBKDF2',false,['deriveKey']);
 return crypto.subtle.deriveKey({name:'PBKDF2',hash:'SHA-256',salt:bytes('Wi4WT8gRBt6qW4zjvGQ3FQ'),iterations:650000},raw,{name:'AES-GCM',length:256},false,['decrypt'])
};
const verify=async key=>{let box=bytes('ZXLkWjEaUUC-NZcoCEZlSmLLA-S43jAqDhVq_s6DjimnyLWx8vP7YzkoRds');await crypto.subtle.decrypt({name:'AES-GCM',iv:box.slice(0,12),additionalData:enc.encode(path+'1')},key,box.slice(12))};
const unpack=async key=>{
 const r=await fetch('content.bin?v=a5e959a3eb32',{cache:'no-store',credentials:'omit',referrerPolicy:'no-referrer'});
 if(!r.ok)throw Error();
 const buf=new Uint8Array(await r.arrayBuffer());
 const raw=await crypto.subtle.decrypt({name:'AES-GCM',iv:buf.slice(0,12),additionalData:enc.encode(path+'2')},key,buf.slice(12));
 const stream=new Blob([raw]).stream().pipeThrough(new DecompressionStream('gzip'));
 data=await new Response(stream).json();
 const make=(raw,type)=>{const u=URL.createObjectURL(new Blob([raw],{type}));urls.push(u);return u};
 for(const [name,[mime,blob]] of Object.entries(data.assets))assets[name]=make(bytes(blob),mime);
 const style=document.createElement('style');style.textContent=data.css.replaceAll('url(noto.ttf)','url("'+assets['assets/noto.ttf']+'")');document.head.append(style);
 assets.js=make(data.js,'text/javascript');
};
function route(){
 if(!data||locked)return;
 if(location.hash==='#lock'){forget();return}
 const parts=/^#p(\d+)(?:-([cp]))?(?:~(.+))?$/.exec(location.hash),i=parts?+parts[1]:0,info=data.pages[i]||data.pages[0];
 window.dispatchEvent(new Event('privateclear'));
 let tmp=new DOMParser().parseFromString(info.html,'text/html');
 for(const n of tmp.querySelectorAll('[src]')){const f=n.getAttribute('src');if(assets[f])n.src=assets[f];else n.removeAttribute('src')}
 for(const a of tmp.querySelectorAll('a[href]')){
  const href=a.getAttribute('href');
  if(href.startsWith('https://')){a.target='_blank';a.rel='noreferrer noopener nofollow';continue}
  const u=new URL(href,'https://local.invalid/'+info.id),j=data.pages.findIndex(x=>x.id===u.pathname.slice(1));
  if(j<0){a.removeAttribute('href');continue}
  a.href='#p'+j+(u.searchParams.has('for')?u.searchParams.get('for')==='company'?'-c':'-p':'')+(u.hash?'~'+u.hash.slice(1):'')
  if(i===j&&!u.hash&&a.closest('nav'))a.setAttribute('aria-current','page')
 }
 tmp.body.dataset.intent=parts?.[2]==='c'?'company':'person';
 document.title='関係者用';
 const end=document.createElement('div');end.style.cssText='display:flex;gap:18px;flex-wrap:wrap;justify-content:center;padding:20px;background:#f7fafc';
 const lock=document.createElement('button');lock.type='button';lock.textContent='閉じてこの端末の記憶を解除';lock.style.cssText='background:none;color:#374e69;border:0;font-size:14px;text-decoration:underline;cursor:pointer';lock.onclick=forget;
 end.append(lock);tmp.body.append(end);document.body.replaceWith(document.adoptNode(tmp.body));
 const script=document.createElement('script');script.src=assets.js;script.async=false;document.body.append(script)
 const id=parts?.[3];const scroll=()=>{if(id){let node=document.getElementById(decodeURIComponent(id));if(node)node.scrollIntoView({behavior:'instant'})}else window.scrollTo({top:0,behavior:'instant'})};
 scroll();document.fonts.ready.then(scroll)
}
async function forget(){
 if(locked)return;
 try{if(db)await tx(null)}catch(_){alert('端末の記憶を消せません。ブラウザのサイトデータを消去してください。');return}
 locked=true;document.body.replaceChildren();data=null;k=null;urls.forEach(u=>URL.revokeObjectURL(u));history.replaceState(null,"",path);location.reload();
}
document.addEventListener('submit',e=>e.preventDefault(),true);
window.addEventListener('hashchange',route);
window.addEventListener('pagehide',()=>{num.value='';if(data){document.body.replaceChildren();locked=true;data=null;urls.forEach(u=>URL.revokeObjectURL(u))}});
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
async function show(key,remember){
 msg.textContent='開いています…';
 await unpack(key);
 if(remember&&db)try{await tx(key)}catch(_){alert('このブラウザでは記憶できません。次回も初回用リンクをご利用ください。')}
 seed='';route()
}
$('form').onsubmit=async e=>{
 e.preventDefault();if(go.disabled)return;
 let pin=num.value;num.value='';go.disabled=true;msg.textContent='確認中です…';
 if(!fromLink){msg.textContent='初めて開く端末では、専用リンクからお入りください。';go.disabled=false;return}
 let ok=false;
 try{k=await derive(pin);pin='';await verify(k);ok=true;await show(k,save.checked)}
 catch(_){k=null;msg.textContent=ok?'読み込みに失敗しました。通信とブラウザの対応状況をご確認ください。':'暗証番号を確認してください。';num.focus()}
 finally{go.disabled=false}
};
try{db=await connect()}catch(_){save.disabled=true;save.checked=false}
if(!fromLink&&db){
 try{const key=await request(db.transaction('keys').objectStore('keys').get('session'));if(key){go.disabled=true;await verify(key);await show(key,false)}}
 catch(_){go.disabled=false;msg.textContent='初回用の専用リンクからもう一度お開きください。'}
}
})();
