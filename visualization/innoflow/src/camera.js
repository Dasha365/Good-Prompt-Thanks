/* Unified map camera for SVG geometry and all overlays. */
const cameraOptions = {
  minZoom: .7, maxZoom: 8, maxPitch: 78,
  rotate: .007, tilt: .006, pan: 1, wheel: .0024,
  damping: .008, maxVelocity: 1.8, duration: 260, dragThreshold: 5,
  focalLength: 2200
};
const radians = Math.PI / 180;
const center = {x: 520, y: 330};
const initialAngle = -32 * radians;
const initialElevation = 38 * radians;
let azimuth = initialAngle, elevation = initialElevation;
let focusPoint = null, showNames = true, architectureOnly = false;
const map = $('map');
const limit = (value, min, max) => Math.min(max, Math.max(min, value));
const clampTilt = value => limit(value, (90 - cameraOptions.maxPitch) * radians, Math.PI / 2);
const clampZoom = value => limit(value, cameraOptions.minZoom, cameraOptions.maxZoom);
const wrapAngle = value => Math.atan2(Math.sin(value), Math.cos(value));

let drawingRegisteredCity=false;
function P(x, y, z = 0) {
  if (drawingRegisteredCity) {
    [x,y]=referenceRegistration.point(x,y);
    z*=referenceRegistration.scale;
  }
  const u = x - 390, v = y - 455;
  if (mode === 'osm') return [520 + u * .60, 330 + v * .60];
  const c = Math.cos(azimuth), s = Math.sin(azimuth);
  const a = u*c - v*s, b = u*s + v*c;
  if (elevation >= Math.PI/2 - 1e-9) z=0;
  const depth = document.body.classList.contains('provided-layout') ? 0 : b*Math.cos(elevation) + z*Math.sin(elevation);
  const perspective = cameraOptions.focalLength / Math.max(100, cameraOptions.focalLength - depth);
  return [520 + .76*a*perspective, 330 + (.76*b*Math.sin(elevation) - z*Math.cos(elevation))*perspective];
}

function H(height) {
  return mode === 'osm' ? 0 : height * Math.cos(elevation)*(drawingRegisteredCity ? referenceRegistration.scale : 1);
}

function xy(i) { return P(nodes[i].x, nodes[i].y); }
function polygon(points) { return points.map(p => P(...p).map(v => v.toFixed(2)).join(',')).join(' '); }
function path2(points) { return points.map((p,i) => (i ? 'L' : 'M') + P(...p).join(' ')).join(' '); }
function line(a,b,attr) {
  const [x1,y1] = xy(a), [x2,y2] = xy(b);
  return `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" ${attr}/>`;
}
function addLog(msg,type='') { logs.unshift({msg,type,t:sim ? sim.clock : 0}); if(logs.length>100) logs.pop(); }
function clock() {
  const start = [420,600,1020,1320][sim.s.slot], m = Math.floor(start + sim.clock) % 1440;
  return `${String(Math.floor(m/60)).padStart(2,'0')}:${String(m%60).padStart(2,'0')}`;
}

function camera() {
  const [cx,cy] = focusPoint ? P(...focusPoint) : [520,330];
  $('camera').setAttribute('transform', `translate(${520+dx} ${330+dy}) scale(${zoomLevel}) translate(${-cx} ${-cy})`);
}

function groundAt(point) {
  const [cx,cy] = focusPoint ? P(...focusPoint) : [520,330];
  const u = (point.x - 520 - dx) / zoomLevel + cx - 520;
  const v = (point.y - 330 - dy) / zoomLevel + cy - 330;
  if (mode === 'osm') return [390 + u/.60, 455 + v/.60];
  const length = document.body.classList.contains('provided-layout') ? Infinity : cameraOptions.focalLength;
  const divisor = .76*Math.sin(elevation) + v*Math.cos(elevation)/length;
  // A point beyond the horizon has no ground intersection.
  if (divisor <= .025) return null;
  const b = v/divisor;
  const a = u*(1-b*Math.cos(elevation)/length)/.76;
  const c = Math.cos(azimuth), s = Math.sin(azimuth);
  return [390 + a*c + b*s, 455 - a*s + b*c];
}

function placeGround(world, point) {
  if (!world) return;
  const [cx,cy] = focusPoint ? P(...focusPoint) : [520,330];
  const [x,y] = P(...world);
  dx = point.x - 520 - (x-cx)*zoomLevel;
  dy = point.y - 330 - (y-cy)*zoomLevel;
}

function trackCamera(world) {
  placeGround(world, center);
  camera();
}

function screenToMap(x,y) {
  const p = map.createSVGPoint();
  p.x=x; p.y=y;
  return p.matrixTransform(map.getScreenCTM().inverse());
}

