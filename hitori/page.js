"use strict";
const catalog=[{"id": "e01", "group": "美容室", "name": "大きな写真と店名", "code": "A"}, {"id": "e02", "group": "美容室", "name": "大きな一言と写真帯", "code": "B"}, {"id": "e03", "group": "整骨院・整体", "name": "縦長写真と余白", "code": "A"}, {"id": "e04", "group": "整骨院・整体", "name": "写真を組み合わせる", "code": "B"}, {"id": "e05", "group": "飲食", "name": "雑誌の見開き", "code": "A"}, {"id": "e06", "group": "飲食", "name": "写真の上に店名", "code": "B"}, {"id": "e07", "group": "工務店", "name": "屋根まで見せる写真帯", "code": "A"}, {"id": "e08", "group": "工務店", "name": "写真を重ねた扉", "code": "B"}, {"id": "e09", "group": "介護", "name": "写真を組み合わせる", "code": "A"}, {"id": "e10", "group": "介護", "name": "横長写真に言葉を重ねる", "code": "B"}, {"id": "e11", "group": "学習塾", "name": "文字のポスター", "code": "A"}, {"id": "e12", "group": "学習塾", "name": "写真と目次", "code": "B"}, {"id": "e13", "group": "自動車整備", "name": "写真と案内の二段組", "code": "A"}, {"id": "e14", "group": "自動車整備", "name": "大見出しと作業写真", "code": "B"}];
const projects=[['k','小林塾','研修やソフトを探している方が、関心のあるサービスを選べる入口を設けました。'],['l','ラサール＆パートナーズ','以前のWordPress版から、相談したいテーマを表紙で選べる構成へ。']];
const img=(src,t)=>'<button type="button" data-zoom="'+src+'"><span>'+t+'</span><img loading="lazy" decoding="async" src="assets/'+src+'.jpg" alt="'+t+'を拡大"></button>';
const $=s=>document.querySelector(s);
const st={own:"p",examples:"p",part:"0",sector:0};
function drawOwn(){
 $('#ownCases').innerHTML=projects.map(([k,name,txt])=>'<article class="company"><h3>'+name+'</h3><p>'+txt+'</p><div class="compare '+st.own+'">'+['使用前','A案　制作途中','B案　リニューアル後'].map((t,i)=>img(k+i+st.own,t)).join('')+'</div></article>').join('');
}
function drawExamples(){
 const examples=catalog.slice(st.sector*2,st.sector*2+2);
 $('#examplesBox').innerHTML='<div class="compare pair '+st.examples+'">'+examples.map(e=>img(e.id+'-'+st.part+st.examples,e.code+'案　'+(st.part==='0'?e.name:e.group+'・'+(st.part==='1'?'紹介':'ご案内')))).join('')+'</div>';
}
$('#sectors').innerHTML=catalog.filter((x,i)=>i%2===0).map((x,i)=>'<button type="button" data-index="'+i+'" aria-pressed="'+(i===0)+'">'+x.group+'</button>').join('');
document.addEventListener('click',e=>{
 const b=e.target.closest('button');
 if(!b)return;
 const wrap=b.closest('[data-switch],#sectors');
 if(wrap){
  wrap.querySelectorAll('button').forEach(a=>a.setAttribute('aria-pressed',String(a===b)));
  if(wrap.id==='sectors')st.sector=Number(b.dataset.index);
  else st[wrap.dataset.switch]=b.dataset.v;
  if(wrap.dataset.switch==='own')drawOwn();else drawExamples();
 }
 if(b.dataset.zoom){const im=$('#zoom img');im.src=b.querySelector('img').src;im.alt=b.querySelector('span').textContent;$('#zoom').showModal()}
});
$('#zoom').addEventListener('click',e=>{if(e.target===$('#zoom'))$('#zoom').close()});
drawOwn();drawExamples();