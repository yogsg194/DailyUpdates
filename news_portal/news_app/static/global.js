'use strict';
const $ = selector => document.querySelector(selector);
const all = selector => [...document.querySelectorAll(selector)];
const on = (selector,event,fn) => $(selector)?.addEventListener(event,fn);
const reduced = matchMedia('(prefers-reduced-motion: reduce)');
const root = document.documentElement;
function themeIcon(){
  $('#theme').textContent = root.dataset.theme==='dark'?'☀':'☾';
}
themeIcon();
on('#theme','click',()=>{
  root.dataset.theme=root.dataset.theme==='dark'?'light':'dark';
  themeIcon();
  try{localStorage.theme=root.dataset.theme}catch{}
});
document.addEventListener('click',e=>{
  all('details[open]').forEach(d=>{if(!d.contains(e.target))d.open=false});
});
document.addEventListener('keydown',e=>{
  if(e.key==='Escape')all('details').forEach(d=>d.open=false);
});
all('img:not(#cover):not(.news-art)').forEach(img=>{
  function fallback(){img.onerror=null;img.src='/static/cover.svg'}
  img.onerror=fallback;
  if(img.complete&&!img.naturalWidth)fallback();
});
if('IntersectionObserver' in window){
  // The sticky navigation still offers Ask AI while the grid is in view.
  const newsGrid=$('.news-grid'), launcher=$('.launch');
  if(newsGrid && launcher){
    new IntersectionObserver(([entry])=>{
      launcher.hidden=entry.isIntersecting;
    }).observe(newsGrid);
  }
  const observer=new IntersectionObserver(entries=>entries.forEach(entry=>{
    if(entry.isIntersecting){
      entry.target.classList.add('reveal');
      observer.unobserve(entry.target);
    }
  }));
  all('.grid article,.topics a').forEach((el,i)=>{
    el.style.animationDelay=(i%3)*65+'ms';
    observer.observe(el);
  });
}
const slides=all('.hero');
let position=0;
function slide(n){
  position=(position+n+slides.length)%slides.length;
  slides.forEach((el,i)=>el.hidden=i!==position);
  $('#position').value=(position+1)+' / '+slides.length;
}
if(slides.length){
  slide(0);
  const ribbon=$('.ticker section');
  ribbon.style.setProperty('--duration',Math.max(22,ribbon.offsetWidth/65)+'s');
}
all('[data-step]').forEach(b=>b.onclick=()=>slide(Number(b.dataset.step)));
on('#pause','click',e=>{
  e.target.textContent=$('.ticker').classList.toggle('paused')?'Play':'Pause';
});
if(reduced.matches&&$('#pause'))$('#pause').hidden=true;
on('#show','click',e=>{
  const field=$('#id_password');
  field.type=field.type==='password'?'text':'password';
  e.target.textContent=field.type==='password'?'Show password':'Hide password';
});
on('#id_password','input',e=>{
  if($('meter'))$('meter').value=[/.{8}/,/\d/,/[A-Z]/,/[^a-zA-Z0-9]/].filter(r=>r.test(e.target.value)).length;
});
all('.once').forEach(form=>form.onsubmit=()=>{
  const submit=form.querySelector('.primary');
  submit.disabled=true;
  submit.textContent='Working…';
});
window.addEventListener('pageshow',e=>{if(e.persisted)location.reload()});
on('#locate','click',e=>{
  const failure=()=>e.target.textContent='Location unavailable. Search by city.';
  if(!navigator.geolocation)return failure();
  navigator.geolocation.getCurrentPosition(({coords})=>{
    location.search='city='+coords.latitude.toFixed(2)+','+coords.longitude.toFixed(2);
  },failure,{timeout:8000});
});
let coverURL;
on('#id_image','change',e=>{
  const file=e.target.files[0];
  const img=$('#cover');
  URL.revokeObjectURL(coverURL);
  img.hidden=!file;
  if(file)img.src=coverURL=URL.createObjectURL(file);
});
on('#remove','click',()=>{
  $('#id_image').value='';
  $('#id_image').dispatchEvent(new Event('change'));
});
function count(){
  const text=$('#id_content').value;
  $('#count').textContent=(text.match(/\S+/g)||[]).length+' words · '+text.length+' characters';
  $('#draft').textContent=$('#id_title').value+'\n\n'+text;
}
if($('#count')){
  count();
  on('#id_content','input',count);
  on('#id_title','input',count);
  on('#preview','click',()=>{$('#draft').hidden=!$('#draft').hidden;$('#draft').scrollIntoView()});
}
async function copy(button,text){
  try{await navigator.clipboard.writeText(text);button.textContent='Copied ✓'}
  catch{window.prompt('Copy this text',text)}
}
on('#copy','click',e=>copy(e.target,location.href));
on('#share','click',e=>navigator.share?navigator.share({url:location.href}).catch(()=>{}):copy(e.target,location.href));
if($('progress'))window.addEventListener('scroll',()=>{
  $('progress').value=scrollY/Math.max(1,document.body.scrollHeight-innerHeight);
},{passive:true});

