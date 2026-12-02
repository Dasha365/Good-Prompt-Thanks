function distSeg(x,y,a,b){let u=nodes[a],v=nodes[b],vx=v.x-u.x,vy=v.y-u.y,t=Math.max(0,Math.min(1,((x-u.x)*vx+(y-u.y)*vy)/(vx*vx+vy*vy)));return Math.hypot(x-u.x-t*vx,y-u.y-t*vy)}
// Orthographic world-space extrusion: all visible facades change with the orbit camera.
function extrude(rings,h,kind='home',base=0){let palette={uni:['#c2a476','#9b774a','#775c3e'],dorm:['#e2e3df','#afb9b9','#819197'],tower:['#e2d4b0','#bfa77b','#8c9fa5'],bridge:['#c5d9df','#789eae','#54778c'],business:['#a0c4d5','#5c91ac','#406779'],sport:['#b5b9a2','#808b74','#667664'],civic:['#c4c9d7','#7e879d','#616a81'],home:['#b5c3be','#7e9694','#526f72']}[kind]||['#b5c3be','#7e9694','#526f72'];let z=H(h),lo=H(base),pts=rings.map(r=>r.map(p=>P(...p))),fmt=p=>p.map(q=>q.join(',')).join(' '),s='',faces=[];if(z>lo){for(let r of pts){for(let i=0;i<r.length;i++){let a=r[i],b=r[(i+1)%r.length];if(a[0]===b[0]&&a[1]===b[1])continue;faces.push({depth:(a[1]+b[1])/2,a,b})}}faces.sort((a,b)=>a.depth-b.depth);for(let {a,b} of faces){let dx=b[0]-a[0],dy=b[1]-a[1];s+=`<polygon points="${fmt([[a[0],a[1]-lo],[b[0],b[1]-lo],[b[0],b[1]-z],[a[0],a[1]-z]])}" fill="${dx>0?palette[1]:palette[2]}" stroke="#344c52" stroke-width=".45"/>`;if(kind!=='bridge')for(let f=lo+H(5);f<z-H(2);f+=H(5)){s+=`<path d="M${a[0]+dx*.08} ${a[1]+dy*.08-f} L${a[0]+dx*.92} ${a[1]+dy*.92-f}" stroke="${kind==='uni'?'#f3d5a3':'#d6eced'}" stroke-opacity=".62" stroke-width="1.1" stroke-dasharray="2 2.2"/>`}else s+=`<path d="M${a[0]} ${a[1]-(z+lo)/2} L${b[0]} ${b[1]-(z+lo)/2}" stroke="#d7edf4" stroke-width="1.2"/>`}}let roof=pts.map(r=>r.map((p,i)=>`${i?'L':'M'}${p[0]} ${p[1]-z}`).join(' ')+' Z').join(' ');return s+`<path d="${roof}" fill="${palette[0]}" fill-rule="evenodd" stroke="#dce8e5" stroke-opacity=".5" stroke-width=".75"/>`}
function building(x,y,w,d,h,kind='home'){return extrude([[[x,y],[x+w,y],[x+w,y+d],[x,y+d]]],h,kind)}
function shape(arr,rings,h,kind,base=0,label=''){let p=rings[0];arr.push({rings,h,kind,base,label,x:p.reduce((a,b)=>a+b[0],0)/p.length,y:p.reduce((a,b)=>a+b[1],0)/p.length})}
function bridge(arr,a,b,w=5,base=9){let dx=b[0]-a[0],dy=b[1]-a[1],n=Math.hypot(dx,dy)||1,u=-dy/n*w/2,v=dx/n*w/2;shape(arr,[[[a[0]+u,a[1]+v],[b[0]+u,b[1]+v],[b[0]-u,b[1]-v],[a[0]-u,a[1]-v]]],base+5,'bridge',base)}
function block(arr,x,y,w,d,h,kind='home'){arr.push({x,y,w,d,h,kind})}
function ringTree(arr,cx,cy,rx,ry,count,size=4){for(let i=0;i<count;i++){let t=Math.PI*2*i/count;arr.push({x:cx+Math.cos(t)*rx,y:cy+Math.sin(t)*ry,r:size+(i%3==0?1:0),tree:true})}}
function rowHousing(arr,x,y,rows,cols,dx,dy,w,d,h,kind='home'){for(let r=0;r<rows;r++)for(let c=0;c<cols;c++)block(arr,x+c*dx,y+r*dy,w,d,h,kind)}

