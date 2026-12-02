
const $=id=>document.getElementById(id), fmt=n=>n.toFixed(1), colors=['#62c9ff','#c5a4ff','#f7ca78','#fb90b7','#a5e87c'];
let sim,plan,sa,mode='iso',heat=true,traffic=false,running=false,selectedZone=1,selectedVan=0,selectedRoad=null,logs=[],initialB=0,zoomLevel=1,dx=0,dy=0,replayTimer=null,toastTimer=null,ghosts=[],incidentInfo=null;
const names=['Campus','University','Medical centre','Shishkin Park','Sports complex','Bus stop','Popov Technopark','West residential','East residential','Central Street','ArtSpace','Depot (model)'];
const labelOffset=[[-29,-31],[33,-17],[-11,-63],[-44,25],[-8,32],[34,18],[20,-15],[-12,31],[27,-20],[34,24],[40,18],[-25,30]];
const esc=s=>String(s).replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
