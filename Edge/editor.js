// Optional read-only CodeMirror 5 verification. Never send the full buffer.
async function editorTask(method,a){
 try{
  if(method!=='web_editor_read')throw Error('Read-only inspection only')
  const unique=selector=>{
   if(typeof selector!=='string'||!selector.trim())throw Error('Missing selector')
   const nodes=document.querySelectorAll(selector)
   if(nodes.length!==1)throw Error('Expected one match: '+selector.slice(0,75))
   return nodes[0]
  }
  const current=()=>{
   if(location.origin+location.pathname!==a.url)throw Error('Address changed')
   if(a.guard)unique(a.guard)
   const el=unique(a.editor),cm=el.CodeMirror
   if(!el.getClientRects().length||!cm||typeof cm.getValue!=='function'||cm.getWrapperElement()!==el)
    throw Error('Expected a visible CodeMirror 5 editor')
   return cm
  }
  const cm=current(),text=cm.getValue('\n'),prefix=a.prefix||''
  const sha=async s=>Array.from(new Uint8Array(await crypto.subtle.digest('SHA-256',new TextEncoder().encode(s)))).map(x=>x.toString(16).padStart(2,'0')).join('')
  const startsWithPrefix=prefix.length>0&&text.startsWith(prefix)
  const hash=await sha(text)
  const remainderHash=startsWithPrefix?await sha(text.slice(prefix.length)):hash
  if(current()!==cm||cm.getValue('\n')!==text)throw Error('Editor changed during operation')
  return {length:text.length,hash,head:text.slice(0,Math.min(2000,Math.max(0,a.chars??250))),
          matches:a.needle?text.split(a.needle).length-1:undefined,startsWithPrefix,remainderHash}
 }catch(e){return {error:e.message}}
}
