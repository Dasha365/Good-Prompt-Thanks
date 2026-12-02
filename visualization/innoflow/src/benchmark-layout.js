/* The archive fixes benchmark placements in the coordinate space of its map image. */
const layoutData = JSON.parse($('benchmarkLayouts').textContent);
const layoutsBySize = new Map(Object.values(layoutData.layouts).map(layout=>[layout.node_count,layout]));
const benchmarkImageFrame = {
  left:390-layoutData.image.width_px/2,
  top:455-layoutData.image.height_px/2,
  width:layoutData.image.width_px,
  height:layoutData.image.height_px
};
// Register the volumetric city to the reference image by the university and
// Popov Technopark landmarks. Benchmark node positions still come from the JSON.
const referenceRegistration = (() => {
  const anchors=[cityAnchors[1],cityAnchors[6]];
  const imageAnchors=[[210,171],[367,134]];
  const [university,technopark]=anchors;
  const [a,b]=imageAnchors;
  const ux=technopark.x-university.x, uy=technopark.y-university.y;
  const vx=b[0]-a[0], vy=b[1]-a[1];
  const den=ux*ux+uy*uy;
  const c=(ux*vx+uy*vy)/den, s=(ux*vy-uy*vx)/den;
  return {scale:Math.hypot(c,s), point(x,y) {
    const dx=x-university.x, dy=y-university.y;
    return [benchmarkImageFrame.left+a[0]+c*dx-s*dy,benchmarkImageFrame.top+a[1]+s*dx+c*dy];
  }};
})();
const controlPoints = [0,3,4,10,5].map(i=>[cityAnchors[i].x,cityAnchors[i].y]);

function benchmarkPoints(items) {
  const layout=layoutsBySize.get(items.length);
  if (!layout) {
    if (items.length!==controlPoints.length) throw Error(`No Innopolis placement for ${items.length} nodes`);
    const ordered=[...items].sort((a,b)=>a.id.localeCompare(b.id,'en',{numeric:true}));
    return new Map(ordered.map((item,index)=>[item.id,controlPoints[index]]));
  }
  const {left,top,width,height}=benchmarkImageFrame;
  return new Map(items.map(item=>{
    const point=layout.nodes[item.id];
    if (!point) throw Error(`Missing placement for benchmark node ${item.id}`);
    return [item.id,[left+point.u*width,top+point.v*height]];
  }));
}

function benchmarkRoadSample([a,b],fraction) {
  return {point:a.map((value,i)=>value+(b[i]-value)*fraction),a,b};
}