let paintFrame = 0, redrawBase = false;
function updateCamera(reproject = false) {
  camera();
  redrawBase ||= reproject;
  if (paintFrame) return;
  paintFrame = requestAnimationFrame(() => {
    paintFrame = 0;
    if (redrawBase) drawBase();
    redrawBase = false;
    if (!window.renderBenchmarkOverlay?.()) renderMap();
  });
}

let motionFrame = 0, wheelTarget = null, wheelOrbit = null;
function cancelMotion() {
  cancelAnimationFrame(motionFrame);
  motionFrame = 0;
  wheelTarget = wheelOrbit = null;
}

function interrupt() {
  cancelMotion();
  window.stopBenchmarkFollow?.();
}

function tween(target, point = center, anchor = groundAt(point)) {
  cancelMotion();
  const start = {zoom:zoomLevel, yaw:azimuth, elevation, dx, dy};
  const started = performance.now();
  function frame(now) {
    const t = Math.min(1, (now-started)/cameraOptions.duration);
    const mix = (a,b) => a+(b-a)*(1-(1-t)**3);
    const oldYaw = azimuth, oldElevation = elevation;
    zoomLevel = Math.exp(mix(Math.log(start.zoom), Math.log(target.zoom ?? start.zoom)));
    azimuth = mix(start.yaw, target.yaw ?? start.yaw);
    elevation = mix(start.elevation, target.elevation ?? start.elevation);
    if (target.reset) {
      dx = mix(start.dx, 0);
      dy = mix(start.dy, 0);
    } else placeGround(anchor, point);
    updateCamera(oldYaw !== azimuth || oldElevation !== elevation || !!target.reset);
    if (t === 1) wheelOrbit = null;
    motionFrame = t < 1 ? requestAnimationFrame(frame) : 0;
  }
  motionFrame = requestAnimationFrame(frame);
}

function orbit(yaw, tilt = 0) {
  interrupt();
  if (mode === 'osm') setMode('iso');
  tween({yaw: azimuth+yaw*radians, elevation: clampTilt(elevation+tilt*radians)});
}
function resetOrientation() {
  interrupt();
  if (mode !== 'osm') tween({yaw: azimuth-wrapAngle(azimuth)});
}
function resetCamera() {
  interrupt();
  const world = groundAt(center) || [390,455];
  if (mode === 'osm') setMode('iso');
  mode = 'iso';
  ['iso','flat','osm'].forEach(key => $(key).classList.toggle('active',key==='iso'));
  $('modecaption').textContent = cityGeo ? '3D orbit · mapped city' : '3D orbit · reference model';
  focusPoint = null;
  placeGround(world, center);
  tween({zoom:1, yaw:azimuth+wrapAngle(initialAngle-azimuth), elevation:initialElevation, reset:true});
}
function campusView() {
  interrupt();
  focusPoint = [(nodes[0].x+nodes[1].x)/2-18,nodes[0].y-4];
  dx=dy=0; zoomLevel=2.85; updateCamera();
}
function zoom(factor) {
  interrupt();
  tween({zoom:clampZoom(zoomLevel*factor)});
}
function fit() {
  interrupt();
  if (window.fitBenchmarkView?.()) return;
  focusPoint=null; dx=dy=0; zoomLevel=1; updateCamera();
}
function setMode(next) {
  interrupt();
  const anchor = groundAt(center);
  const previous = mode;
  mode = next;
  ['iso','flat','osm'].forEach(key => $(key).classList.toggle('active',key===next));
  const displayedImage=document.body.classList.contains('provided-layout');
  $('modecaption').textContent = displayedImage ? (next==='iso' ? '3D orbit · benchmark map' : 'Plan view · benchmark map') : next === 'iso' ? (cityGeo ? '3D orbit · mapped city' : '3D orbit · reference model')
    : next === 'flat' ? (cityGeo ? 'Plan view · mapped city' : 'Plan view · reference model') : 'OpenStreetMap';
  $('attribution').textContent = next === 'osm' || cityGeo || displayedImage ? '© OpenStreetMap contributors' : 'Innopolis · reference footprints';
  placeGround(anchor,center);
  if (next === 'osm') updateCamera(true);
  else {
    if (previous === 'osm' || displayedImage) updateCamera(true);
    tween({elevation:next === 'flat' ? Math.PI/2 : initialElevation}, center, anchor);
  }
}
function toggleArchitecture() {
  architectureOnly = !architectureOnly;
  $('archbtn')?.classList.toggle('active', architectureOnly);
  ['heat','roadlayer','routes','markers','benchmarkOverlay'].forEach(id => $(id).style.display = architectureOnly ? 'none' : '');
}
function toggleNames() { showNames=!showNames; $('namesbtn')?.classList.toggle('active',showNames); updateCamera(true); }
function toggleHeat() { heat=!heat; $('heatbtn').classList.toggle('active',heat); updateCamera(); }
function toggleTraffic() { traffic=!traffic; $('trafficbtn').classList.toggle('active',traffic); updateCamera(); }

