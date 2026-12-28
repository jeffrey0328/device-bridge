"""Isolated configuration, discovery, and read-only stdio smoke tests."""
from pathlib import Path
import subprocess as sp, json, tempfile, sys
exe=Path(sys.argv[1] if len(sys.argv)>1 else 'dist/runtime/WindowsVision.exe').resolve()
def configure(*args, fail=False):
    r=sp.run([str(exe),'--configure',*args],capture_output=True,timeout=12)
    assert (r.returncode!=0)==fail,(args,r.stderr)
    return r.stdout
def check(command,protocol):
    def rpc(i,meth,params):
        return json.dumps(dict(id=i,jsonrpc="2.0",method=meth,params=params))+'\n'
    meta={'_meta':{'io.modelcontextprotocol/protocolVersion':protocol,'io.modelcontextprotocol/clientCapabilities':{}}} if protocol=='2026-07-28' else {}
    q=rpc(1,'server/discover',meta) if meta else rpc(1,'initialize',{'protocolVersion':protocol,'clientInfo':{'name':'test','version':'1'},'capabilities':{}})+'{"jsonrpc":"2.0","method":"notifications/initialized"}\n'
    q+=rpc(2,'tools/list',meta)+rpc(3,'tools/call',dict(**meta,name='web_detach',arguments={}))
    q+=rpc(4,'tools/call',dict(**meta,name='press_key',arguments={'key':'enter'}))
    q+=rpc(5,'server/discover',{'_meta':{'io.modelcontextprotocol/protocolVersion':'1900-01-01'}})
    proc=sp.run(command,input=q.encode(),capture_output=True,timeout=15,check=True)
    a,b,c,d,e=map(json.loads,proc.stdout.splitlines())
    if meta:assert protocol in a['result']['supportedVersions'] and b['result']['resultType']=='complete'
    else:assert protocol==a['result']['protocolVersion']
    assert len(b['result']['tools'])==26 and not c['result']['isError'] and d['result']['isError']
    assert not any(x in a['result']['instructions'].lower() for x in ('journal','freefall','skydive','deepseek','qwen','cua','playwright','extension'))
    assert not next(t for t in b['result']['tools'] if t['name']=='control_act')['annotations']['readOnlyHint']
    assert e['error']['code']==-32022
for v in ('2024-11-05','2025-03-26','2025-06-18','2025-11-25','2026-07-28'):check([exe],v)
print('Protocol smoke tests passed')
clients='cursor claude-code claude-desktop vscode copilot windsurf gemini cline cline-cli opencode opencode-v1 generic'.split()
with tempfile.TemporaryDirectory(prefix='windows vision ') as tmp:
    for client in clients:
        obj=json.loads(configure(client))
        filename=Path(tmp)/(client+'.json')
        before={'keep':{'id':99999999999999999999}}
        filename.write_text(json.dumps(before),encoding='utf-8')
        args=(client,'--file',str(filename),'--apply')
        configure(*args)
        data=filename.read_bytes()
        assert json.loads(data)==dict(before,**obj)
        assert len(list(filename.parent.glob(filename.name+'.*.bak')))==1
        configure(*args)
        assert filename.read_bytes()==data
        x=obj
        for k in (['mcp','servers'] if client=='opencode' else ['mcp'] if client=='opencode-v1' else ['servers'] if client=='vscode' else ['mcpServers']):x=x[k]
        svc=x['device-bridge']
        command=svc['command']
        if isinstance(command,str):command=[command,*svc['args']]
        check(command,'2025-11-25')
        print(client,'OK')
    f=Path(tmp)/'test.jsonc'
    f.write_bytes(b'\xef\xbb\xbf{ // kept\n"mcpServers":{ "other":{"k":true}, }, }')
    configure('cursor','--file',str(f),'--apply')
    assert b'// kept' in f.read_bytes() and b'"other":{"k":true}' in f.read_bytes()
    for src in ['{"mcpServers":{"device-bridge":{"command":"other"}}}','{','{"mcpServers":null}','{"mcpServers":{},"mcpServers":{}}']:
        f.write_text(src,encoding='utf-8')
        configure('cursor','--file',str(f),'--apply',fail=True)
        assert f.read_text(encoding='utf-8')==src
print('Merge, backup, conflict and idempotence tests passed')
