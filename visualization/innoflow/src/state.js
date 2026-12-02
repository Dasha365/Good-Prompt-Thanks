const $ = id => document.getElementById(id);
const colors = ['#62c9ff','#c5a4ff','#f7ca78','#fb90b7','#a5e87c'];
let mode='iso', zoomLevel=1, dx=0, dy=0, toastTimer=null;
const esc = value => String(value).replace(/[&<>"']/g, char => (
  {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[char]
));

function toast(message) {
  const box=$('toast');
  box.textContent=message;
  box.classList.remove('hidden');
  clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>box.classList.add('hidden'),4200);
}
