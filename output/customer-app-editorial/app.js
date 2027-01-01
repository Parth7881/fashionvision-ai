'use strict';

const app = document.querySelector('#app');
const s = {group:'male', occasion:'formal', garment:'', page:'home', lens:'rear', look:0, mode:'shirt', companion:false};
let scheduled = [];
const svg = (inside, view='0 0 24 24') => '<svg aria-hidden="true" fill="none" viewBox="'+view+'" stroke="currentColor" stroke-width="1.4" stroke-linecap="round" stroke-linejoin="round">'+inside+'</svg>';
const paths = {
  right:'<path d="M4 12h15m-6-6 6 6-6 6"/>', left:'<path d="M20 12H5m6-6-6 6 6 6"/>',
  flip:'<path d="M3 10a9 9 0 0 1 15-5l2 2m0-4v4h-4M21 14a9 9 0 0 1-15 5l-2-2m0 4v-4h4"/><circle cx="12" cy="12" r="3"/>',
  eye:'<path d="M2 12s3.8-7 10-7 10 7 10 7-3.8 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="2.7"/>',
  camera:'<path d="M3 7h4l2-3h6l2 3h4v13H3z"/><circle cx="12" cy="13" r="3.5"/>'
};
const icon = n => '<span class="icon">'+svg(paths[n])+'</span>';
const flat = {
 shirt:'<path d="m17 8 5-3 5 3 7 2 5 18-5 2-5-12 1 19q-8 3-16 0l1-19-5 12-5-2 5-18zM17 8l1 7 4-4 4 4 1-7m-5 3v25m4-17h4"/><path d="m8 25 4 2m20 0 5-2M17 8l5 3 5-3"/>',
 blouse:'<path d="m17 7 5 2 5-2 6 4 5 10-5 2-4-6-1 9 3 10q-9 3-18 0l3-10-1-9-4 6-5-2 5-10zM17 7q1 8 5 10 4-2 5-10m-5 10v17m-6-8q5 3 12 0"/><path d="m18 11 4 5 4-5"/>',
 trousers:'<path d="M11 6h22l1 14-2 20h-8l-2-21-3 21h-8l-1-20zM12 10h20m-11 0v7l3-2v-5M16 11q0 5-5 7m17-7q0 5 5 7M16 22l-1 15m13-15v15"/>',
 dress:'<path d="m16 6 6 3 6-3 5 8-5 4-1 6 7 15q-12 4-24 0l7-15-1-6-5-4zM17 24h10m-9-15q4 7 8 0M20 27l-2 9m6-9 2 9"/>',
 jacket:'<path d="m17 7 5-2 5 2 7 4 4 23-5 1-5-15 2 19H14l2-19-5 15-5-1 4-23zM17 7l-2 9 4 1-2 3 5 11 5-11-2-3 4-1-2-9m-10 0 5 19 5-19m-5 19v12m-7-9h4m6 0h4"/>',
 kurta:'<path d="m17 7 5-1 5 1 7 4 4 19-5 1-5-14 2 22H14l2-22-5 14-5-1 5-19zM17 7q5 7 10 0m-5 3v10m-7 14h14"/>',
 pair:'<path d="m8 7 5-2 5 2 5 2 3 11-4 1-3-6 1 12H6l1-12-3 6-3-1L4 9zM9 7l4 5 4-5m-4 5v12M26 16h14l1 10-1 14h-5l-2-14-2 14h-5l-1-14zM27 20h12"/>',
 tee:'<path d="m15 8 7-1 7 1 10 7-5 7-5-4v18H15V18l-5 4-5-7zM17 8q5 8 10 0m-10 25h10"/>'
};
const drawing = k => svg(flat[k] || flat.shirt,'0 0 44 44');
const brand = '<span class="brand">Fashion <i>Vision</i><small>AI</small></span>';
const names = {male:'Male',female:'Female'};
const titles = {formal:'Formal', western:'Western', traditional_festive:'Traditional & festive', casual_outing:'Casual & outing', party_wedding:'Party & wedding', sports_activewear:'Sports & activewear', home_nightwear:'Home & nightwear'};
const symbols = ['jacket','trousers','kurta','tee','dress','tee','blouse'];
const shirtLooks = ['Ice blue poplin','White Oxford','Navy microcheck','Dusty rose cotton','Blue banker stripe','Sage twill','Charcoal Oxford','Lavender pinpoint','Ivory herringbone','Petrol blue cotton'];
const bottomLooks = ['Navy tailored','Charcoal pleats','Sand twill','Grey pinstripe','Taupe tailored'];
const pairLooks = ['Ice blue & navy','Ivory & charcoal','Midnight & sand','Rose & pinstripe','Sage & taupe'];
const looks = () => s.mode==='shirt' ? shirtLooks : s.mode==='bottom' ? bottomLooks : pairLooks;
const sampleItem = () => s.mode==='shirt' ? (s.group==='female'?'Office shirt':'Formal shirt') : s.mode==='bottom' ? 'Tailored trousers' : 'Full outfit';
const photo = () => s.mode==='shirt' ? 'assets/'+s.group+'-'+String(s.look+1).padStart(2,'0')+'.webp' : 'assets/'+s.group+'-pair-'+(s.look+1)+'.webp';
const backMap = {occasion:'home',garment:'occasion',camera:'garment',empty:'garment'};
function header(back,tail='') {
  return '<header class="top"><div class="withback">'+(back?'<button type="button" data-do="back" class="back" aria-label="Go back">'+icon('left')+'</button>':'')+brand+'</div>'+tail+'</header>';
}
function shell(content){return '<div class="shell">'+content+'</div>';}
function cancelTimers(){scheduled.forEach(clearTimeout);scheduled=[];}
function later(fn,ms){scheduled.push(setTimeout(fn,ms));}
function show(page){
  cancelTimers();
  s.page=page;
  app.className=page;
  app.dataset.collection=s.group;
  const pages={home,occasion,garment,camera,analysis,display,results,private:privateView,empty};
  app.innerHTML=pages[page]();
  app.focus({preventScroll:true});
  if(page==='analysis'){
    const video=app.querySelector('video');
    if(!matchMedia('(prefers-reduced-motion: reduce)').matches) video.play().catch(()=>{
      if(!video.isConnected)return;
      video.parentElement.querySelector('.poster').style.display='block';
      video.remove();
    });
    // UI fixture: a future inference completion event will drive this transition.
    later(()=>show('display'),9200);
  }
}
function home(){
  return shell('<header class="cover-head"><h1>'+brand+'</h1></header><div class="cover-photo" role="img" aria-label="Two models in a studio, he wears a petrol shirt on the left and she wears a berry wrap blouse on the right."></div><div class="cover-choice"><h2>Choose your collection</h2><div class="picks">'+['male','female'].map(g=>'<button type="button" class="pick" data-group="'+g+'"><span class="name">'+names[g]+'</span>'+icon('right')+'</button>').join('')+'</div></div>');
}
function occasion(){
  return shell(header(true)+'<div class="body scroll"><div class="style-cover"><div class="style-text"><p class="context">'+names[s.group]+' collection</p><h1 class="heading">Choose<br>a <em>style.</em></h1></div><div class="style-photo" aria-hidden="true"></div></div><div class="lists">'+Object.entries(titles).map(([k,v],i)=>'<button class="row" data-occasion="'+k+'"><span class="glyph">'+drawing(symbols[i])+'</span><span class="text">'+v+'</span>'+icon('right')+'</button>').join('')+'</div></div>');
}
function pieceType(name){
  if(/set|suit|tracksuit/i.test(name) && !/suit jacket/i.test(name))return 'pair';
  if(/saree|sari|dress|gown|skirt|lehenga|nighty/i.test(name))return 'dress';
  if(/trouser|jeans|pants|pajama|shorts|chinos|salwar|dhoti|legging|lungi/i.test(name))return 'trousers';
  if(/blazer|jacket|waistcoat|sherwani|achkan/i.test(name))return 'jacket';
  if(/kurta|kurti|dupatta|kaftan/i.test(name))return 'kurta';
  if(/t-shirt|polo|hoodie|jersey/i.test(name))return 'tee';
  return s.group==='female'?'blouse':'shirt';
}
function garment(){
  const items=window.collections[s.occasion][s.group];
  const tiles=items.map((item,i)=>{const shape=pieceType(item);
    const kind=shape==='trousers'?'Bottom':shape==='pair'||shape==='dress'?'One-piece or set':shape==='jacket'?'Layer':'Top';
    return '<button class="tile" data-item="'+i+'">'+drawing(shape)+'<span><strong>'+item+'</strong><br><span class="meta">'+kind+'</span></span></button>';
  }).join('');
  const detail=s.occasion==='formal'?' piece-formal':'';
  return shell(header(true)+'<div class="body scroll"><div class="piece-cover'+detail+'"><div><p class="context">'+names[s.group]+' / '+titles[s.occasion]+'</p><h1 class="heading">Pick a <em>piece.</em></h1></div></div><div class="tilegrid"><button class="tile wide" data-item="full">'+drawing('pair')+'<span><strong>Full outfit</strong><br><span class="meta">Top and bottom together</span></span>'+icon('right')+'</button>'+tiles+'</div></div>');
}
function chooseItem(id){
  s.garment=id==='full'?'Full outfit':window.collections[s.occasion][s.group][Number(id)];
  s.mode=id==='full'?'pair':/trousers/i.test(s.garment)?'bottom':'shirt';
  s.look=0;s.lens='rear';
  const inSample = s.occasion==='formal' && (id==='full'||/^(Formal shirt|Office shirt|Formal trousers|Tailored trousers)$/.test(s.garment));
  show(inSample?'camera':'empty');
}
function empty(){
  return shell(header(true)+'<div class="empty"><p class="context">'+names[s.group]+' / '+titles[s.occasion]+'</p><h1>No '+s.garment.toLowerCase()+' looks yet.</h1><p class="desc">This design preview includes formal shirts, trousers and paired outfits.</p><button class="primary" data-do="formal">Browse formal wear '+icon('right')+'</button></div>');
}
const frontOutline='M96 13c-12 0-19 8-19 20 0 6 1 10 4 15 2 3 4 6 3 10-1 5-9 7-18 10-12 3-17 7-20 18l-8 39-7 42c-1 6 1 9 4 9 4 0 6-4 7-10l14-45 2-14 3 28-4 25 5 53-2 27-3 34-5 13q-2 5 6 5h13q4-1 5-7l-1-12 5-36 6-28 7-43 3-9 3 9 7 43 6 28 5 36-1 12q1 6 5 7h13q8 0 6-5l-5-13-3-34-2-27 5-53-4-25 3-28 2 14 14 45q2 10 7 10 5-1 4-9l-7-42-8-39c-3-11-8-15-20-18-9-3-17-5-18-10-1-4 1-7 3-10 3-5 4-9 4-15 0-12-7-20-19-20z';
const sideOutline='M100 13c-11 0-18 7-18 19 0 6 1 9 0 13l-4 8 6 2 1 6q1 5 10 5l1 7q-12 9-14 25l-1 21-4 22q-2 13 2 28l5 23-2 40 2 45-7 11q-1 4 5 5h16q4-1 4-5l-1-14 5-43 4-44 7-31q3-18-1-35l-4-25-1-17q-1-10-10-19l-1-6q8-7 9-21 0-16-19-20z';
function pose(side){
  return '<svg class="pose" aria-label="'+(side?'Side':'Front')+' pose guide" viewBox="20 0 152 309" fill="none"><path d="'+(side?sideOutline:frontOutline)+'" stroke="currentColor" stroke-width="2.5" stroke-dasharray="4.8 5.1" stroke-linecap="round" stroke-linejoin="round"/>'+(side?'<path d="m98 87-3 37-5 39q0 6 4 6l6-8 8-43" stroke="currentColor" stroke-width="2" stroke-dasharray="4 5" stroke-linecap="round"/>':'')+'</svg>';
}
function camera(){
  return shell(header(true,'<button class="circle flip" data-do="flip" aria-label="Switch front or rear camera">'+icon('flip')+'</button>')+'<div class="capture-title"><p class="context">'+s.garment+' · Guided capture</p><h1 id="pose-title">Front pose</h1></div><div class="viewer"><span class="viewinfo">'+(s.lens==='rear'?'Rear':'Front')+' camera · Preview</span><span class="corner tl"></span><span class="corner br"></span>'+pose(false)+'</div><div class="foot" aria-live="polite"><p class="capture-help">Face the camera. Start captures front and side views.</p><button class="primary full" data-do="start">'+icon('camera')+' Start</button></div>');
}
function captureSequence(){
  const box=app.querySelector('.viewer'),foot=app.querySelector('.foot'),heading=app.querySelector('#pose-title');
  app.querySelector('.flip').disabled=true;
  box.insertAdjacentHTML('beforeend','<div class="count" aria-live="polite">3</div>');
  function status(text,state,ok=false){foot.innerHTML='<p class="capture-help">'+text+'</p><div class="capture-status '+(ok?'ok':'')+'">'+state+'</div>';}
  function ready(){box.classList.add('aligned');}
  status('Look straight ahead and keep your feet in view.','Hold still');
  later(()=>{box.querySelector('.count').textContent='2';},1000);
  later(()=>{box.querySelector('.count').textContent='1';ready();status('Hold that pose.','✓ Front pose aligned',true);},2000);
  later(()=>{box.querySelector('.count').remove();status('Turn 90° so one shoulder faces the camera.','✓ Front photo captured',true);heading.textContent='Turn to the side';box.classList.remove('aligned');box.querySelector('.pose').outerHTML=pose(true);},3050);
  later(()=>{heading.textContent='Side pose';status('Stand inside the side outline.','Waiting for side pose');},4650);
  later(()=>{ready();status('Stay still for the second photo.','✓ Side pose aligned',true);},6200);
  later(()=>status('Both views are ready.','✓ Side photo captured',true),7150);
  later(()=>show('analysis'),7900);
}
function analysis(){
  const poster=s.group==='male'?'assets/male-pair-1.webp':'assets/film-poster.webp';
  const film=s.group==='male'?'assets/menswear-film.mp4':'assets/fitting-film.mp4';
  return '<div class="film"><div class="film-brand">'+brand+'</div><div class="film-frame"><video muted playsinline loop poster="'+poster+'" src="'+film+'"></video><img class="poster" src="'+poster+'" alt=""></div><div class="film-copy" role="status"><div class="thread-motion" aria-hidden="true"></div><h1>Finding your <em>looks.</em></h1><p>Matching your selection to the collection.</p></div></div>';
}
function display(){
  return shell(header(false)+'<div class="silk-window" aria-hidden="true"></div><div class="decision"><h1 class="heading">Show your looks<br><em>on this screen?</em></h1><p class="desc">Choose where to see your fitting photos.</p><div class="actions"><button class="primary" data-do="yes">Yes, show my looks '+icon('right')+'</button><button class="secondary" data-do="no">No, show QR only '+icon('right')+'</button></div></div>');
}
function onNetwork(){return /^https?:$/.test(location.protocol) && !['localhost','127.0.0.1','[::1]','0.0.0.0'].includes(location.hostname);}
function shareValue(){
  if(!onNetwork()){
    const list=s.mode==='shirt'?'Ice blue, white, navy check, rose, blue stripe, sage, charcoal, lavender, ivory, petrol':looks().join(', ');
    return 'FV / '+sampleItem()+' / '+list;
  }
  const url=new URL(location.pathname,location.origin);
  url.searchParams.set('sample',s.group+'-'+s.mode);
  return url.href;
}
function qr(){
  const qr=new window.FittingQR(0,0);
  qr.addData(shareValue());qr.make();
  const size=qr.getModuleCount(),pad=4;
  const path=[];
  for(let r=0;r<size;r++)for(let c=0;c<size;c++)if(qr.isDark(r,c))path.push('M'+(c+pad)+' '+(r+pad)+'h1v1h-1z');
  return '<svg class="qr" style="--qr-side:'+((size+2*pad)*2)+'px" role="img" aria-label="Scan the shortlist QR code" viewBox="0 0 '+(size+2*pad)+' '+(size+2*pad)+'"><rect width="100%" height="100%" fill="white"/><path fill="#142237" d="'+path.join('')+'"/></svg>';
}
function privateView(){
  return shell(header(false)+'<div class="handoff"><h1 class="heading">Your looks,<br><em>on your phone.</em></h1>'+qr()+'<p>Scan to take your shortlist with you.</p></div><button class="new" data-do="new">Finish session</button>');
}
function fittingLabel(){
  const shirt=s.mode==='shirt', pair=s.mode==='pair';
  const tag=(s.group==='male'?'M':'W')+(shirt?'S':pair?'P':'T')+'-'+String(101+s.look);
  const size=s.group==='male'?(shirt?'M':pair?'M / W32':'W32'):(shirt?'S':pair?'S / W28':'W28');
  return '<p class="fitlabel">Sample size '+size+' <span aria-hidden="true">/</span> Tag '+tag+'</p>';
}
function results(){
  const n=looks().length;
  const sharing=s.companion?'':'<div class="sharebar">'+qr()+'<div><b>Take your looks with you</b><p>Scan with your phone.</p></div></div>';
  return shell(header(false,s.companion?'<span class="trail">Phone preview</span>':'<button class="new" data-do="new">Finish session</button>')+'<div class="body"><div class="resulthead"><h1>Your <em>looks.</em></h1><span class="position" aria-live="polite">Look '+(s.look+1)+' of '+n+'</span></div><div class="lookpic '+s.mode+'"><img src="'+photo()+'" alt="Sample shopper wearing '+looks()[s.look]+'"><span class="sample">Sample fitting</span></div><div class="lookinfo"><div><p class="context">'+sampleItem()+'</p><h2>'+looks()[s.look]+'</h2>'+fittingLabel()+'</div><div class="arrows"><button class="circle" data-do="prev" aria-label="Previous look" '+(!s.look?'disabled':'')+'>'+icon('left')+'</button><button class="circle" data-do="next" aria-label="Next look" '+(s.look===n-1?'disabled':'')+'>'+icon('right')+'</button></div></div></div>'+sharing);
}
function step(delta){
  const next=Math.max(0,Math.min(looks().length-1,s.look+delta));
  if(next===s.look)return;
  s.look=next;
  app.innerHTML=results();
  const b=app.querySelector('[data-do="'+(delta<0?'prev':'next')+'"]:not(:disabled)');
  if(b && lastKeyboard)b.focus();
}
let lastKeyboard=false;
app.addEventListener('keydown',e=>{lastKeyboard=true;if(s.page==='results'&&['ArrowLeft','ArrowRight'].includes(e.key)){e.preventDefault();step(e.key==='ArrowLeft'?-1:1);}});
let origin=null;
app.addEventListener('pointerdown',e=>{lastKeyboard=false;if(e.target.closest('.lookpic')){origin={x:e.clientX,y:e.clientY};e.target.setPointerCapture(e.pointerId);}});
app.addEventListener('pointercancel',()=>origin=null);
app.addEventListener('pointerup',e=>{if(!origin)return;const dx=e.clientX-origin.x,dy=e.clientY-origin.y;origin=null;if(Math.abs(dx)>35&&Math.abs(dx)>Math.abs(dy))step(dx<0?1:-1);});
app.addEventListener('click',e=>{
  const b=e.target.closest('button');if(!b||b.disabled)return;
  if(b.dataset.group){s.group=b.dataset.group;show('occasion');return;}
  if(b.dataset.occasion){s.occasion=b.dataset.occasion;show('garment');return;}
  if(b.dataset.item!==undefined){chooseItem(b.dataset.item);return;}
  switch(b.dataset.do){
    case 'back':show(backMap[s.page]||'home');break;
    case 'formal':s.occasion='formal';show('garment');break;
    case 'start':captureSequence();break;
    case 'flip':s.lens=s.lens==='rear'?'front':'rear';show('camera');break;
    case 'yes':show('results');break;
    case 'no':show('private');break;
    case 'prev':step(-1);break;
    case 'next':step(1);break;
    case 'new':Object.assign(s,{look:0,lens:'rear',companion:false,garment:'',mode:'shirt'});show('home');break;
  }
});
const route=new URLSearchParams(location.search).get('sample')||'';
const match=/^(male|female)-(shirt|bottom|pair)$/.exec(route);
if(match){s.group=match[1];s.mode=match[2];s.companion=true;show('results');}else{show('home');}