const pointers = new Map();
let gesture = null, blockClick = false;
function contact() {
  const [a,b] = pointers.values();
  if (!b) return {x:a.x,y:a.y,d:0,angle:0};
  return {x:(a.x+b.x)/2,y:(a.y+b.y)/2,d:Math.max(1,Math.hypot(b.x-a.x,b.y-a.y)),angle:Math.atan2(b.y-a.y,b.x-a.x)};
}

map.addEventListener('pointerdown', event => {
  if (![0,2].includes(event.button) || pointers.size >= 2 || nativeGesture) return;
  interrupt();
  if (!pointers.size) blockClick = false;
  pointers.set(event.pointerId,{x:event.clientX,y:event.clientY});
  const p = contact(), point = screenToMap(p.x,p.y);
  gesture = {start:p,last:p,anchor:groundAt(point),moved:pointers.size>1,
    rotate:event.ctrlKey || event.button===2, right:event.button===2, time:performance.now(), vx:0, vy:0, truck:event.target.closest('[data-benchmark-truck]')?.dataset.benchmarkTruck};
  if (pointers.size > 1) {
    blockClick = true;
    for (const id of pointers.keys()) map.setPointerCapture(id);
  }
});
map.addEventListener('pointermove', event => {
  if (!pointers.has(event.pointerId) || !gesture) return;
  pointers.set(event.pointerId,{x:event.clientX,y:event.clientY});
  const g = gesture, p = contact();
  if (!g.moved && Math.hypot(p.x-g.start.x,p.y-g.start.y) < cameraOptions.dragThreshold) return;
  if (!g.moved) map.setPointerCapture(event.pointerId);
  g.moved = blockClick = true;
  map.classList.add('map-dragging');
  const previous = screenToMap(g.last.x,g.last.y), next = screenToMap(p.x,p.y);
  const now = performance.now(), dt = Math.max(8, now-g.time);
  let reproject = false;
  if (pointers.size > 1) {
    const anchor = groundAt(previous);
    zoomLevel = clampZoom(zoomLevel*p.d/g.last.d);
    if (mode !== 'osm') {
      const twist = wrapAngle(p.angle-g.last.angle), spread = Math.abs(Math.log(p.d/g.last.d));
      azimuth += twist;
      if (mode==='iso' && Math.abs(twist)<.025 && spread<.035 && Math.abs(p.y-g.last.y)>Math.abs(p.x-g.last.x)*1.5) {
        elevation = clampTilt(elevation-(p.y-g.last.y)*cameraOptions.tilt);
      }
      reproject = true;
    }
    placeGround(anchor,next);
    g.vx=g.vy=0;
  } else if ((event.ctrlKey || g.right) && mode !== 'osm') {
    const anchor = groundAt(center);
    azimuth += (p.x-g.last.x)*cameraOptions.rotate;
    if (mode==='iso') elevation = clampTilt(elevation-(p.y-g.last.y)*cameraOptions.tilt);
    placeGround(anchor,center);
    reproject = true;
    g.vx=g.vy=0;
    g.rotate = true;
  } else {
    if (g.rotate) {
      g.anchor = groundAt(previous);
      g.rotate = false;
    }
    const beforeX = dx, beforeY = dy;
    if (g.anchor && cameraOptions.pan === 1) placeGround(g.anchor,next);
    else { dx += (next.x-previous.x)*cameraOptions.pan; dy += (next.y-previous.y)*cameraOptions.pan; }
    g.vx = limit((dx-beforeX)/dt,-cameraOptions.maxVelocity,cameraOptions.maxVelocity);
    g.vy = limit((dy-beforeY)/dt,-cameraOptions.maxVelocity,cameraOptions.maxVelocity);
  }
  g.last=p; g.time=now;
  updateCamera(reproject);
});