const chat=$('#chat'),log=$('#log'),input=$('#ask textarea');
let story='',reset=true,busy=false;
function openChat(){
  if(!chat.open)chat.showModal();
  input.focus();
}
all('[data-chat]').forEach(button=>button.onclick=()=>{openChat()});
all('[data-close]').forEach(button=>button.onclick=()=>{
  chat.classList.add('closing');
  setTimeout(()=>{chat.close();chat.classList.remove('closing')},reduced.matches?0:180);
});
on('#clear','click',()=>{
  log.textContent='Ask about the news.';
  story=input.value='';
  reset=true;
});
function add(parent,tag,text,style=''){
  const el=document.createElement(tag);
  el.textContent=text;
  el.className=style;
  parent.append(el);
  return el;
}
function bottom(){log.scrollTop=log.scrollHeight}
async function api(path,data){
  const r=await fetch('/api/ai/'+path,data?{
    method:'POST',headers:{'Content-Type':'application/json','X-CSRFToken':$('#ask input').value},
    body:JSON.stringify(data)
  }:{});
  if(r.status===404&&!data)return null;
  return r.json();
}
async function ask(mode,message='',id='',refresh=false){
  if(busy)return;
  const brief=mode==='briefing';
  const target=brief?$('#digest'):log;
  if(brief)target.replaceChildren();
  else{
    openChat();
    add(log,'p',message||'Summarize this story','mine');
    input.value='';
  }
  const controls=all('#ask button,.brief select,#brief,[data-id],[data-ask],#simple,#clear');
  busy=true;
  controls.forEach(b=>b.disabled=true);
  const box=add(target,'div','✦ Reading headlines…','bubble busy');
  bottom();
  const language=$(brief?'.brief select':'#ask select').value;
  try{
    const data={language,message,id,reset};
    let result=brief&&!refresh?await api('briefing/?language='+language):null;
    if(!result)result=await api(brief?'briefing/refresh/':mode+'/',data);
    if(result.error){box.textContent=result.error;return}
    if(brief)$('#brief').textContent='Refresh briefing';
    else reset=mode!=='chat';
    box.textContent='';
    const basis='AI adaptation of RSS excerpts only';
    const licenses=new Map(result.sources.map(source=>[source.license_url,source.license]));
    for(const [url,label] of licenses)add(box,'a',basis+' ('+label+')').href=url;
    add(box,'small','AI · Based on limited excerpts · '+new Date(result.updated*1000).toLocaleString());
    for(const source of result.sources){
      const a=add(box,'a',[source.publisher,source.date,source.title].filter(Boolean).join(' · ')+' ↗');
      a.href=source.url;
      a.target='_blank';
      a.rel='noopener noreferrer';
    }
    add(box,'p',result.answer);
    const button=add(box,'button','Copy summary');
    button.onclick=()=>copy(button,[result.answer,basis,...result.sources.map(s=>s.publisher+' '+s.title+' '+s.url+' '+s.license+' '+s.license_url)].join('\n'));
    if(mode==='summarize'){
      add(box,'button','Explain simply').onclick=()=>{story=id;ask('chat','Explain this story simply',id)};
    }
  }catch{box.textContent='Unable to connect. Please try later.'}
  finally{
    controls.forEach(b=>b.disabled=false);
    busy=false;
    box.classList.remove('busy');
    bottom();
  }
}
all('[data-id]').forEach(b=>b.onclick=()=>{story=b.dataset.id;ask('summarize','',story)});
all('[data-ask]').forEach(b=>b.onclick=()=>{story='';reset=true;ask('chat',b.textContent)});
on('#simple','click',()=>ask('chat','Explain in simple words',story));
on('#brief','click',e=>ask('briefing','','',e.target.textContent.includes('Refresh')));
on('.brief select','change',()=>{$('#brief').textContent='Get briefing';$('#digest').replaceChildren()});
on('#ask','submit',e=>{
  e.preventDefault();
  if(input.value.trim())ask('chat',input.value.trim(),story);
});
input.onkeydown=e=>{
  if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();$('#ask').requestSubmit()}
};

function recoverArt(img){
  if(!img.matches('img.news-art'))return;
  const container=img.closest('[data-visual]');
  container?.querySelector('.photo-credit')?.remove();
  const card=img.closest('.story,.rank');
  card?.classList.add('text-only');
  (img.closest('figure')||img).remove();
}
document.addEventListener('error',event=>{
  if(event.target instanceof HTMLImageElement)recoverArt(event.target);
},true);
all('img.news-art').forEach(img=>{
  if(img.complete&&!img.naturalWidth)recoverArt(img);
});
