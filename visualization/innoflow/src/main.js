document.body.classList.toggle('embed-map',new URLSearchParams(location.search).get('view')==='map');
camera();
drawBase();
startGeometry();
dismissStartup();
