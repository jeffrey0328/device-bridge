using System.Windows;
using System.Windows.Media.Imaging;
using A=System.Windows.Automation.AutomationElement;
using static Native;

partial class Program {
 static AppFeed? appFeed;
 static void EndAppFeed(){appFeed?.Dispose();appFeed=null;}
 static object StartAppFeed(){
    var target=DesktopRoot();nint handle=N("hwnd");int pid=N("pid");
    var bounds=DesktopBounds(handle);
    int x=N("x"),y=N("y"),width=N("width"),height=N("height");
    Require(x>=0&&y>=0&&width>0&&height>0&&x+(long)width<=bounds.Width&&y+(long)height<=bounds.Height&&(long)width*height<=8000000,"Invalid application region");
    var region=new Rect(bounds.X+x,bounds.Y+y,width,height);
    int seconds=Math.Clamp(N("seconds",30),1,120),fps=Math.Clamp(N("fps",5),1,10);
    bool render=!args.ContainsKey("render")||B("render");
    EndAppFeed();
    appFeed=new AppFeed(target,pid,handle,bounds,region,render,seconds,fps);
    return new{pid,hwnd=(long)handle,x,y,width,height,seconds,fps,render};
 }
 sealed class AppFeed:IDisposable {
   sealed record Sample(BitmapSource Image,int Sequence,long At);
   readonly CancellationTokenSource cancellation=new();
   readonly Task worker;
   readonly A root;
   readonly nint handle;
   readonly int pid;
   readonly Rect bounds,region;
   readonly long until;
   readonly bool render;
   volatile Sample? latest;
   int lastDelivered;
   volatile string? fault;
   void Check(){
     DesktopSession();
     Require(!cancellation.IsCancellationRequested&&Environment.TickCount64<until,"Application preview ended");
     Require(GetWindowThreadProcessId(handle,out var current)!=0&&current==pid&&IsWindowVisible(handle)&&!IsIconic(handle)&&GetAncestor(handle,2)==handle&&DesktopBounds(handle)==bounds&&A.Equals(root,A.FromHandle(handle)),"Application window changed");
   }
   public AppFeed(A root,int pid,nint handle,Rect bounds,Rect region,bool render,int seconds,int fps){
     this.root=root;this.pid=pid;this.handle=handle;this.bounds=bounds;this.region=region;this.render=render;
     until=Environment.TickCount64+seconds*1000L;
     worker=Task.Run(()=>{
       try{
         Check();
         using var graphics=render?null:new Capture(handle);
         using var app=render?new AppImage(handle):null;
         int seq=0;
         while(Environment.TickCount64<until&&!cancellation.IsCancellationRequested){
           long start=Environment.TickCount64;
           Check();
           var frame=render?app!.Read(region):graphics!.ReadOptional(region,150);
           Check();
           if(frame!=null)latest=new Sample(frame,++seq,Environment.TickCount64);
           cancellation.Token.WaitHandle.WaitOne((int)Math.Max(0,1000/fps-(Environment.TickCount64-start)));
         }
       }catch(Exception ex){fault=ex.Message;}
       finally{latest=null;}
     });
   }
   public object Read(){
     SpinWait.SpinUntil(()=>latest!=null||worker.IsCompleted,4500);
     var sample=latest??throw new Exception(fault??"No app frame available. Start a new preview.");
     Check();
     var bytes=Capture.Encode(sample.Image,Math.Clamp(N("width",1280),0,8192));
     Check();
     var hash=FrameHash(sample.Image);
     var age=Environment.TickCount64-sample.At;
     var isNew=Interlocked.Exchange(ref lastDelivered,sample.Sequence)!=sample.Sequence;
     var foreground=GetForegroundWindow()==handle;
     var enabled=IsWindowEnabled(handle);
     var hung=IsHungAppWindow(handle);
     picture=bytes;
     return new{isNew,fresh=isNew&&age<1000,foreground,enabled,hung,pid,hwnd=(long)handle,x=(int)(region.X-bounds.X),y=(int)(region.Y-bounds.Y),width=sample.Image.PixelWidth,height=sample.Image.PixelHeight,render,frames=sample.Sequence,ageMs=age,frameHash=hash};
   }
   public void Dispose(){
     cancellation.Cancel();latest=null;
     if(worker.Wait(900))cancellation.Dispose();
     else _=worker.ContinueWith(_=>cancellation.Dispose());
   }
 }
}
