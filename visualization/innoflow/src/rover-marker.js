// Returns SVG markup for the existing isometric rover marker (not a mesh).
// x/y are projected map coordinates; heading is a screen-space angle in degrees.
function roverMarker({x,y,heading=0,zoom=1,color='#62c9ff',id=0,load=0,capacity=10,click=false}) {
  if (![x,y,heading,zoom,id,load,capacity].every(Number.isFinite)) throw new TypeError('Invalid rover coordinates');
  if (!/^#[0-9a-f]{6}$/i.test(color)) color='#62c9ff';
  const label=`R${id+1} · ${load}/${capacity}`;
  const badgeWidth=label.length*5.2+10;
  return `<g class="vanmarker" data-rover-id="${id}" ${click ? `onclick="selectVan(${id})"` : ""} transform="translate(${x} ${y-5}) scale(${1.65/Math.max(1,zoom)})"><title>Rover ${id+1} · ${load}/${capacity} scooters on board</title><ellipse rx="24" ry="14" fill="${color}" opacity=".18" filter="url(#glow)"/><g transform="rotate(${heading})"><ellipse cx="1" cy="10" rx="18" ry="8" fill="#08121b" opacity=".42"/><!-- wheel sets -->${[-12,0,12].map(w=>`<g><circle cx="${w}" cy="7.5" r="4.2" fill="#161d22" stroke="#6f7d85" stroke-width=".7"/><circle cx="${w}" cy="7.5" r="2.5" fill="#394750" stroke="#dce9ee" stroke-width=".55"/><circle cx="${w-1.2}" cy="0" r="4.2" fill="#161d22" stroke="#6f7d85" stroke-width=".7"/><circle cx="${w-1.2}" cy="0" r="2.5" fill="#394750" stroke="#dce9ee" stroke-width=".55"/><path d="M${w-1.2} 1.8L${w-4.5} 4.8M${w-1.2} 1.8L${w+1.8} 5.3" stroke="#52616a" stroke-width="1.1" stroke-linecap="round"/></g>`).join('')}<!-- chassis -->
<polygon points="-13,-7 -3,-12 15,-12 19,-8 8,-3 -10,-3" fill="#f2f4f2" stroke="#a3b2b8" stroke-width=".8"/>
<polygon points="-10,-3 8,-3 8,5 -10,5" fill="#d7dcdc" stroke="#8f9ea4" stroke-width=".7"/>
<polygon class="vanbody" points="8,-3 19,-8 19,0 8,5" fill="#a9b2b6" stroke="#85939a" stroke-width=".7"/>
<polygon points="-11.1,-6.2 -3.7,-9.8 12.1,-9.8 15.2,-7.2 5.8,-4.5 -7.8,-4.5" fill="#fbfcfb" stroke="#d7e0e3" stroke-width=".55"/>
<polygon points="-9.6,-1.4 10.9,-1.4 10.9,2.6 -9.6,2.6" fill="#121d23" stroke="#405560" stroke-width=".6"/>
<path d="M-9.2 .6H10.4" stroke="#9eefff" stroke-width=".8" opacity=".95"/>
<circle cx="3.5" cy="0.6" r="2.2" fill="#0b1d24" stroke="#7d9199" stroke-width=".55"/><circle cx="3.5" cy="0.6" r="1.25" fill="#4e8fb4"/><circle cx="-4.5" cy="0.7" r=".8" fill="#3f6b85"/><circle cx="-1.8" cy="0.7" r=".8" fill="#3f6b85"/>
<path d="M-10 4.3H6.8" stroke="${color}" stroke-width="1.2"/>
<path d="M11.7 -8.5V-15.8" stroke="#8ea2aa" stroke-width="1"/><path d="M11.7 -15.8l6 2.3-6 2.5Z" fill="#ff626d" stroke="#7b2731" stroke-width=".35"/>
<ellipse cx="7.5" cy="-7.2" rx="3.8" ry="1.7" fill="#1d2a31" stroke="#7e9197" stroke-width=".45"/><ellipse cx="7.5" cy="-7.5" rx="2.6" ry="1.05" fill="#d8dddd"/><path d="M-8.8 3.6h2.8m10.2 0h2.8" stroke="#f5d39a" stroke-width="1.25" stroke-linecap="round"/>
</g><rect x="14" y="-27" width="${badgeWidth}" height="13" rx="4" fill="${color}" opacity=".96"/><text class="rover-load-label" x="${14+badgeWidth/2}" y="-18" text-anchor="middle" font-size="8.5" fill="#10212a" font-weight="bold">${label}</text></g>`;
}
