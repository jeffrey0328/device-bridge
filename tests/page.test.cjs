const fs=require('node:fs'),vm=require('node:vm'),path=require('node:path'),assert=require('node:assert/strict'),test=require('node:test')
const source=fs.readFileSync(path.join(__dirname,'../Edge/page.js'),'utf8')
const url='https://example.test/work'
test('inspection filters private controls, checks the URL and rejects every old write',()=>{
 const visible={id:'q',innerText:'Go',localName:'input',disabled:true,offsetWidth:100,offsetHeight:24,
  getClientRects:()=>[{}],getBoundingClientRect:()=>({x:1,y:2}),getAttribute:()=>null,closest:()=>false}
 const elements=[visible,{...visible,closest:s=>s.includes('password')}]
 const task=vm.runInNewContext(source+'\nwebTask',{location:new URL(url),document:{title:'test',querySelectorAll:()=>elements},getComputedStyle:()=>({visibility:'visible'})})
 const read=task('web_inspect',{url})
 assert.equal(read.count,1)
 assert.equal(read.controls[0].id,'q')
 assert.ok(read.controls[0].disabled)
 assert.match(task('web_inspect',{url:url+'2'}).error,/Address/)
 for(const action of ['web_fill','web_click','web_scroll'])assert.match(task(action,{url}).error,/Read-only/)
})