// Main building, modeled from the supplied photograph. Dimensions and hidden elevations are approximate.
function universityModel(ux,uy){
 const A=(x,y,z)=>[ux+x,uy+y,z];
 const proj=p=>P(p[0],p[1],p[2]);
 const depth=p=>.76*Math.cos(elevation)*((p[0]-390)*Math.sin(azimuth)+(p[1]-455)*Math.cos(azimuth))+p[2]*Math.sin(elevation);
 const pts=p=>p.map(v=>proj(v).map(x=>x.toFixed(2)).join(',')).join(' ');
 const faces=[];
 const add=(p,fill,details='',stroke='#735c40',sw=.35)=>{const q=p.map(proj);let area=q.reduce((sum,a,i)=>{let b=q[(i+1)%q.length];return sum+a[0]*b[1]-a[1]*b[0]},0);if(area<=.001)return;faces.push({d:p.reduce((sum,v)=>sum+depth(v),0)/p.length,svg:`<polygon points="${pts(p)}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"/>${details}`});};
 const decal=(p,fill,stroke='none',sw=.2)=>`<polygon points="${pts(p)}" fill="${fill}" stroke="${stroke}" stroke-width="${sw}"/>`;
 const outline=[[-31,-35],[-11,-43],[17,-44],[43,-38],[65,-24],[65,10],[42,12],[20,9],[-5,5],[-31,4]];
 const roof=outline.map(([x,y])=>A(x,y,32));
 if(mode!=='iso')return `<g class="iu-model"><polygon points="${pts(roof)}" fill="#b98a48" stroke="#e4bd80" stroke-width=".8"/><title>Innopolis University · photo-inspired footprint</title></g>`;
 // Continuous upper envelope: the entrance end is raised, not a separate solid building.
 for(let i=0;i<outline.length;i++){
  let [x,y]=outline[i],[X,Y]=outline[(i+1)%outline.length];
  const entrance=i===4||i===5||i===6; const low=entrance?14:0;
  // The last front segment connects the raised canopy to the full-height facade.
  const l1=i===7?14:low,l2=i===3?14:low;
  const at=(t,z)=>A(x+(X-x)*t,y+(Y-y)*t,z);
  let detail=''; const longFront=i===6||i===7||i===8||i===9;
  if(longFront){
   let n=Math.max(3,Math.round(Math.hypot(X-x,Y-y)/1.95));
   const bottom=t=>l1+(l2-l1)*t;
   // A dark recessed glazed curtain wall, with sculptural golden twisting fins.
   detail+=decal([at(.02,bottom(.02)+1.5),at(.98,bottom(.98)+1.5),at(.98,30.1),at(.02,30.1)],'#203a49');
   for(let k=0;k<n;k++){
    let a=(k+.12)/n,b=(k+.87)/n,m=(a+b)/2;let za=bottom(a)+1.6,zb=bottom(b)+1.6;
    // Narrow tips, widening towards the middle: the signature twisting gold fins.
    const mid=(za+30)*.52;
    detail+=decal([at(a+.07/n,za),at(a+.27/n,za),at(b,mid),at(b-.11/n,30),at(b-.36/n,30),at(a-.05/n,mid)],k%3===0?'#c49454':'#d7a45e');
    detail+=decal([at(a+.07/n,za),at(a-.05/n,mid),at(b-.36/n,30),at(b-.24/n,30),at(a+.11/n,mid),at(a+.17/n,za)],'#e9b878');
   }
   for(let z of [9,17,24])if(z>Math.max(l1,l2)+2)detail+=`<polyline points="${pts([at(.02,z),at(.98,z)])}" stroke="#67818a" stroke-width=".17" opacity=".55"/>`;
  } else if(i===5){
   // Solid bronze fascia around the cantilever, with a restrained name plate.
   let a=proj(at(.18,22)),b=proj(at(.80,22));let ang=Math.atan2(b[1]-a[1],b[0]-a[0])*180/Math.PI;
   if(Math.abs(ang)<85)detail+=`<text x="${a[0]}" y="${a[1]}" transform="rotate(${ang} ${a[0]} ${a[1]})" font-size="1.9" letter-spacing=".12" fill="#f2e9d6" font-weight="700">INNOPOLIS UNIVERSITY</text>`;
  }else if(i<4){
   detail+=decal([at(.03,5),at(.97,5),at(.97,28),at(.03,28)],'#415562');
   let n=Math.max(3,Math.round(Math.hypot(X-x,Y-y)/3));for(let k=0;k<n;k++){let a=k/n,b=(k+.25)/n;detail+=decal([at(a,4),at(b,4),at(b,29),at(a,29)],'#b68b56');}
  }
  add([at(0,l1),at(1,l2),at(1,32),at(0,32)],i===4||i===5?'#c2915d':'#b78a52',detail);
 }
 // Roof reads as one long, softly bent building.
 add(roof,'#bfa16d',decal([A(-27,-32,32.08),A(-10,-39,32.08),A(17,-40,32.08),A(42,-34,32.08),A(61,-22,32.08),A(61,6,32.08),A(42,8,32.08),A(20,5,32.08),A(-5,1,32.08),A(-27,0,32.08)],'#c9ae7f'),'#e5c494',.5);
 // The underside of the huge overhanging portal; roof height is continuous above it.
 add([A(20,9,14),A(42,12,14),A(65,10,14),A(65,-24,14),A(43,-38,14),A(20,-25,14)].reverse(),'#9c713d');
 // Recessed glass lobby below the canopy, visible through the open entrance.
 const prism=(r,h,base,fill,glass=false)=>{
  for(let i=0;i<r.length;i++){let [x,y]=r[i],[X,Y]=r[(i+1)%r.length];let at=(t,z)=>A(x+(X-x)*t,y+(Y-y)*t,z),d='';if(glass){let n=Math.max(2,Math.round(Math.hypot(X-x,Y-y)/3));for(let k=1;k<n;k++)d+=`<polyline points="${pts([at(k/n,base),at(k/n,h)])}" stroke="#8bb3c2" stroke-width=".36"/>`;for(let z=base+3;z<h;z+=3)d+=`<polyline points="${pts([at(0,z),at(1,z)])}" stroke="#779aa9" stroke-width=".35"/>`;}
   add([at(0,base),at(1,base),at(1,h),at(0,h)],fill,d);
  }
  add(r.map(([x,y])=>A(x,y,h)),fill);
 };
 prism([[20,-29],[45,-25],[45,-5],[20,-5]],14,0,'#31566a',true);
 // Two structural supports, distinct from the recessed glazing.
 prism([[24,5],[28,5],[28,10],[24,10]],14,0,'#c08c4d');
 prism([[59,4],[63,4],[63,9],[59,9]],14,0,'#a6aaa3');
 return `<g class="iu-model"><title>Innopolis University — gold fins, recessed glass lobby and cantilever (approximate photo-based mesh)</title>${faces.sort((a,b)=>a.d-b.d).map(f=>f.svg).join('')}</g>`;
}
function universityView(){if(mode!=='iso')setMode('iso');interrupt();azimuth=32*Math.PI/180;elevation=18*Math.PI/180;focusPoint=[nodes[1].x+12,nodes[1].y-14];zoomLevel=5.6;dx=0;dy=58;camera();drawBase();renderMap();}

