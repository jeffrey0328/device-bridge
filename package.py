"""Build the redistributable Windows x64 ZIP and binary MCPB. No personal config included."""
from pathlib import Path
from zipfile import ZipFile, ZIP_DEFLATED, ZIP_STORED
import json, hashlib, subprocess, tempfile, time
root=Path(__file__).resolve().parent
dist=root/'dist'
binary=dist/'runtime/WindowsVision.exe'
plugin=root
ver=json.loads((plugin/'.codex-plugin/plugin.json').read_text('utf-8-sig'))['version']
portable_manifest=json.loads((plugin/'plugin.json').read_text('utf-8-sig'))
claude_manifest=json.loads((plugin/'.claude-plugin/plugin.json').read_text('utf-8-sig'))
assert portable_manifest['version']==claude_manifest['version']==ver
assert portable_manifest['name']==claude_manifest['name']=='device-bridge'
name='device-bridge-'+ver+'-win-x64'
manifest={
 'manifest_version':'0.3','name':'device-bridge','display_name':'Device Bridge',
 'version':ver,'description':'Operate web pages and desktop programs without taking the pointer, keyboard or foreground. Interchangeable drivers.',
 'author':{'name':'Device Bridge local project'},
 'server':{'type':'binary','entry_point':'server/WindowsVision.exe','mcp_config':{'command':'${__dirname}/server/WindowsVision.exe','args':[]}},
 'compatibility':{'platforms':['win32']}
}
outputs=[dist/(name+'.zip'),dist/(name+'.mcpb')]
def companion(z,folder=''):
 z.write(root/'portable/INSTALL.md',folder+'INSTALL.md')
 for name in ('control','drivers','tests'):
  for file in (root/name).rglob('*'):
   rel=file.relative_to(root)
   if file.is_file() and not {'__pycache__','bin','obj'} & set(rel.parts):z.write(file,folder+rel.as_posix())
 for name in ('edge-background','windows-background'):
  for file in (plugin/'skills'/name).rglob('*'):
   if file.is_file() and file.suffix in ('.md','.yaml','.txt'):
    z.write(file,folder+file.relative_to(plugin).as_posix())
 z.write(plugin/'scripts/record_window.py',folder+'scripts/record_window.py')
with ZipFile(outputs[0],'w',ZIP_DEFLATED) as z:
 z.write(binary,'WindowsVision.exe',compress_type=ZIP_STORED)
 z.write(plugin/'plugin.json','plugin.json')
 z.write(plugin/'.claude-plugin/plugin.json','.claude-plugin/plugin.json')
 portable_mcp=json.loads((plugin/'mcp.json').read_text('utf-8-sig'))
 portable_mcp['mcpServers']['device-bridge']['command']='./WindowsVision.exe'
 z.writestr('mcp.json',json.dumps(portable_mcp,indent=2))
 claude_mcp=json.loads((plugin/'.mcp.json').read_text('utf-8-sig'))
 claude_mcp['mcpServers']['device-bridge']['command']='${CLAUDE_PLUGIN_ROOT}/WindowsVision.exe'
 z.writestr('.mcp.json',json.dumps(claude_mcp,indent=2))
 companion(z)
with ZipFile(outputs[1],'w',ZIP_DEFLATED) as z:
 z.writestr("manifest.json",json.dumps(manifest,indent=2))
 z.write(binary,'server/WindowsVision.exe',compress_type=ZIP_STORED)
 companion(z,'server/')
for archive in outputs:
 with tempfile.TemporaryDirectory(prefix='vision test ') as d,ZipFile(archive) as z:
  assert z.testzip() is None
  z.extractall(d)
  exe=Path(d)/'WindowsVision.exe'
  if archive.suffix=='.zip':
   assert json.loads(z.read('plugin.json'))['version']==ver
   cfg=json.loads(z.read('mcp.json'))['mcpServers']['device-bridge']
   assert (Path(d)/cfg['command']).resolve()==exe.resolve()
   cfg=json.loads(z.read('.mcp.json'))['mcpServers']['device-bridge']
   assert Path(cfg['command'].replace('${CLAUDE_PLUGIN_ROOT}',d)).resolve()==exe.resolve()
  if archive.suffix=='.mcpb':
   m=json.loads(z.read('manifest.json'))
   exe=Path(d)/m['server']['entry_point']
   assert str(exe.resolve())==str(Path(m['server']['mcp_config']['command'].replace('${__dirname}',d)).resolve())
  req='{"jsonrpc":"2.0","id":1,"method":"initialize","params":{"protocolVersion":"2025-11-25"}}\n{"jsonrpc":"2.0","method":"notifications/initialized"}\n{"jsonrpc":"2.0","id":2,"method":"tools/list"}\n'
  a,b=map(json.loads,subprocess.check_output([exe],input=req.encode(),timeout=15).splitlines())
  assert a['result']['serverInfo']['name']=='device-bridge'
  assert a['result']['serverInfo']['version']==ver and len(b['result']['tools'])==26
  assert (exe.parent/'control/host.py').is_file() and len(list((exe.parent/'drivers').glob('*/driver.json')))>=3
  import re
  skills=('server/' if archive.suffix=='.mcpb' else '')+'skills/'
  reference=(exe.parent/'INSTALL.md').read_text('utf-8-sig')
  named=set(re.findall(r'`((?:web|app|control)_[a-z_]+)`',reference))
  actual={t['name'] for t in b['result']['tools']}
  assert actual==named,(actual-named,named-actual)
  for folder in ('edge-background','windows-background'):
   docs=z.read(skills+folder+'/SKILL.md').decode('utf-8-sig')
   assert not any(tool in docs for tool in actual)
   assert 'Takeover' in docs and 'Verification' in docs
   assert 'display_name:' in z.read(skills+folder+'/agents/openai.yaml').decode('utf-8-sig')
  for attempt in range(20):
   try:
    exe.unlink()
    break
   except PermissionError:
    time.sleep(0.25)
  print(archive.name,'verified',archive.stat().st_size)
(dist/'SHA256SUMS.txt').write_text(''.join(hashlib.sha256(p.read_bytes()).hexdigest()+'  '+p.name+'\n' for p in outputs))