function inertia(vx,vy) {
  let time=performance.now();
  function step(now) {
    const dt=Math.min(32,now-time), damping=Math.exp(-cameraOptions.damping*dt);
    time=now; vx*=damping; vy*=damping;
    dx+=vx*dt; dy+=vy*dt; updateCamera();
    motionFrame=Math.hypot(vx,vy)>.025 ? requestAnimationFrame(step) : 0;
  }
  motionFrame=requestAnimationFrame(step);
}
function release(event) {
  if (!pointers.delete(event.pointerId)) return;
  const old=gesture;
  if (pointers.size) {
    const p=contact();
    gesture={start:p,last:p,anchor:groundAt(screenToMap(p.x,p.y)),moved:true,rotate:false,time:performance.now(),vx:0,vy:0};
    return;
  }
  gesture=null;
  map.classList.remove('map-dragging');
  if (event.type==='pointerup' && !old?.right && !old?.moved && old?.truck !== undefined) window.pickBenchmarkTruck?.(Number(old.truck));
  if (event.type==='pointerup' && old?.moved && performance.now()-old.time<85 && Math.hypot(old.vx,old.vy)>.12) inertia(old.vx,old.vy);
}
for (const type of ['pointerup','pointercancel','lostpointercapture']) map.addEventListener(type,release);
map.addEventListener('pointerleave', event => { if (!map.hasPointerCapture(event.pointerId)) release(event); });
window.addEventListener('blur', () => {
  for (const id of pointers.keys()) if (map.hasPointerCapture(id)) map.releasePointerCapture(id);
  pointers.clear(); gesture=null; nativeGesture=null; map.classList.remove('map-dragging'); cancelMotion();
});
map.addEventListener('click', event => {
  if (blockClick) { blockClick=false; event.stopImmediatePropagation(); event.preventDefault(); }
}, true);
map.addEventListener('contextmenu', event => event.preventDefault());
map.addEventListener('dblclick', event => {
  event.preventDefault();
  interrupt();
  const p=screenToMap(event.clientX,event.clientY);
  tween({zoom:clampZoom(zoomLevel*1.65)},p);
});
map.addEventListener('wheel', event => {
  event.preventDefault();
  window.stopBenchmarkFollow?.();
  if (nativeGesture) return;
  const point=screenToMap(event.clientX,event.clientY);
  const units=event.deltaMode===1 ? 16 : event.deltaMode===2 ? map.clientHeight : 1;
  const pixels=limit(event.deltaY*units,-250,250);
  const sideways=limit(event.deltaX*units,-250,250);
  if (!event.ctrlKey && mode!=='osm' && (
    (mode==='iso' && event.shiftKey) || (Math.abs(sideways)>Math.abs(pixels) && !event.shiftKey)
  )) {
    const target=wheelOrbit || {yaw:azimuth,elevation};
    if (event.shiftKey) target.elevation=clampTilt(target.elevation-(pixels || sideways)*cameraOptions.tilt*.45);
    else target.yaw-=sideways*cameraOptions.rotate*.45;
    tween(target);
    wheelOrbit=target;
    return;
  }
  if (!wheelTarget) {
    cancelMotion();
    wheelTarget={zoom:zoomLevel, point, anchor:groundAt(point), time:performance.now()};
    motionFrame=requestAnimationFrame(wheelStep);
  } else if (wheelTarget.point.x!==point.x || wheelTarget.point.y!==point.y) {
    wheelTarget.point=point;
    wheelTarget.anchor=groundAt(point);
  }
  wheelTarget.zoom=clampZoom(wheelTarget.zoom*Math.exp(-pixels*cameraOptions.wheel*(event.ctrlKey ? 1.4 : 1)));
}, {passive:false});

function wheelStep(now) {
  if (!wheelTarget) return;
  const {point,anchor,zoom,time}=wheelTarget;
  const ratio=Math.log(zoom/zoomLevel);
  const fraction=1-Math.exp(-Math.max(1,now-time)/35);
  zoomLevel=Math.abs(ratio)<.001 ? zoom : zoomLevel*Math.exp(ratio*fraction);
  placeGround(anchor,point);
  updateCamera();
  wheelTarget.time=now;
  if (zoomLevel!==zoom) motionFrame=requestAnimationFrame(wheelStep);
  else { wheelTarget=null; motionFrame=0; }
}

// Safari exposes native trackpad rotation separately from pointer and wheel events.
let nativeGesture=null;
map.addEventListener('gesturestart', event => {
  if (pointers.size) return;
  event.preventDefault(); interrupt();
  const point=Number.isFinite(event.clientX) ? screenToMap(event.clientX,event.clientY) : center;
  nativeGesture={point,anchor:groundAt(point),zoom:zoomLevel,yaw:azimuth};
}, {passive:false});
map.addEventListener('gesturechange', event => {
  if (!nativeGesture) return;
  event.preventDefault();
  const g=nativeGesture;
  zoomLevel=clampZoom(g.zoom*event.scale);
  if (mode!=='osm') azimuth=g.yaw+event.rotation*radians;
  placeGround(g.anchor,g.point); updateCamera(mode!=='osm');
}, {passive:false});
map.addEventListener('gestureend', () => { nativeGesture=null; });
