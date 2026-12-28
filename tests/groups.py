"""Exercise the two distinct tool groups and check removed names are rejected."""
import subprocess as sp, json,sys
from pathlib import Path
def run(server,group=''):
    def req(i,m,params):
        return json.dumps(dict(jsonrpc="2.0",id=i,method=m,params=params))+'\n'
    data=req(1,'initialize',dict(protocolVersion='2025-11-25'))+req(2,'tools/list',{})
    calls=['desk'+'top_frame','web_preview_read','app_preview_read','web_preview_stop','app_preview_stop','web_detach','app_windows']
    for i,tool in enumerate(calls):
        data+=req(i+3,'tools/call',dict(name=tool,arguments={'process':'WindowsVisionNoWindowForTest'} if tool=='app_windows' else {}))
    exe=[str(server)] if server.suffix=='.exe' else ['dotnet',str(server)]
    if group:exe+=['--group',group]
    replies=list(map(json.loads,sp.check_output(exe,input=data.encode(),timeout=16).splitlines()))
    assert len(replies)==9 and replies[2]['result']['isError']
    assert 'Unknown or disabled' in replies[2]['result']['content'][0]['text']
    names={r['name'] for r in replies[1]['result']['tools']}
    for name,res in zip(calls[1:],replies[3:]):
        result=res['result']
        if name not in names:assert result['isError'] and 'Unknown or disabled' in result['content'][0]['text']
        elif name.endswith('_read'):assert result['isError'] and 'preview_start' in result['content'][0]['text']
        else:assert not result['isError'],result
    print(group or 'combined',len(names),'OK')
    return names
if __name__=='__main__':
    file=Path(sys.argv[1] if len(sys.argv)>1 else 'dist/runtime/WindowsVision.exe').resolve()
    alltools=run(file)
    web=run(file,'web')
    app=run(file,'app')
    shared={'control_'+name for name in ('drivers','open','observe','act','task','status','stop','close')}
    assert len(app)==15 and len(web)==19 and web|app==alltools and web&app==shared
    assert not any(t.startswith(('freefall_','vision_')) for t in alltools)
    for g,tools in [('web',web),('app',app)]:
        assert all(x.startswith(g+'_') for x in tools-shared)
        assert {g+'_'+s for s in ('frame','preview_start','preview_read','preview_stop')}<=tools
