/* Replay Python route sheets and events over the existing Innopolis map. */
(() => {
  const panel = $('pythonBenchmark');
  const caseSelect = $('benchmarkCase');
  const timeControl = $('benchmarkTime');
  const status = $('benchmarkStatus');
  const overlay = $('benchmarkOverlay');
  const mapImage = $('benchmarkImage');
  const fleetPanel = $('benchmarkFleet');
  const routePanel = $('benchmarkRouteSheet');
  const activityPanel = $('benchmarkEvents');
  const detourCase='edge_closure_detour';
  let manifestReady=false;
  const presets = ['edge_closure_detour', 'easy_morning_s11', 'medium_morning_s11', 'hard_morning_s11'];
  const START_DELAY_MS = 1000;
  let run, frame, startTimer, lastFrame, lastPaint, minute = 0, selected = null, following = null, playing = false;

  function imageCorners() {
    const {left,top,width,height}=benchmarkImageFrame;
    return [[left,top],[left+width,top],[left,top+height],[left+width,top+height]];
  }

  function alignBenchmarkImage() {
    const [a,b,c]=imageCorners().map(point=>P(...point));
    const {width,height}=benchmarkImageFrame;
    mapImage.setAttribute('width',width);
    mapImage.setAttribute('height',height);
    mapImage.setAttribute('transform',`matrix(${(b[0]-a[0])/width} ${(b[1]-a[1])/width} ${(c[0]-a[0])/height} ${(c[1]-a[1])/height} ${a[0]} ${a[1]})`);
  }

  function useReferenceImage(enabled) {
    const alreadyActive=document.body.classList.contains('provided-layout');
    document.body.classList.toggle('provided-layout',enabled);
    mapImage.toggleAttribute('hidden',!enabled);
    if (!enabled) {
      if (alreadyActive) { setMode(mode); drawBase(); }
      return;
    }
    if (!alreadyActive) {
      cancelMotion();
      mode='flat';
      elevation=Math.PI/2;
      azimuth=0;
      ['iso','flat','osm'].forEach(key=>$(key).classList.toggle('active',key==='flat'));
      $('modecaption').textContent='Plan view · benchmark map';
      $('attribution').textContent='© OpenStreetMap contributors';
    }
    alignBenchmarkImage();
    drawBase();
  }

  function fitBenchmarkView() {
    if (!run) return false;
    const projected=(run.referenceImage ? imageCorners() : [...run.points.values()]).map(point=>P(...point));
    const xs=projected.map(point=>point[0]), ys=projected.map(point=>point[1]);
    const loX=Math.min(...xs), hiX=Math.max(...xs), loY=Math.min(...ys), hiY=Math.max(...ys);
    zoomLevel=clampZoom(Math.min((run.referenceImage ? 910 : 775)/(hiX-loX || 1),(run.referenceImage ? 570 : 480)/(hiY-loY || 1),2.3));
    focusPoint=null;
    dx=(520-(loX+hiX)/2)*zoomLevel;
    dy=(330-(loY+hiY)/2)*zoomLevel;
    camera();
    paint();
    return true;
  }
  window.fitBenchmarkView=fitBenchmarkView;

  function pointLabel(id) {
    const index = /^n(\d+)$/.exec(id);
    return index ? `P${Number(index[1])+1}` : id;
  }

  function pointName(id) {
    const label=pointLabel(id);
    return `Point ${/^P\d+$/.test(label) ? label.slice(1) : label}`;
  }

  function roadName(edgeId) {
    const edge=run.edgeById.get(edgeId);
    return edge ? `${pointLabel(edge.from)} → ${pointLabel(edge.to)}` : edgeId;
  }

  function activityMarkup(event, trucks, stations) {
    const truck=trucks.get(event.truck_id);
    const rover=truck ? `Rover ${truck.index+1}` : '';
    let text, details='';
    switch (event.type) {
      case 'pickup':
      case 'drop_off': {
        const pickup=event.type==='pickup', count=Math.abs(event.amount);
        const station=stations.get(event.station_id);
        text=`<strong>${rover}</strong> · ${esc(pointLabel(event.node))} <b class="${pickup ? 'stock-add' : 'stock-remove'}">${pickup ? '+' : '-'}${count}</b>`;
        const change=pickup ? 'removed from the station' : 'added to the station';
        details=`On board: ${event.load}/${truck.capacity} · Station: ${event.stock}/${station.target} · ${count} ${change}`;
        break;
      }
      case 'edge_arrival':
        text=`<strong>${rover}</strong> · ${esc(roadName(event.edge_id))}`;
        details=`On board: ${event.load}/${truck.capacity}`;
        break;
      case 'road_closure':
        text=`Road closed: ${esc(event.closed_edge_ids.map(roadName).join(', '))}.`;
        break;
      case 'local_replan':
        text=event.reason
          ? `<strong>${rover}</strong> could not find a route from ${esc(pointName(event.node))}.`
          : `<strong>${rover}</strong> changed route at ${esc(pointName(event.node))}.`;
        details=event.reason || (event.new_edge_ids?.length ? `Next road: ${roadName(event.new_edge_ids[0])}` : '');
        break;
      case 'global_replan': {
        text=event.recovery_succeeded ? 'Recovery succeeded. Dispatch rebuilt the remaining assignments.'
          : 'Dispatch improved the remaining assignments.';
        const changed=Object.keys(event.after).filter(id =>
          JSON.stringify(event.before[id])!==JSON.stringify(event.after[id]));
        const describe=operations => operations.map(([station,amount]) =>
          `${pointLabel(stations.get(station).node_id)} ${amount>0 ? '+' : ''}${amount}`).join(', ') || 'no stops';
        details=changed.map(id=>`${id} · ${describe(event.before[id])} → ${describe(event.after[id])}`).join(' | ');
        break;
      }
      case 'global_replan_failed':
        text=event.recovery_needed ? 'Recovery failed.' : 'Global replanning failed.';
        details=event.reason || '';
        break;
      case 'global_replan_skipped':
        text='Global replanning kept the existing assignments.';
        details=event.reason || '';
        break;
      case 'van_complete':
        text=`<strong>${rover}</strong> finished at ${esc(pointName(event.node))}.`;
        details=`${event.distance_km.toFixed(2)} km traveled · On board: ${event.load}/${truck.capacity}`;
        break;
      case 'van_failed':
        text=`<strong>${rover}</strong> stopped at ${esc(pointName(event.node))} before completing the route.`;
        details=event.reason || '';
        break;
      default:
        return '';
    }
    const color=truck ? colors[truck.index % colors.length] : '';
    return `<div class="event" style="--rover-color:${color}"><time>${event.at_minute.toFixed(1)}</time><div>${text}${details ? `<small>${esc(details)}</small>` : ''}</div></div>`;
  }

  function updatePanel(element, markup) {
    if (element.lastMarkup === markup) return;
    const active = element.contains(document.activeElement) ? document.activeElement.dataset.benchmarkTruck : null;
    element.innerHTML = markup;
    element.lastMarkup = markup;
    if (active != null) element.querySelector(`[data-benchmark-truck="${active}"]`)?.focus({preventScroll:true});
  }

  function showFinalResult(data) {
    const metrics=data.metrics;
    $('benchmarkFinal').hidden=false;
    $('resultDistance').textContent=`${metrics.distance_km.toFixed(2)} km`;
    $('resultMakespan').textContent=`${metrics.makespan_minutes.toFixed(2)} min`;
    $('resultUnmet').textContent=`${metrics.unmet_target} scooters`;
    $('resultCompletion').textContent=metrics.complete ? 'Complete' : 'Incomplete';
    $('resultValidation').textContent=data.solution ? 'Passed official evaluator'
      : metrics.reason?.startsWith('Validation failed') ? 'Rejected' : 'No completed solution';
    $('benchmarkAdaptive').textContent=`Adaptive enabled · Global attempts: ${metrics.global_replan_attempts} · Accepted: ${metrics.global_replans} · Recovery needed: ${metrics.recovery_attempts} · Succeeded: ${metrics.recovery_successes} · Failed: ${metrics.recovery_failures}`;
  }

  function showRouteSheet(truck, sheet, completed) {
    if (routePanel.dataset.truck===truck.id && !routePanel.hidden) {
      routePanel.querySelectorAll('li[data-stop-index]').forEach((item,index)=>{
        item.dataset.served=String(index<completed);
      });
      return;
    }
    routePanel.dataset.truck=truck.id;
    routePanel.hidden=false;
    const stops=sheet.stops.map((stop,index)=>{
      const station=run.stations.get(stop.station_id);
      const amount=(stop.pickup || 0)-(stop.drop || 0);
      return `<li data-stop-index="${index}" data-served="${index<completed}">${esc(pointLabel(station.node_id))} · ${esc(stop.station_id)} · ${amount>0 ? '+' : ''}${amount}</li>`;
    }).join('');
    const edges=sheet.traversals.map(leg=>{
      const edge=run.edgeById.get(leg.edge_id);
      return `<div class="routeitem"><b>${esc(leg.edge_id)}</b><span>${esc(roadName(leg.edge_id))} · ${leg.depart_minute.toFixed(2)}–${leg.arrive_minute.toFixed(2)} min · ${edge.distance_km} km</span></div>`;
    }).join('');
    routePanel.innerHTML=`<h3>Route Sheet · ${esc(truck.id)}</h3>
      <p>${sheet.distance_km.toFixed(2)} km · End time ${sheet.finish_minute.toFixed(2)} min · Final load ${sheet.final_load}</p>
      <details open><summary>Recorded service stops (${sheet.stops.length})</summary><ol>${stops}</ol></details>
      <details><summary>Traversed edges (${sheet.traversals.length})</summary><div class="routeList">${edges}</div></details>`;
    if (sheet.remaining_operations.length) {
      const remaining=sheet.remaining_operations.map(([id,count])=>`${esc(id)} ${count>0 ? '+' : ''}${count}`).join(' → ');
      routePanel.insertAdjacentHTML('beforeend',`<p>Unfinished operations: ${remaining}</p>`);
    }
  }

  function paint() {
    if (!run) return;
    if (run.referenceImage) alignBenchmarkImage();
    const {case: scenario, routes, events, points, edgeById, geometry} = run;
    const visible = events.filter(event => event.at_minute <= minute + 1e-9);
    const closed = new Set(visible.flatMap(event => event.closed_edge_ids && event.type === 'road_closure'
      ? event.closed_edge_ids : []));
    const stock = new Map(scenario.stations.map(s => [s.id, s.available]));
    const loads = new Map(scenario.trucks.map(t => [t.id, t.initial_load]));
    const served = new Map();
    for (const event of visible) {
      if (event.type === 'pickup' || event.type === 'drop_off') {
        stock.set(event.station_id, event.stock);
        loads.set(event.truck_id, event.load);
        served.set(event.truck_id,(served.get(event.truck_id) || 0)+1);
      }
    }
    const position = id => P(...points.get(id));
    const density = scenario.nodes.length>=64 ? .58 : scenario.nodes.length>=24 ? .79 : 1;
    const streetId=edge=>[edge.from,edge.to].sort().join('|');
    const streets = new Map();
    for (const edge of scenario.edges) {
      const key=streetId(edge);
      if (!streets.has(key)) streets.set(key,[]);
      streets.get(key).push(edge);
    }
    const routeStyles=new Map();
    let markers = '', stockBadges = '';
    const stationNodes=new Map(scenario.stations.map(station=>[station.node_id,station.id]));
    const labelScale=1/Math.max(1,zoomLevel**.8);
    for (const node of scenario.nodes) {
      const [x, y] = position(node.id);
      markers += `<circle data-node-id="${esc(node.id)}" cx="${x}" cy="${y}" r="${(scenario.nodes.length>=64 ? 4 : 5.5) / Math.max(1,zoomLevel)}" fill="#b9d1d1" stroke="#142630" vector-effect="non-scaling-stroke" stroke-width="2"><title>${esc(node.id)}${stationNodes.has(node.id) ? ' · '+esc(stationNodes.get(node.id)) : ''}</title></circle>`;
      if (!stationNodes.has(node.id)) markers += `<text class="benchmark-point-label" x="${x+6*labelScale}" y="${y-5*labelScale}" font-size="${9*labelScale}">${esc(pointLabel(node.id))}</text>`;
    }
    const badgeBoxes = [];
    const badgeScale = 1/Math.max(1,zoomLevel**.8);
    const shifts = [[0,-30],[35,-24],[-35,-24],[0,30],[35,24],[-35,24],
      [0,-54],[0,54],[55,0],[-55,0],[0,0]];
    for (const station of scenario.stations) {
      const [x, y] = position(station.node_id);
      const count = stock.get(station.id);
      const color = count === station.target ? '#a3f4c9' : count > station.target ? '#f5c17a' : '#ff8791';
      const label = `${count}/${station.target}`;
      const size = scenario.nodes.length>=64 ? 11 : 13;
      const halfWidth = Math.max(15,label.length*size*.30+5);
      const w = (halfWidth+2)*badgeScale, h = (size*.7+5)*badgeScale;
      const candidates = shifts.map(([u,v]) => [x+u*badgeScale,y+v*badgeScale]);
      const badge = candidates.find(([u,v]) => badgeBoxes.every(box =>
        Math.abs(box.x-u)>=box.w+w || Math.abs(box.y-v)>=box.h+h)) || [x,y];
      const [badgeX,badgeY] = badge;
      badgeBoxes.push({x:badgeX,y:badgeY,w,h});
      if (badgeX!==x || badgeY!==y) {
        markers += `<line x1="${x}" y1="${y}" x2="${badgeX}" y2="${badgeY}" stroke="${color}" opacity=".7" vector-effect="non-scaling-stroke" pointer-events="none"/>`;
      }
      stockBadges += `<g class="zone benchmark-station" pointer-events="none" data-station-id="${esc(station.id)}" transform="translate(${badgeX} ${badgeY}) scale(${badgeScale})"><title>${esc(pointName(station.node_id))} · ${esc(station.id)}: ${count}/${station.target}</title><rect class="zonecore" x="${-halfWidth}" y="${-size*.7}" width="${halfWidth*2}" height="${size*1.4}" rx="${size*.65}" fill="#13262e" stroke="${color}" stroke-width="2.2"/><text y="${size*.32}" text-anchor="middle" fill="#f6fcf9" font-size="${size}" font-weight="750" pointer-events="none">${label}</text><text class="benchmark-point-label" y="${-size*.7-3}" text-anchor="middle" font-size="${size*.73}">${esc(pointLabel(station.node_id))}</text></g>`;
    }
    const fleet = [];
    for (const [i, truck] of scenario.trucks.entries()) {
      const color = colors[i % colors.length];
      const sheet=routes[truck.id];
      const visited=[pointLabel(truck.start_node_id)];
      let world = points.get(truck.start_node_id), heading = 0, activeRoad = null;
      for (const leg of sheet.traversals) {
        const edge = edgeById.get(leg.edge_id);
        const departed=leg.depart_minute<=minute;
        const muted=selected!==null && selected!==i;
        const key=streetId(edge), priority=(selected===i ? 4 : 0)+(departed ? 2 : 1);
        if (!routeStyles.has(key) || priority>routeStyles.get(key).priority) {
          routeStyles.set(key,{color,priority,departed,muted,highlight:selected===i});
        }
        if (leg.arrive_minute<=minute+1e-9) visited.push(pointLabel(leg.target));
        if (minute < leg.depart_minute) continue;
        const fraction = Math.min(1, (minute - leg.depart_minute) / (leg.arrive_minute - leg.depart_minute));
        const sample=benchmarkRoadSample(geometry.get(leg.edge_id),fraction);
        world=sample.point;
        activeRoad=fraction<1 ? leg.edge_id : null;
        const [x1,y1]=P(...sample.a), [x2,y2]=P(...sample.b);
        heading = Math.atan2(y2 - y1, x2 - x1) * 180 / Math.PI;
      }
      if (following === i) trackCamera(world);
      const [x, y] = P(...world);
      const load = loads.get(truck.id);
      markers += `<g data-benchmark-truck="${i}" ${activeRoad ? `data-active-road="${esc(activeRoad)}"` : ''}>${roverMarker({x,y,heading,zoom:zoomLevel,color,id:i,load,capacity:truck.capacity})}</g>`;
      const path=visited.map(esc).join(' <span class="benchmark-route-arrow">→</span> ');
      const completed=served.get(truck.id) || 0;
      const nextStop=sheet.stops[completed]?.station_id || sheet.remaining_operations[0]?.[0];
      const nextNode=nextStop ? pointLabel(run.stations.get(nextStop).node_id) : '—';
      const positionLabel=activeRoad ? roadName(activeRoad) : visited.at(-1);
      const left=sheet.stops.length-completed+sheet.remaining_operations.length;
      const detail=`At ${esc(positionLabel)} · Next ${esc(nextNode)} · Stops ${completed} done / ${left} left`;
      if (selected===i) showRouteSheet(truck,sheet,completed);
      fleet.push(`<button class="van ${selected===i ? 'chosen' : ''}" style="--rover-color:${color}" data-benchmark-truck="${i}" aria-pressed="${selected===i}"><span class="rover-card-head"><strong>Rover ${i+1} · ${esc(truck.id)}</strong><span>On board: ${load}/${truck.capacity}</span></span><span class="rover-path">${detail}</span><span class="rover-path">${path}</span></button>`);
    }
    let roads='', closures='';
    const fade=(foreground,amount)=>{
      const base=[97,124,131];
      const rgb=base.map((value,i)=>Math.round(value+(parseInt(foreground.slice(1+i*2,3+i*2),16)-value)*amount));
      return 'rgb('+rgb.join(',')+')';
    };
    for (const [key,directions] of streets) {
      const [edge]=directions, style=routeStyles.get(key);
      const closedDirections=directions.filter(direction=>closed.has(direction.id));
      const fullyClosed=closedDirections.length===directions.length;
      const [[x1,y1],[x2,y2]]=geometry.get(edge.id).map(point=>P(...point));
      const opacity=style?.muted ? .10 : style?.departed ? .96 : .46;
      const color=fullyClosed ? '#ff8791' : style ? fade(style.color,opacity) : '#617c83';
      const dash=fullyClosed ? '6 5' : style && !style.departed && !style.muted ? '7 5' : '';
      const width=(style?.highlight ? 8 : 6)*density;
      roads+=`<line class="benchmark-street" x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${color}" stroke-width="${width}" stroke-dasharray="${dash}" stroke-linecap="round" vector-effect="non-scaling-stroke" data-road-id="${esc(edge.id)}" data-street-pair="${esc(key)}" data-route-opacity="${style ? opacity : ''}" pointer-events="none"><title>${esc(directions.map(d=>roadName(d.id)).join(' / '))}</title></line>`;
      if (!closedDirections.length) continue;
      const [x,y]=P(...benchmarkRoadSample(geometry.get(edge.id),.5).point);
      const closureLabel=closedDirections.map(d=>roadName(d.id)).join(' / ');
      const icon=fullyClosed ? '×' : '!';
      closures+=`<g transform="translate(${x} ${y}) scale(${labelScale})" class="benchmark-closure" data-closed-edge-ids="${esc(closedDirections.map(d=>d.id).join(' '))}"><title>Closed: ${esc(closureLabel)}</title><circle r="9" fill="#792b3c" stroke="#ff9da9"/><text y="4" text-anchor="middle" fill="white" font-size="12" font-weight="bold" pointer-events="none">${icon}</text></g>`;
    }
    overlay.innerHTML = roads + closures + markers + stockBadges;
    updatePanel(fleetPanel,fleet.join(''));
    if (selected===null) routePanel.hidden=true;
    $('benchmarkClear').disabled = selected === null;
    $('benchmarkFollow').disabled = selected === null;
    $('benchmarkFollow').textContent = following === null ? 'Follow selected' : 'Stop following';
    $('clockmap').textContent = minute.toFixed(1) + ' min';
    $('slotlabel').textContent = scenario.period;
    const deficit = scenario.stations.reduce((sum, s) => sum + Math.max(0, s.target - stock.get(s.id)), 0);
    $('benchmarkMetrics').textContent = `Playback · ${minute.toFixed(1)} / ${run.metrics.makespan_minutes.toFixed(1)} min · Current unmet demand ${deficit}`;
    const selectedTruck = selected === null ? null : scenario.trucks[selected].id;
    const roverEvents = visible.filter(e => selectedTruck === null || e.truck_id === selectedTruck || !e.truck_id);
    $('benchmarkActivityTitle').textContent = selected === null ? 'Activity' : `Rover ${selected+1} activity`;
    const entries = roverEvents.slice().reverse().map(e => activityMarkup(e,run.trucks,run.stations)).join('');
    updatePanel(activityPanel,entries || '<p class="muted">No activity yet.</p>');
    timeControl.value = minute;
    return true;
  }

  window.renderBenchmarkOverlay = paint;
  window.stopBenchmarkFollow = () => { following = null; };

  function updatePlayback() {
    $('benchmarkPlay').textContent = startTimer ? 'Starting…' : playing ? 'Pause' : 'Play';
  }

  function stop() {
    clearTimeout(startTimer);
    startTimer = null;
    playing = false;
    lastFrame = lastPaint = 0;
    cancelAnimationFrame(frame);
    updatePlayback();
  }

  function animate(now) {
    if (!playing) return;
    if (lastFrame) minute = Math.min(run.metrics.makespan_minutes, minute + (now - lastFrame) / 1000 * Number($('benchmarkSpeed').value));
    lastFrame = now;
    if (!lastPaint || now - lastPaint >= 30) {
      lastPaint = now;
      paint();
    }
    if (minute >= run.metrics.makespan_minutes) {
      paint();
      stop();
    } else frame = requestAnimationFrame(animate);
  }

  function playBenchmark() {
    if (playing || startTimer) return stop();
    if (!run || run.metrics.makespan_minutes === 0) return;
    if (minute >= run.metrics.makespan_minutes) minute = 0;
    paint();
    startTimer = setTimeout(() => {
      startTimer = null;
      playing = true;
      updatePlayback();
      frame = requestAnimationFrame(animate);
    }, START_DELAY_MS);
    updatePlayback();
  }

  $('benchmarkPlay').addEventListener('click', playBenchmark);
  timeControl.addEventListener('input', () => { stop(); minute = Number(timeControl.value); paint(); });

  function selectVehicle(event) {
    const item = event.target.closest('[data-benchmark-truck]');
    if (!item) return;
    pickTruck(Number(item.dataset.benchmarkTruck));
  }

  function pickTruck(index) {
    selected = index;
    if (following !== null) following = selected;
    paint();
  }

  window.pickBenchmarkTruck = pickTruck;
  overlay.addEventListener('click', selectVehicle);
  $('benchmarkFleet').addEventListener('click', selectVehicle);
  $('benchmarkFollow').addEventListener('click', () => {
    following = following === null ? selected : null;
    paint();
  });

  $('benchmarkClear').addEventListener('click', () => {
    const wasFollowing = following !== null;
    selected = following = null;
    if (wasFollowing) fitBenchmarkView();
    else paint();
  });

  function describeSelection() {
    $('benchmarkSolve').disabled = !manifestReady || !caseSelect.value;
    status.textContent = caseSelect.value===detourCase
      ? 'Control test: a road closes while the rovers are on their way.'
      : '';
  }
  caseSelect.addEventListener('change',describeSelection);

  $('benchmarkExit').addEventListener('click', () => {
    stop();
    run = null;
    useReferenceImage(false);
    overlay.innerHTML = '';
    document.body.classList.remove('python-benchmark','night');
    document.body.classList.add('city-idle');
    $('benchmarkTransport').hidden = true;
    $('benchmarkFinal').hidden=true;
    routePanel.hidden=true;
    caseSelect.value='';
    describeSelection();
    for (const id of ['benchmarkMeta','benchmarkMetrics','benchmarkAdaptive','clockmap','slotlabel']) $(id).textContent='';
    updatePanel(fleetPanel,'');
    updatePanel(activityPanel,'');
    $('benchmarkActivityTitle').textContent='Activity';
    showOptimization(null);
    $('mapcount').textContent = cityGeo ? `${mappedCount(cityGeo)} mapped buildings` : 'Innopolis base map';
    fit();
  });

  function showOptimization(history) {
    const holder = $('benchmarkOptimization');
    holder.replaceChildren();
    if (!history) return;
    const title = document.createElement('p');
    title.textContent = `SA objective: ${history.initial_cost.toFixed(2)} → ${history.best_cost.toFixed(2)} · ${history.attempted} iterations`;
    const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
    svg.setAttribute('viewBox', '0 0 250 65');
    svg.setAttribute('aria-label', 'Best feasible objective by iteration');
    const line = document.createElementNS(svg.namespaceURI, 'polyline');
    const span = Math.max(1, history.initial_cost - history.best_cost);
    const trace = [...history.convergence, [history.attempted, history.best_cost]];
    const coords = trace.flatMap(([step, value], i) => {
      const x = 5 + step / Math.max(1, history.attempted) * 240;
      const y = 8 + (history.initial_cost - value) / span * 48;
      const before = i ? 8 + (history.initial_cost - trace[i-1][1]) / span * 48 : y;
      return [[x,before], [x,y]];
    });
    line.setAttribute('points', coords.map(pair => pair.join(',')).join(' '));
    line.setAttribute('fill', 'none');
    line.setAttribute('stroke', '#a3f4c9');
    svg.append(line);
    holder.append(title, svg);
  }

  panel.addEventListener('submit', async event => {
    event.preventDefault();
    if (!manifestReady || !caseSelect.value) return;
    stop();
    const button = $('benchmarkSolve');
    button.disabled = true;
    status.textContent = 'Solving in Python…';
    try {
      const response = await fetch('/api/solve', {method:'POST', headers:{'Content-Type':'application/json'},
        body: JSON.stringify({case_id:caseSelect.value, mode:'adaptive'})});
      const data = await response.json();
      if (!response.ok) throw Error(data.error);
      const points=benchmarkPoints(data.case.nodes);
      run = {...data, points, referenceImage:layoutsBySize.has(data.case.nodes.length), geometry:new Map(data.case.edges.map(edge=>[edge.id,[points.get(edge.from),points.get(edge.to)]])),
        edgeById: new Map(data.case.edges.map(edge => [edge.id, edge])),
        trucks: new Map(data.case.trucks.map((truck,index) => [truck.id,{...truck,index}])),
        stations: new Map(data.case.stations.map(station => [station.id,station]))};
      minute = 0;
      selected = following = null;
      timeControl.max = data.metrics.makespan_minutes;
      document.body.classList.remove('city-idle','night');
      document.body.classList.add('python-benchmark');
      $('benchmarkTransport').hidden = false;
      showFinalResult(data);
      routePanel.hidden=true;
      $('mapcount').textContent = `${data.case.nodes.length} nodes / ${data.case.edges.length} directed edges`;
      $('benchmarkMeta').textContent = `${data.case.id} · ${data.case.nodes.length} nodes · ${data.case.stations.length} stations · ${data.case.period}`;
      status.textContent = data.metrics.complete
        ? `Verified · ${data.metrics.distance_km.toFixed(2)} km · ${data.metrics.makespan_minutes.toFixed(2)} min`
        : `Incomplete · ${data.metrics.reason}`;
      showOptimization(data.optimization);
      useReferenceImage(run.referenceImage);
      fitBenchmarkView();
      playBenchmark();
    } catch (error) {
      status.textContent = error.message;
    } finally { button.disabled = false; }
  });

  async function loadManifest() {
    if (location.protocol === 'file:') return;
    try {
      const response = await fetch('/api/cases');
      if (!response.ok) throw Error('Start the local ScooterFlow server.');
      const cases = await response.json(), byId = new Map(cases.map(item => [item.id, item]));
      caseSelect.querySelectorAll('optgroup').forEach(group=>group.remove());
      for (const [title, rows] of [['Quick picks', presets.map(id => byId.get(id)).filter(Boolean)],
        ...['easy','medium','hard','edge'].map(level => [level, cases.filter(item => item.difficulty === level && !presets.includes(item.id))])]) {
        const group = document.createElement('optgroup');
        group.label = title;
        for (const row of rows) group.append(new Option(row.id===detourCase ? 'Road closure detour (control test)' : row.id, row.id));
        caseSelect.append(group);
      }
      manifestReady=true;
      caseSelect.value='';
      describeSelection();
    } catch (error) { status.textContent = error.message; }
  }
  loadManifest();
})();