function drawBase() {
  const benchmark=document.body.classList.contains('provided-layout');
  const volume=benchmark && mode==='iso';
  $('benchmarkImage').toggleAttribute('hidden',!benchmark || volume);
  document.body.classList.toggle('provided-volume',volume);
  if (benchmark && !volume) return;
  drawingRegisteredCity=volume;
  try {
    drawCityGeometry();
  } finally {
    drawingRegisteredCity=false;
  }
}
function drawCityGeometry(){let bg=`<rect x="-1000" y="-1000" width="3040" height="2660" fill="#101f29"/><polygon points="${polygon([[0,0],[780,0],[780,910],[0,910]])}" fill="url(#ground)" stroke="#52716e" stroke-width="1.2"/>`;
if(mode==='osm'){const z=16,N=2**z,tx=l=>(l+180)/360*N,ty=l=>(1-merc(l)/Math.PI)/2*N;let l=tx(bounds.west),r=tx(bounds.east),t=ty(bounds.north),b=ty(bounds.south);for(let x=Math.floor(l);x<=Math.floor(r);x++)for(let y=Math.floor(t);y<=Math.floor(b);y++){let [px,py]=P((x-l)/(r-l)*780,(y-t)/(b-t)*910);bg+=`<image href="https://tile.openstreetmap.org/${z}/${x}/${y}.png" x="${px}" y="${py}" width="${780*.60/(r-l)+.3}" height="${910*.60/(b-t)+.3}" opacity=".82" onerror="tileFail()"/>`}bg+=`<polygon points="${polygon([[0,0],[780,0],[780,910],[0,910]])}" fill="#0c1d26" opacity=".16"/>`; $('base').innerHTML=bg;return}
for(let y=0;y<910;y+=65)bg+=`<path d="${path2([[0,y],[780,y]])}" stroke="#a4c3b3" stroke-opacity=".055"/>`;for(let x=0;x<780;x+=65)bg+=`<path d="${path2([[x,0],[x,910]])}" stroke="#a4c3b3" stroke-opacity=".055"/>`;
if(cityGeo){$('base').innerHTML=bg+drawRealGeometry();return;}
// Landmark footprints are hand-shaped to echo key Innopolis places instead of random blocks.
let blocks=[],trees=[];
const campus=nodes[0],uni=nodes[1],med=nodes[2],park=nodes[3],sport=nodes[4],bus=nodes[5],tech=nodes[6],west=nodes[7],east=nodes[8],central=nodes[9],art=nodes[10],depot=nodes[11];
// Campus reconstruction from the resident's layout: five low dorms, two towers behind, park in front.
// No extra decorative blocks in the university precinct. Model dimensions are approximate.
let cx=campus.x,cy=campus.y, ux=uni.x,uy=uni.y;
let dorms=Array.from({length:5},(_,i)=>({x:cx-92+i*30,y:cy-25,w:23,d:36,h:i===4?23:16}));
for(let i=0;i<5;i++){let d=dorms[i];shape(blocks,[[[d.x,d.y],[d.x+d.w,d.y],[d.x+d.w,d.y+d.d],[d.x,d.y+d.d]]],d.h,'dorm',0,String(i+1));if(i>0)bridge(blocks,[dorms[i-1].x+d.w,d.y+13],[d.x,d.y+13],6,6)}
let towers=[{x:cx-62,y:cy-94,w:28,d:39},{x:cx+1,y:cy-94,w:28,d:39}];
for(let i=0;i<2;i++){let d=towers[i];shape(blocks,[[[d.x,d.y],[d.x+d.w,d.y],[d.x+d.w,d.y+d.d],[d.x,d.y+d.d]]],61,'tower',0,String(i+6))}
bridge(blocks,[towers[0].x+28,cy-73],[towers[1].x,cy-73],7,18);
// Photograph-based single main building mesh.
blocks.push({x:ux+10,y:uy-15,university:true});
// Covered gallery network, visibly raised above ground (not roads for vans).
let fifth=dorms[4];bridge(blocks,[fifth.x+fifth.w,fifth.y+13],[ux-27,uy-15],7,6);
bridge(blocks,[towers[1].x+28,cy-73],[ux-36,cy-73],7,18);bridge(blocks,[ux-36,cy-73],[ux-27,uy-30],7,18);
// Shishkin park: organic green with paths, plaza and trees.
let parkPoly=[[park.x-92,park.y-12],[park.x-80,park.y-30],[park.x-30,park.y-32],[park.x+38,park.y-28],[park.x+66,park.y-9],[park.x+55,park.y+27],[park.x+8,park.y+42],[park.x-56,park.y+30]];
bg+=`<polygon points="${polygon(parkPoly)}" fill="#355b49" stroke="#729770" stroke-width="1.2"/><path d="${path2([[park.x-45,park.y-12],[park.x-8,park.y-18],[park.x+22,park.y-10],[park.x+48,park.y+6]])}" stroke="#c8d7b4" stroke-width="4" stroke-linecap="round" stroke-opacity=".55" fill="none"/><path d="${path2([[park.x-28,park.y+18],[park.x-2,park.y],[park.x+18,park.y+18]])}" stroke="#c8d7b4" stroke-width="3" stroke-linecap="round" stroke-opacity=".45" fill="none"/><ellipse cx="${P(park.x+8,park.y-4)[0]}" cy="${P(park.x+8,park.y-4)[1]-(mode==='iso'?1:0)}" rx="${mode==='iso'?24:20}" ry="${mode==='iso'?9:14}" fill="#1f4b59" opacity=".85"/>`;
ringTree(trees,park.x-8,park.y+2,57,25,22,4);ringTree(trees,park.x+5,park.y+2,34,17,12,3);
// Sports complex: arena plus outdoor field.
block(blocks,sport.x-38,sport.y-50,62,26,21,'sport');
block(blocks,sport.x+18,sport.y-48,18,34,14,'sport');
bg+=`<polygon points="${polygon([[sport.x-44,sport.y-11],[sport.x+18,sport.y-11],[sport.x+18,sport.y+16],[sport.x-44,sport.y+16]])}" fill="#294f39" stroke="#6f9a6e" stroke-width="1.1"/><path d="${path2([[sport.x-13,sport.y-11],[sport.x-13,sport.y+16]])}" stroke="#d9efdb" stroke-opacity=".5"/><path d="${path2([[sport.x-44,sport.y+2],[sport.x+18,sport.y+2]])}" stroke="#d9efdb" stroke-opacity=".5"/>`;
// Bus hub with long canopy.
block(blocks,bus.x-34,bus.y-24,68,8,6,'civic');
block(blocks,bus.x-32,bus.y-33,9,9,6,'civic');block(blocks,bus.x-8,bus.y-33,9,9,6,'civic');block(blocks,bus.x+16,bus.y-33,9,9,6,'civic');
// Popov Technopark: ring-shaped “bagel” with three boomerang/checkmark satellites.
let circle=(r,reverse=false)=>Array.from({length:48},(_,i)=>{let a=(reverse?-i:i)*Math.PI*2/48;return [tech.x-2+Math.cos(a)*r,tech.y-18+Math.sin(a)*r]});shape(blocks,[circle(37),circle(19,true)],28,'business');
let checks=[
 [[tech.x-55,tech.y-46],[tech.x-34,tech.y-58],[tech.x-14,tech.y-46],[tech.x-22,tech.y-34],[tech.x-36,tech.y-41],[tech.x-48,tech.y-31]],
 [[tech.x+14,tech.y-66],[tech.x+42,tech.y-59],[tech.x+56,tech.y-40],[tech.x+42,tech.y-32],[tech.x+25,tech.y-42],[tech.x+8,tech.y-50]],
 [[tech.x+28,tech.y-4],[tech.x+50,tech.y+4],[tech.x+60,tech.y+20],[tech.x+44,tech.y+24],[tech.x+27,tech.y+14],[tech.x+16,tech.y+4]]
];
for(let chk of checks)shape(blocks,[chk],24,'business');
// Residential neighbourhoods: repeated patterned housing blocks instead of random boxes.
rowHousing(blocks,west.x-48,west.y-50,2,3,22,24,15,24,16,'home');
rowHousing(blocks,east.x-44,east.y-50,2,3,21,24,15,24,16,'home');
rowHousing(blocks,central.x-34,central.y-48,1,4,18,0,13,26,18,'home');
block(blocks,central.x-12,central.y-16,34,10,8,'civic');
// ArtSpace pavilion cluster.
block(blocks,art.x-24,art.y-34,18,18,14,'civic');
block(blocks,art.x,art.y-42,26,14,16,'civic');
block(blocks,art.x-6,art.y-20,20,11,8,'civic');
// Depot service yard.
block(blocks,depot.x-40,depot.y-38,32,24,16,'business');
block(blocks,depot.x-4,depot.y-32,26,18,14,'business');
bg+=`<polygon points="${polygon([[depot.x-48,depot.y-6],[depot.x+36,depot.y-6],[depot.x+36,depot.y+22],[depot.x-48,depot.y+22]])}" fill="#243642" stroke="#4b6673" stroke-width="1"/>`;
// Support trees and structured greenery.
for(let n of [west,east,central,art,tech]){ringTree(trees,n.x-6,n.y-6,34,24,8,3)}
for(let i=0;i<5;i++)ringTree(trees,park.x-60+i*28,park.y+52,10,6,4,3);
let items=[...blocks,...trees].sort((a,b)=>P(a.x,a.y+(a.d||0))[1]-P(b.x,b.y+(b.d||0))[1]);for(let b of items){if(b.tree){let [x,y]=P(b.x,b.y),h=mode==='iso'?7:0;bg+=`<ellipse cx="${x+3}" cy="${y+2}" rx="${b.r+2}" ry="${b.r*.55}" fill="#0b1e23" opacity=".38"/><path d="M${x} ${y}v${-h}" stroke="#957e60" stroke-width="1.5"/><circle cx="${x}" cy="${y-h}" r="${b.r}" fill="#527c5d" stroke="#88aa79" stroke-opacity=".4"/>`}else if(b.university){bg+=universityModel(ux,uy)}else if(b.rings){bg+=extrude(b.rings,b.h,b.kind,b.base);if(b.label&&showNames){let [x,y]=P(b.x,b.y);bg+=`<text x="${x}" y="${y-H(b.h)+2}" fill="#25383e" text-anchor="middle" font-size="6" font-weight="bold" pointer-events="none">${b.label}</text>`}}else bg+=building(b.x,b.y,b.w,b.d,b.h,b.kind)}
if(sim&&sim.s.slot===3)bg+=`<polygon points="${polygon([[0,0],[780,0],[780,910],[0,910]])}" fill="#08152b" opacity=".36"/>`;
// Compass reflects projected north direction.
let [nx,ny]=P(390,355),[ccx,ccy]=P(390,455),len=Math.hypot(nx-ccx,ny-ccy),vx=(nx-ccx)/len*22,vy=(ny-ccy)/len*22;bg+=`<g transform="translate(940 548)"><circle r="28" fill="#10232d" stroke="#48636d"/><path d="M0 0L${vx} ${vy}" stroke="#a3f4c9" stroke-width="2.5"/><circle r="3" fill="#a3f4c9"/><text x="${vx*1.48}" y="${vy*1.48+3}" fill="#b9d1d4" text-anchor="middle" font-size="11">N</text></g>`;$('base').innerHTML=bg}
function tileFail(){$('attribution').textContent='OSM tile unavailable · switch to 2D / 3D-style'}
