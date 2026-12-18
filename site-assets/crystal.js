/* Local, interactive brand sculpture. Uses the supplied Three.js runtime. */
function sculpture(node,model,key,still){
 const T=THREE,stamp=key==='Kobayashi',leaf=key==='Hoken',camera=new T.OrthographicCamera(-3,3,3,-3,.1,40)
 const renderer=new T.WebGLRenderer({antialias:true,alpha:true,preserveDrawingBuffer:true,powerPreference:'high-performance'})
 const scene=new T.Scene(),g=new T.Group(),layers=[],gloss=[]
 camera.position.z=12;scene.add(g)
 const groups=model.groups.map(set=>set.map(points=>new T.Shape(points.map(p=>new T.Vector2(...p)))))
 function area(s){return T.ShapeUtils.area(s.getPoints())}
 function merge(shapes){
  const body=[],cuts=[],dir=Math.sign(area(shapes.slice().sort((a,b)=>Math.abs(area(b))-Math.abs(area(a)))[0]))
  for(const s of shapes)(Math.sign(area(s))===dir?body:cuts).push(s)
  for(const h of cuts){
   const p=h.getPoints()[0]
   const outer=body.find(o=>{let a=o.getPoints(),v=false;for(let i=0,j=a.length-1;i<a.length;j=i++){let b=a[i],c=a[j];if((b.y>p.y)!=(c.y>p.y)&&p.x<(c.x-b.x)*(p.y-b.y)/(c.y-b.y)+b.x)v=!v}return v})
   if(outer)outer.holes.push(h);else body.push(h)
  }
  return body
 }
 function optical(color,level){
  const m=new T.ShaderMaterial({uniforms:{tone:{value:new T.Color(color)},time:{value:0},level:{value:level}},
   vertexShader:'varying vec3 n;varying vec3 P; varying vec3 v;void main(){P=position;n=normalize(normalMatrix*normal);vec4 p=modelViewMatrix*vec4(position,1.);v=-p.xyz;gl_Position=projectionMatrix*p;}',
   fragmentShader:'varying vec3 n;varying vec3 P;varying vec3 v;uniform vec3 tone;uniform float level;uniform float time;void main(){vec3 N=normalize(n);vec3 R=reflect(-normalize(v),N);float f=pow(1.-abs(N.z),1.75);float q=.74*R.x+.87*R.y+.15*R.z;float h=clamp(.52+.22*P.y-.078*P.x,0.,1.);float band=smoothstep(.0,.13,P.y*.85+P.x*.53+.29*sin(time*.76+level*.1));float stripe=pow(max(0.,cos(q*6.+1.2)),20.);float soft=pow(.5+.5*sin(q*4.7+P.y*.61-time*.3),4.);float glint=pow(max(0.,1.-abs(P.x*.67+P.y*.28-2.6*sin(time*.29))*.97),9.);vec3 col=tone*(.29+h*.95+.32*band+.4*soft);col=mix(col,tone*.18+vec3(.075)*soft,f);col+=vec3(.16,.185,.21)*(glint*.38+.17*soft)+vec3(1.,.98,.91)*f*(.27*soft+.75*stripe+.12)+vec3(.07)*band;gl_FragColor=vec4(col,1.);\n#include <colorspace_fragment>\n}'})
  gloss.push(m);m.userData.tint=color;return m
 }

 groups.forEach((shapes,j)=>{
  const geom=new T.ExtrudeGeometry(merge(shapes),{depth:.135,steps:1,bevelSize:.016,bevelThickness:.023,bevelSegments:3})
  const edge=new T.EdgesGeometry(geom,32)
  const tint=j?model.accent:model.ink
  const top=stamp&&!j?'#e4f1ff':(leaf&&!j?'#1b634f':tint)
  const palette=[tint,j?'#f4ad5c':'#6396c8','#ebf9ff',model.accent,j?'#f2c687':'#7ba8d5',top]
  palette.forEach((color,i)=>{
    const mesh=new T.Mesh(geom,optical(color,i));mesh.userData.index=i;mesh.userData.side=j
    mesh.add(new T.LineSegments(edge,new T.LineBasicMaterial({color:0xffffff,transparent:true,opacity:.34})))
    g.add(mesh);layers.push(mesh)
  })
 })
 let entrance=still()?1:0
 const canvas=renderer.domElement
 let x=0,y=0,u=0,v=0,z=0,last=null,live=true,frame=0,dirty=true,prev=0,screenTime=0,velocity=0
 function size(){
  const box=node.getBoundingClientRect(),ratio=box.width/Math.max(1,box.height),span=3.24
  if(box.width<2||box.height<2)return
  const scale=Math.min(devicePixelRatio,box.width<420?1.3:1.65,1040/Math.max(box.width,box.height))
  const tw=Math.round(box.width*scale),th=Math.round(box.height*scale)
  if(canvas.width!==tw||canvas.height!==th)renderer.setSize(tw,th,false)
  camera.left=-span*Math.max(1,ratio);camera.right=-camera.left;camera.top=span*Math.max(1,1/ratio);camera.bottom=-camera.top;camera.updateProjectionMatrix()
  dirty=true
 }
 function draw(t){
  const a=model.camera,step=.175+z*.17
  g.rotation.set(a[1]+v+.07*Math.sin(t*.63),a[0]+u+.17*Math.sin(t*.51)+z*.22,a[2]+.025*Math.sin(t*.47))
  g.position.set(0,Math.sin(t*.74)*.07,0)
  for(const o of layers){
   const lag=1-Math.min(1,Math.max(0,entrance*1.5-o.userData.index*.088)),ease=lag*lag*lag
   o.position.z=(o.userData.index-2.5)*step+o.userData.side*.06+ease*(o.userData.index-2.5)*.48
   o.position.x=ease*(o.userData.side?.86:-.86)
   o.position.y=ease*(o.userData.index-2.5)*.17
  }
  for(const m of gloss)m.uniforms.time.value=t
  renderer.render(scene,camera)
 }
 size();draw(0);node.prepend(canvas);node.classList.add('ready')
 const obs=new ResizeObserver(size);obs.observe(node)
 const watch=new IntersectionObserver(ls=>{live=ls[0].isIntersecting;dirty=true});watch.observe(node)
 function input(){dirty=true;if(still()){u=x;v=y;draw(screenTime)}}
 node.onpointerdown=e=>{node.setPointerCapture(e.pointerId);last=e;velocity=0}
 node.onpointermove=e=>{if(last){velocity=(e.clientX-last.clientX)*.011;x+=velocity;y=Math.max(-1.1,Math.min(1.1,y+(e.clientY-last.clientY)*.009));last=e;input()}}
 node.onpointercancel=node.onlostpointercapture=node.onpointerup=()=>{last=null}
 node.ondblclick=()=>{velocity=x=y=0;input()}
 node.onkeydown=e=>{if(['ArrowRight','ArrowLeft','Home'].includes(e.key)){e.preventDefault();velocity=0;x=e.key==='Home'?0:x+(e.key==='ArrowLeft'?-.3:.3);y=0;input()}}
 function tick(ts){
  frame=requestAnimationFrame(tick)
  if(document.hidden||!live||(!dirty&&still()))return
  const dt=Math.max(0,Math.min(.05,(ts-prev)/1000));prev=ts
  if(!still()){
   entrance=Math.min(1,entrance+dt*.61);screenTime+=dt;u+=(x-u)*.16;v+=(y-v)*.16
   if(!last){velocity*=Math.exp(-6*dt);x+=velocity*dt*28}
   z+=(Math.max(0,Math.min(1,(innerHeight*.51-node.getBoundingClientRect().top-node.clientHeight/2)/(innerHeight*.7)))-z)*.1
  }
  dirty=false;draw(screenTime)
 }
 tick(0)
 return {frame:t=>{entrance=1;u=v=z=0;draw(t)},canvas,layers,stop(){cancelAnimationFrame(frame);obs.disconnect();watch.disconnect();scene.traverse(o=>{o.material?.dispose();o.geometry?.dispose()});renderer.dispose()}}
}
