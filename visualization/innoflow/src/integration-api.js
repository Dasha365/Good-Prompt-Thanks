// Same-origin JavaScript interface; use the iframe to isolate CSS and globals.
window.INNOFLOW = Object.freeze({
  configure({level=1, slot=0, algorithm='sa'}={}) {
    if(![0,1,2].includes(level)||![0,1,2,3].includes(slot)||!['greedy','hill','sa'].includes(algorithm)) throw Error('Invalid configuration');
    $('level').value=String(level); $('slot').selectedIndex=slot; $('algo').value={greedy:'0',hill:'1',sa:'2'}[algorithm]; reset(); return this.getState();
  },
  start(){if(!running)play();},
  pause(){running=false;render();},
  reset(){reset();},
  step(){stepOnce();return this.getState();},
  incident(){accident();return this.getState();},
  setRoadClosed(id,closed=true){if(!roads.some(e=>e.id===id))throw Error('Unknown road: '+id);if(sim.blocked.has(id)!==Boolean(closed))toggleRoad(id);return this.getState();},
  clearRoads(){clearRoads();},
  orbit(yaw,pitch=0){orbit(yaw,pitch);}, roll(){return false;}, zoom(factor){if(!Number.isFinite(factor)||factor<=0)throw Error('Invalid zoom');zoom(factor);},
  focus(name='campus'){if(name==='university')universityView();else if(name==='campus')campusView();else fit();},
  setMode(value){if(!['iso','flat','osm'].includes(value))throw Error('Invalid mode');setMode(value);},
  labels(value){if(showNames!==Boolean(value))toggleNames();},
  buildingsOnly(value){if(architectureOnly!==Boolean(value))toggleArchitecture();},
  importGeometry(data){const raw=typeof data==='string'?data:JSON.stringify(data);setGeometry(raw,readGeometry(raw));return mappedCount(cityGeo);},
  saveOffline(){return saveOfflineSite();},
  getGeometry(){return cityGeo?JSON.parse(JSON.stringify(cityGeo)):null;},
  getState(){return JSON.parse(JSON.stringify({clock:sim.clock,running,metrics:metrics(sim),stock:sim.stock,target:sim.s.target,blocked:[...sim.blocked],rovers:sim.vans,zones:nodes,roads,algorithm:$('algo').value,geometryLoaded:!!cityGeo}));}
});
