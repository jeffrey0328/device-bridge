'use strict'
importScripts('page.js','editor.js')
const browserName=/\bEdg\//.test(navigator.userAgent)||navigator.userAgentData?.brands?.some(b=>b.brand==='Microsoft Edge')?'edge':'chrome'
let port
function connect(){
 if(port)return
 const p=chrome.runtime.connectNative('org.windowsvision.'+browserName)
 port=p
 const badge=text=>chrome.action.setBadgeText({text})
 p.onDisconnect.addListener(()=>{
   const reason=chrome.runtime.lastError?.message
   if(reason)console.warn(reason)
   port=null;badge('!')
   chrome.alarms.create('reconnect',{delayInMinutes:1})
 })
 p.onMessage.addListener(async request=>{
   if(request.hello){badge('ON');return}
   const {id,method,args}=request
   let reply
   try{reply={id,result:await run(method,args)}}catch(e){reply={id,error:e.message}}
   if(p===port)p.postMessage(reply)
 })
}
chrome.alarms.onAlarm.addListener(a=>{if(a.name==='reconnect')connect()})
chrome.runtime.onStartup.addListener(connect)
chrome.runtime.onInstalled.addListener(connect)
chrome.action.onClicked.addListener(connect)
connect()

function path(url){
 const u=new URL(url)
 if(!['http:','https:'].includes(u.protocol)||u.username||u.password)throw Error('Use http(s) only')
 return u.origin+u.pathname
}
async function run(method,a){
 if((a.browser||'edge')!==browserName)throw Error('Wrong browser')
 const url=path(a.url)
 if(method==='web_tabs'){
    const all=await chrome.tabs.query({})
    return all.filter(t=>t.url&&!t.incognito&&/^https?:/.test(t.url)&&path(t.url)===url)
      .map(t=>({browser:browserName,tab:t.id,url,title:t.title?.slice(0,100),active:t.active,discarded:t.discarded}))
 }
  if(!['web_inspect','web_editor_read'].includes(method))throw Error('Unsupported method: read-only bridge')
 const tab=await chrome.tabs.get(a.tab)
 if(tab.incognito||tab.discarded||!tab.url||path(tab.url)!==url||tab.pendingUrl)throw Error('Tab unavailable or changed')
  const editor=method==='web_editor_read'
 const [entry]=await chrome.scripting.executeScript({target:{tabId:a.tab},world:editor?'MAIN':'ISOLATED',func:editor?editorTask:webTask,args:[method,{...a,url}]})
 if(!entry?.result)throw Error('No response. Read back before retrying.')
 if(entry.result.error)throw Error(entry.result.error)
 return entry.result
}
