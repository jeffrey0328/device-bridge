"""Record a single explicitly authorized desktop rectangle via Windows Vision MCP."""
import argparse, base64, io, json, subprocess, time
from pathlib import Path

def activity(path,pid,hwnd,now):
 if path is None:return True
 try:
  fields=path.read_text(encoding="utf-8-sig").split()
  return (len(fields)==4 and fields[:2]==[str(pid),str(hwnd)] and fields[2] in ("flight","operation")
          and 0<=now-float(fields[3])<1.0)
 except (OSError,ValueError):return False

def main():
 p=argparse.ArgumentParser(description=__doc__)
 p.add_argument('process',help='Executable name without .exe')
 for name in ['pid','hwnd','x','y','width','height','seconds']:
  p.add_argument(name,type=int)
 p.add_argument('--graphics-capture',dest='render',action='store_false',help='Use Windows Graphics Capture with its system capture indicator instead of application rendering')
 p.add_argument('--fps',type=int,choices=range(1,11),default=8)
 p.add_argument('--activity',type=Path,help='Authorized local file with pid hwnd flight|operation unix_time. Stop on stale or inactive signal.')
 p.add_argument('output' ,type=Path,help='New local .mp4 outside the plugin')
 a=p.parse_args()
 root=Path(__file__).resolve().parent.parent
 dest=a.output.resolve()
 if (dest.is_relative_to(root) or str(dest).startswith('\\\\') or dest.exists() or dest.suffix.lower()!='.mp4'
     or not 1<=a.seconds<=3600 or min(a.width,a.height)<2 or a.width%2 or a.height%2):
  p.error('Use a new local MP4 outside the plugin, even dimensions, and 1..3600 seconds')
 if a.activity and (not a.activity.is_absolute() or str(a.activity).startswith(chr(92)*2) or a.activity.resolve()!=a.activity or not a.activity.is_file()):
  p.error('Use an exact local activity file')
 if not activity(a.activity,a.pid,a.hwnd,time.time()):p.error('No current operation for this exact window')
 from PIL import Image
 import imageio_ffmpeg
  server=next((f for f in [root/'bin/WindowsVision.exe',root/'WindowsVision.exe',root/'dist/runtime/WindowsVision.exe'] if f.exists()),None)
 if not server:raise RuntimeError('No local Windows Vision server')
 args={k:v for k,v in vars(a).items() if k not in ('seconds','output','activity','fps')}
 cmd=[imageio_ffmpeg.get_ffmpeg_exe(),'-nostdin','-n','-loglevel','error','-f','rawvideo','-pix_fmt','rgb24','-s',f'{a.width}x{a.height}','-r',str(a.fps),'-i','pipe:0','-an','-c:v','libx264','-preset','veryfast','-pix_fmt','yuv420p','-movflags','+faststart',str(dest)]
 mcp=subprocess.Popen([server],stdin=subprocess.PIPE,stdout=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
 def rpc(method,params,id=None):
  msg=dict(jsonrpc='2.0',method=method,params=params)
  if id is not None:msg['id']=id
  mcp.stdin.write((json.dumps(msg)+'\n').encode());mcp.stdin.flush()
  if id is not None:return json.loads(mcp.stdout.readline())['result']
 encoder=None
 try:
  rpc('initialize',dict(protocolVersion='2025-11-25',capabilities={},clientInfo=dict(name='window-record',version='1')),1)
  rpc('notifications/initialized',{})
  frames=0
  start=None
  expires=0
  last=0
  def request(name,data):
   r=rpc('tools/call',dict(name=name,arguments=data),2)
   if r.get('isError'):raise RuntimeError(r['content'][0]['text'])
   return r['content']
  deadline=time.monotonic()+a.seconds
  while time.monotonic()<deadline and activity(a.activity,a.pid,a.hwnd,time.time()):
   if time.monotonic()>=expires:
    request('app_preview_start',dict(args,seconds=120,fps=a.fps))
    expires=time.monotonic()+115
    last=0
   result=request('app_preview_read',dict(width=0))
   meta=json.loads(next(v['text'] for v in result if v['type']=='text'))
   if meta['pid']!=a.pid or meta['hwnd']!=a.hwnd or meta.get('hung') or not meta.get('enabled') or meta['ageMs']>=1000:
    raise RuntimeError('Window unavailable or frame stale')
   if not meta['fresh'] or meta['frames']==last:
    time.sleep(.025)
    continue
   last=meta['frames']
   if not activity(a.activity,a.pid,a.hwnd,time.time()):break
   with Image.open(io.BytesIO(base64.b64decode(next(v['data'] for v in result if v['type']=='image')))) as img:
    if img.size!=(a.width,a.height):raise RuntimeError('Window dimensions changed')
    pixels=img.convert('RGB').tobytes()
   if start is None:
    encoder=subprocess.Popen(cmd,stdin=subprocess.PIPE,creationflags=subprocess.CREATE_NO_WINDOW)
    start=time.monotonic()
   encoder.stdin.write(pixels)
   frames+=1
   if frames==1:print('First frame received',flush=True)
   time.sleep(max(0,min(1/a.fps,start+frames/a.fps-time.monotonic())))
  request('app_preview_stop',{})
  if not frames:raise RuntimeError('No fresh frames recorded')
 finally:
  mcp.stdin.close();mcp.wait(timeout=10)
  if encoder:
   encoder.stdin.close()
   if encoder.wait(timeout=20):raise RuntimeError('Video not finalized')
 print('Saved',dest,frames,'frames')
if __name__=='__main__':main()
