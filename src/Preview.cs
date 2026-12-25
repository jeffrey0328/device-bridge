using System.Windows;
using System.Windows.Automation;
using System.Windows.Media.Imaging;
using static Native;

// Keep only a cropped, frozen frame. Stop at the time limit or on navigation.
sealed class Preview:IDisposable {
 readonly CancellationTokenSource stop=new();
 readonly Task worker;
 readonly Rect rect;
 readonly AutomationElement page;
 volatile BitmapSource? current;
 volatile string? fault;
 int count;
 long stamp;
 public bool Running=>!worker.IsCompleted;
 public Preview(nint h,string browser,string url,Rect region,AutomationElement doc,int seconds,int fps){
    rect=region;page=doc;
    worker=Task.Run(()=>{
      try {
         using var cap=new Capture(h);
         long finish=Environment.TickCount64+seconds*1000;
         void Guard(){
            Require(BrowserWindow(h,browser)&&!IsIconic(h)&&Address(h)==url&&!page.Current.IsOffscreen&&page.Current.BoundingRectangle==rect,"View changed");
         }
         while(!stop.IsCancellationRequested&&Environment.TickCount64<finish){
            long start=Environment.TickCount64;
            Guard();var img=cap.ReadOptional(rect,150);Guard();
            if(img!=null){
               current=img;Interlocked.Exchange(ref stamp,Environment.TickCount64);Interlocked.Increment(ref count);
            }
            stop.Token.WaitHandle.WaitOne((int)Math.Max(0,1000/fps-(Environment.TickCount64-start)));
         }
      }catch(Exception ex){fault=ex.Message;}
      finally{current=null;}
    });
 }
 public object Status()=>new{running=Running,frames=count,ageMs=current==null?-1:Environment.TickCount64-Interlocked.Read(ref stamp),fault};
 public BitmapSource Latest(Rect view,AutomationElement doc){
    Require(view==rect&&AutomationElement.Equals(page,doc),"Restart preview on the new viewport");
    SpinWait.SpinUntil(()=>current!=null||!Running,5000);
    var img=current;
    if(img==null)throw new Exception(fault??"No preview frame");
    return img;
 }
 public void Dispose(){stop.Cancel();if(worker.Wait(5000))stop.Dispose();}
}
