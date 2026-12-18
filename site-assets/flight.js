/* Adaptation of the local scene.js paper fold and the approved L1 profile. */
;(()=>{
 const el=document.querySelector('.flight')
 if(!el||!window.THREE)return
 const T=window.THREE,isK=el.hasAttribute('data-k'),mode=matchMedia('(prefers-reduced-motion:reduce)')
 let web
 try{web=new T.WebGLRenderer({antialias:true,alpha:true,powerPreference:'low-power'})}catch{return}
 const scene=new T.Scene(),cam=new T.OrthographicCamera(-3,3,2,-2,.1,45),group=new T.Group(),actor=new T.Group()
 scene.add(group);group.add(actor)
 web.setPixelRatio(Math.min(devicePixelRatio,1.8))
 web.outputColorSpace=T.SRGBColorSpace
 const surface=web.domElement
 el.prepend(surface)
 const vec=(...args)=>new T.Vector3(...args)
 const lamp=(p,col,k)=>{let l=new T.DirectionalLight(col,k);l.position.set(...p);scene.add(l);return l}
 scene.add(new T.HemisphereLight(0xfff9eb,0x8299bd,1.5))
 const key=lamp([-2,6,4],0xfff5da,2.5),rim=lamp([4,2,-4],0xffdeb0,2.7)
 lamp([1,-2,5],0xbfe6ff,.8)
 function mat(color,roughness=.59,metalness=.05){
  return new T.MeshStandardMaterial({color,roughness,metalness,side:T.DoubleSide})
 }
 function put(geo,material,parent=actor){let shape=new T.Mesh(geo,material);parent.add(shape);return shape}
 function triangle(points,tint){
  const g=new T.BufferGeometry()
  g.setAttribute('position',new T.Float32BufferAttribute(points.flat(),3));g.computeVertexNormals()
  return put(g,mat(tint))
 }
 const panels=[]
 if(isK){
  const tip=[1.85,.04,0],crease=[-1.3,-.09,0],bottom=[-1.26,-.62,0]
  for(const s of [-1,1]){
   let edge=[-1.57,.24,s*1.39],spine=[-1.3,.03,s*.135]
   panels.push(triangle([tip,spine,edge],s>0?0xb51334:0xde2b48))
   triangle([tip,spine,bottom],s>0?0x750929:0x950d2c)
   triangle([spine,bottom,crease],0x872021)
   panels.push(triangle([edge,[-1.51,.4,1.33*s],tip],0xff8c8c))
   const rim=[edge[0]+.07,edge[1]+.006,edge[2]-.098*s]
   panels.push(triangle([edge,rim,tip],0xfb6c6f))
  }
  cam.position.set(.7,2.8,7.8)
 }else{
  // Use curved sheets with a cambered interior, joined to a slender mast.
  const pt=(x,y,z=0)=>vec((x-50)*.039,(51-y)*.039,z)
  function sail(a,b,c,d,e,f,g,h,tint,depth){
   const inner=new T.CubicBezierCurve3(a,b,c,d),edge=new T.CubicBezierCurve3(a,e,f,g)
   const pts=[],indices=[],rows=48,cols=22
   for(let j=0;j<=rows;j++){
    const v=j/rows
    for(let i=0;i<=cols;i++){
     const u=i/cols
     let pos=inner.getPoint(v).lerp(edge.getPoint(v),u)
     pos.z+=depth*Math.sin(u*Math.PI)*v*(1.26-v*.33)
     pos.y+=h*Math.sin(u*Math.PI)*v*v
     pts.push(...pos.toArray())
     if(i&&j){const p=j*(cols+1)+i;indices.push(p-cols-2,p-cols-1,p,p,p-1,p-cols-2)}
    }
   }
   const g1=new T.BufferGeometry()
   g1.setAttribute('position',new T.Float32BufferAttribute(pts,3));g1.setIndex(indices);g1.computeVertexNormals()
   const obj=put(g1,mat(tint,.4,.24))
   panels.push(obj)
   for(const curve of [inner,edge])put(new T.TubeGeometry(curve,58,.009,6,false),mat(0xe1c084,.35,.25))
   for(let k=1;k<5;k++){
    let line=[]
    for(let i=0;i<=cols;i++){let p=(Math.round(k*rows/5)*(cols+1)+i)*3;line.push(vec(pts[p],pts[p+1],pts[p+2]+.004))}
    put(new T.TubeGeometry(new T.CatmullRomCurve3(line),40,.0034,4,false),new T.MeshBasicMaterial({color:0xfffff5,transparent:true,opacity:.35}))
   }
  }
  sail(pt(49,6),pt(49,23),pt(49,42),pt(49,64),pt(46,32),pt(35,55),pt(10,72),.032,0x16476b,.49)
  sail(pt(56,14),pt(56,32),pt(56,49),pt(55,70),pt(63,39),pt(77,55),pt(92,62),-.115,0xc58632,.36)
  const hull=new T.Shape()
  const q=(x,y)=>[(x-50)*.039,(51-y)*.039]
  hull.moveTo(...q(8,83));hull.quadraticCurveTo(...q(35,74),...q(53,79));hull.quadraticCurveTo(...q(75,84),...q(94,70));hull.quadraticCurveTo(...q(78,95),...q(51,91));hull.quadraticCurveTo(...q(27,86),...q(8,89));hull.closePath()
  const shell=put(new T.ExtrudeGeometry(hull,{depth:.21,curveSegments:56,bevelThickness:.025,bevelSize:.021,bevelSegments:5}),mat(0x123452,.35,.15));shell.position.z=-.11
  const mast=put(new T.CylinderGeometry(.011,.017,2.65,12),mat(0xaf8041,.36,.2));mast.position.set(.09,.32,0)
  cam.position.set(0,0,8)
 }
 cam.lookAt(0,0,0)
 let live=true,elapsed=1.3,last=0,dragging=false,x=0,inertia=0,rot=0,tilt=0,dirty=true,scrollPhase=0
 // The film ends looking along the fold. Begin with the same view before banking.
 let arrival=-1
 const startQ=new T.Quaternion(),startP=new T.Vector3()
 if(isK){
  startQ.copy(cam.quaternion).multiply(new T.Quaternion().setFromEuler(new T.Euler(0,Math.PI/2,.202,'YXZ')))
  startP.set(.084,.008,0).applyQuaternion(cam.quaternion)
  el.addEventListener('flight-arrival',()=>{
   arrival=mode.matches?-1:0
   inertia=0;rot=0;dirty=true;elapsed=1.3
  })
 }
 function resize(){
  const w=el.clientWidth,h=el.clientHeight
  if(!w||!h)return
  web.setSize(w,h,false)
  const ar=w/h,s=isK?Math.max(1.88,2.57/ar):Math.max(2.15,2.42/ar)
  cam.left=-s*ar;cam.right=s*ar;cam.top=s;cam.bottom=-s;cam.updateProjectionMatrix();dirty=true
 }
 new ResizeObserver(resize).observe(el);resize()
 new IntersectionObserver(r=>{live=r[0].isIntersecting;dirty=true}).observe(el)
 surface.onpointerdown=e=>{dragging=true;surface.setPointerCapture(e.pointerId);x=e.clientX;inertia=0}
 surface.onpointermove=e=>{if(dragging){inertia=(e.clientX-x)*.012;x=e.clientX;rot+=inertia;dirty=true}}
 surface.onpointercancel=surface.onpointerup=()=>{dragging=false}
 el.onkeydown=e=>{if(['ArrowLeft','ArrowRight','Home'].includes(e.key)){rot=e.key==='Home'?0:rot+(e.key==='ArrowRight'?.21:-.21);dirty=true;e.preventDefault()}}
 const corners=[]
 if(isK)actor.traverse(part=>{
  const a=part.geometry?.attributes?.position
  if(a)for(let k=0;k<a.count;k++)corners.push(new T.Vector3().fromBufferAttribute(a,k))
 })
 const mvp=new T.Matrix4(),qInv=new T.Quaternion(),point=new T.Vector3()
 function fitWings(){
  cam.updateMatrixWorld()
  actor.updateWorldMatrix(true,false)
  mvp.copy(cam.projectionMatrix).multiply(cam.matrixWorldInverse).multiply(actor.matrixWorld)
  let xl=Infinity,xr=-Infinity,lo=Infinity,hi=-Infinity
  for(const corner of corners){
   point.copy(corner).applyMatrix4(mvp)
   xl=Math.min(xl,point.x);xr=Math.max(xr,point.x);lo=Math.min(lo,point.y);hi=Math.max(hi,point.y)
  }
  const cx=(xl+xr)*.5,cy=(lo+hi)*.5
  const size=Math.min(1,1.78/Math.max(xr-xl,hi-lo))
  const limitX=Math.max(0,.9-size*(xr-xl)/2),limitY=Math.max(0,.9-size*(hi-lo)/2)
  const tx=Math.max(-limitX,Math.min(limitX,cx)),ty=Math.max(-limitY,Math.min(limitY,cy))
  if(size<1||tx!==cx||ty!==cy){
   point.set(0,0,0).applyMatrix4(mvp)
   const dx=tx-(point.x+(cx-point.x)*size),dy=ty-(point.y+(cy-point.y)*size)
   actor.scale.multiplyScalar(size)
   point.set(cam.right*dx,cam.top*dy,0).applyQuaternion(cam.quaternion).applyQuaternion(qInv.copy(group.quaternion).invert())
   actor.position.add(point)
  }
 }
 function loop(ts){
  requestAnimationFrame(loop)
  const dt=Math.min(.045,(ts-last)/1000);last=ts
  const hold=document.body.classList.contains('sunPause')||document.hidden
  if(!live||((hold||el.inert)&&!dirty))return
  if(!hold){
   elapsed+=dt;scrollPhase=Math.min(1,scrollY/innerHeight)
   if(!dragging){rot+=inertia;inertia*=.83;rot*=.985}
  }
  const a=elapsed*.57,c=Math.cos(a),s=Math.sin(a)
  group.rotation.y=rot
  if(isK){
   actor.rotation.set(.41+.23*s,-.42+.29*c,.25+.17*Math.cos(a+.4),'YXZ')
   actor.position.set(.02+.23*s+scrollPhase*.6,.1+.33*Math.sin(a-.88)+.19*scrollPhase,.6*c)
  }else{
   actor.rotation.set(.04*c,-.28+.35*s+.4*scrollPhase,.036*Math.sin(a*1.8))
   actor.position.y=-.09+.06*Math.cos(a*1.8)
   panels.forEach((p,i)=>p.scale.z=1+.11*Math.cos(a*2+i))
  }
  if(isK)actor.scale.setScalar(1)
  if(isK&&arrival>=0){
   if(!hold)arrival+=dt
   let t=Math.min(1,Math.max(0,(arrival-.33)/2.35))
   t=t*t*(3-2*t)
   actor.quaternion.slerp(startQ,1-t)
   actor.position.lerp(startP,1-t)
   actor.scale.setScalar(1+.193*(1-t))
   if(t>=1)arrival=-1
  }
  if(isK)fitWings()
  key.position.x=-2.3+2*s
  web.render(scene,cam);surface.dataset.frame=String((+surface.dataset.frame||0)+1);dirty=false;el.classList.add('built')
 }
 requestAnimationFrame(loop)
})()
