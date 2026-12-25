"""Local stdio client for testing a plugin build with a JSON array of tool calls."""
import sys, subprocess, json, pathlib
sys.stdout.reconfigure(encoding="utf-8")
root=pathlib.Path(__file__).resolve().parent
dll=pathlib.Path(sys.argv[1]) if len(sys.argv)>1 else root/'bin/WindowsVision.dll'
calls=json.loads(sys.stdin.buffer.read().decode('utf-8-sig'))
p=subprocess.Popen(['dotnet',str(dll)],stdin=subprocess.PIPE,stdout=subprocess.PIPE,encoding='utf-8')
def rpc(method,params,i=None):
    req=dict(jsonrpc='2.0',method=method,params=params)
    if i is not None:req.update(id=i)
    p.stdin.write(json.dumps(req)+'\n')
    p.stdin.flush()
    if i is None:return
    r=json.loads(p.stdout.readline())
    if 'error' in r:raise ValueError(r['error'])
    assert r['id']==i
    return r['result']
try:
    hello=rpc('initialize',dict(protocolVersion='2025-06-18',capabilities={},clientInfo=dict(name='local-test',version='1.0')),1)
    rpc('notifications/initialized',{})
    tools=rpc('tools/list',{},2)['tools']
    if not calls:print(hello, [t['name'] for t in tools])
    for i,call in enumerate(calls,3):
        name,arguments=call
        r=rpc('tools/call',dict(name=name,arguments=arguments),i)
        if r.get('isError'):print('ERROR',name,r['content'][0]['text']);sys.exit(1)
        for part in r['content']:
            if part['type']=='image':print('PNG:'+part['data'])
            else:print(name,json.dumps(json.loads(part['text']),ensure_ascii=False))
finally:
    p.stdin.close()
    p.wait(timeout=10)
