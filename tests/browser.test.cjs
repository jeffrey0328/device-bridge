const test=require('node:test')
const assert=require('node:assert/strict')
const vm=require('node:vm'),fs=require('node:fs'),path=require('node:path')
const {webcrypto,createHash}=require('node:crypto')
const file=name=>fs.readFileSync(path.join(__dirname,'..','Edge',name+'.js'),'utf8')
const url='https://example.com/demo'
for(const browser of ['edge','chrome']){
 test(browser+' routes by host and tab without changing focus',async()=>{
  let native,execution
  const event={addListener(){}}
  const tab={id:42,url:url+'?key=omitted',active:false}
  const chrome={
   runtime:{connectNative(n){native=n;return {onMessage:event,onDisconnect:event}},onStartup:event,onInstalled:event},
   alarms:{onAlarm:event},action:{onClicked:event},
   tabs:{query:async()=>[tab,{...tab,incognito:true},{...tab,url:url+'2'}],get:async()=>tab},
   scripting:{executeScript:async opts=>{execution=opts;return [{result:{count:1}}]}}
  }
  const context={navigator:{userAgent:'Chrome/144.0'+(browser==='edge'?' Edg/144.0':'')},chrome,URL,importScripts(){},webTask(){},editorTask(){}}
  vm.runInNewContext(file('worker'),context)
  assert.equal(native,'org.windowsvision.'+browser)
  const req={browser,tab:42,url}
  const list=await context.run('web_tabs',req)
  assert.equal(list.length,1)
  assert.equal(list[0].url,url)
  assert.equal(list[0].active,false)
  await assert.rejects(context.run('web_tabs',{...req,browser:browser==='edge'?'chrome':'edge'}),/Wrong browser/)
  await context.run('web_inspect',req)
  assert.equal(execution.target.tabId,42)
  assert.equal(execution.world,'ISOLATED')
  await context.run('web_editor_read',req)
  assert.equal(execution.world,'MAIN')
  for(const action of ['web_click','web_fill','web_scroll','web_editor_insert','web_reload'])
    await assert.rejects(context.run(action,req),/read-only/)
  tab.pendingUrl=url+'2'
  await assert.rejects(context.run('web_inspect',req),/unavailable/)
  await assert.rejects(context.run('web_tabs',{browser,url:'chrome://extensions/'}),/http/)
 })
}
function fixture(){
 let value='old\n中文',reload=0,clicks=0
 const el={getClientRects:()=>[{}],closest:()=>null,click:()=>clicks++}
 el.CodeMirror={getValue:()=>value,getWrapperElement:()=>el,getOption:()=>false,posFromIndex:i=>i,
  replaceRange:(s,i,j)=>{value=value.slice(0,i)+s+value.slice(j)}}
 const ctx={crypto:webcrypto,TextEncoder,location:{...{origin:'https://example.com',pathname:'/demo'},reload:()=>reload++},
  document:{querySelectorAll:s=>s==='.missing'?[]:[el]},getComputedStyle:()=>({visibility:'visible'})}
 vm.runInNewContext(file('editor'),ctx)
 return {call:(name,a={})=>ctx.editorTask('web_'+name,{editor:'.editor',guard:'.ok',url,...a}),state:()=>({value,reload,clicks})}
}
test('editor verifies a prefix and rejects edits, clicks and reload',async()=>{
 const {call,state}=fixture(),old=state().value
 const {hash}=await call('editor_read')
 assert.equal(hash,createHash('sha256').update(old).digest('hex'))
 const input={text:'new\n',needle:'new',index:0,expectedHash:hash}
  const read=await call('editor_read',{prefix:'old\n',needle:'中文'})
  assert.equal(read.remainderHash,createHash('sha256').update('中文').digest('hex'))
  assert.equal(read.hash,hash)
 assert.equal(read.matches,1)
  assert.match((await call('editor_read',{guard:'.missing'})).error,/one match/)
  for(const action of ['editor_insert','click','reload'])
    assert.match((await call(action,input)).error,/Read-only/)
  assert.deepEqual(state(),{value:old,clicks:0,reload:0})
})
