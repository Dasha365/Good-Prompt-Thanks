/* Static Innopolis landmarks and projection for the basemap. */
const cityGeography=[
 ['Campus','home',55.753869,48.740000],['University','uni',55.75379,48.74218],['Medical centre area','clinic',55.75405,48.74105],['Shishkin Park','park',55.75294,48.74024],['Sports complex','sport',55.75140,48.74240],['Central bus stop area','bus',55.75175,48.7453],['Popov Technopark','business',55.751838,48.751597],['Residential west','home',55.7494,48.7437],['Residential east','home',55.7488,48.7490],['Central St. 173 area','home',55.747450,48.751813],['ArtSpace','park',55.744273,48.748768],['Parkovaya depot (model)','depot',55.7453,48.7461]
];
const cityBounds={west:48.7355,east:48.7565,north:55.7561,south:55.7423};
const mercatorLatitude=lat=>Math.log(Math.tan(Math.PI/4+lat*Math.PI/360));
function projectCity(lat,lon){return {x:(lon-cityBounds.west)/(cityBounds.east-cityBounds.west)*780,y:(mercatorLatitude(cityBounds.north)-mercatorLatitude(lat))/(mercatorLatitude(cityBounds.north)-mercatorLatitude(cityBounds.south))*910};}
const cityAnchors=cityGeography.map(([name,type,lat,lon],id)=>({id,name,type,lat,lon,...projectCity(lat,lon)}));
