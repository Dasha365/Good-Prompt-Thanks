const pageOptions=new URLSearchParams(location.search);
document.body.classList.toggle('embed-map',pageOptions.get('view')==='map');
$('benchbody').innerHTML='<table><tr><th>Scenario</th><th>Algorithm</th><th>Incident</th><th>Distance km</th><th>Makespan min</th><th>Imbalance</th></tr>'+benchmarkData.map(r=>`<tr><td>${r.level}</td><td>${r.algorithm}</td><td>${r.closure?'Yes':'No'}</td><td>${fmt(r.distance)}</td><td>${fmt(r.makespan)}</td><td>${r.imbalance}</td></tr>`).join('')+'</table>';
['level','slot','algo'].forEach(id=>$(id).addEventListener('change',reset));$('heatbtn').classList.add('active');
if (pageOptions.get('demo')==='1') {
  document.body.classList.remove('city-idle');
  $('benchmarkReport').hidden=true;
  reset();
} else {
  camera();
  drawBase();
}
startGeometry();
dismissStartup();setInterval(()=>{if(running){for(let i=0;i<+$('speed').value&&!done(sim);i++)advance(.25);render()}},100);


window.dispatchEvent(new Event('innoflow-ready'));
