function webTask(method,a){
 try{
  if(method!=='web_inspect')throw Error('Read-only inspection only')
  if(location.origin+location.pathname!==a.url)throw Error('Address changed')
  if(a.guard&&document.querySelectorAll(a.guard).length!==1)throw Error('Page state changed')
  const visible=e=>e.getClientRects().length&&getComputedStyle(e).visibility!=='hidden'&&!e.closest('[hidden],[inert],[aria-hidden=true]')
  const safe=e=>!e.closest('input[type=password],input[type=file],[autocomplete*="password"],[autocomplete=one-time-code],[autocomplete^=cc-]')
  const clean=t=>(t||'').replace(/\s+/g,' ').trim().slice(0,140)
  const label=e=>clean(e.getAttribute('aria-label')||e.innerText||e.getAttribute('placeholder')||e.getAttribute('title')||e.getAttribute('alt'))
  const nodes=Array.from(document.querySelectorAll(a.selector||'a,button,input,textarea,select,[role],[contenteditable=true],h1,h2,h3')).filter(e=>visible(e)&&safe(e)&&(!a.name||label(e)===a.name))
  const list=nodes.slice(Math.max(0,a.index||0)).slice(0,Math.max(1,Math.min(120,a.limit||40)))
  return {title:document.title,count:nodes.length,controls:list.map(e=>({tag:e.localName,id:e.id,cls:clean(e.getAttribute('class')),role:e.getAttribute('role'),name:label(e),disabled:!!e.disabled,rect:[e.getBoundingClientRect().x,e.getBoundingClientRect().y,e.offsetWidth,e.offsetHeight].map(Math.round)})),text:a.chars>0?(a.selector?list.map(e=>e.innerText).join('\n'):document.body.innerText).slice(0,Math.min(a.chars,15000)):undefined}
 }catch(e){return {error:e.message}}
}
