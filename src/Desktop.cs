using System.Diagnostics;
using System.Runtime.InteropServices;
using System.Windows;
using System.Windows.Automation;
using A=System.Windows.Automation.AutomationElement;
using C=System.Windows.Automation.ControlType;
using static Native;

partial class Program {
 delegate bool EnumCallback(nint w,nint p);
 [DllImport("user32")] static extern bool EnumWindows(EnumCallback callback,nint data);
 [DllImport("user32")] static extern bool IsWindowVisible(nint h);
 [DllImport("user32")] static extern uint GetWindowThreadProcessId(nint h,out int pid);
 [DllImport("user32")] static extern nint GetAncestor(nint h,int flag);
 [DllImport("user32")] static extern bool IsWindowEnabled(nint h);
 [DllImport("user32")] static extern nint GetWindow(nint h,uint what);
 [DllImport("dwmapi")] static extern int DwmGetWindowAttribute(nint h,int attr,out Box rect,int bytes);
 [DllImport("wtsapi32.dll",CharSet=CharSet.Unicode)]static extern bool WTSQuerySessionInformationW(nint server,int sid,int info,out nint data,out int size);
 [DllImport("wtsapi32.dll")]static extern void WTSFreeMemory(nint data);
 [DllImport("oleacc.dll")]static extern int AccessibleObjectFromWindow(nint handle,uint id,ref Guid iid,[MarshalAs(UnmanagedType.IDispatch)]out object acc);
 [DllImport("oleacc.dll")] static extern int AccessibleChildren([MarshalAs(UnmanagedType.Interface)] object parent,int start,int max,[Out,MarshalAs(UnmanagedType.LPArray,SizeParamIndex=2)] object[] children,out int count);
 static object LegacySummary(nint handle){
    var iid=new Guid("618736E0-3C3D-11CF-810C-00AA00389B71");
    int visited=0,errors=0;
    var roles=new Dictionary<int,int>();
    void Visit(object parent,int depth){
       if(depth>15||visited>=512){errors++;return;}
       try{
         int n=Math.Min((int)((dynamic)parent).accChildCount,512-visited);
         if(n<=0)return;
         object[] children=new object[n];
         if(AccessibleChildren(parent,0,n,children,out int got)<0){errors++;return;}
         foreach(object c in children.Take(got)){
           if(visited>=512){errors++;break;}
           visited++;
           try{
             var obj=c is int?parent:c;
             var role=(int)obj.GetType().InvokeMember("accRole",System.Reflection.BindingFlags.GetProperty,null,obj,new object[]{c is int k?k:0})!;
             roles[role]=roles.GetValueOrDefault(role)+1;
           }catch{errors++;}
           if(c!=null&&c is not int)Visit(c,depth+1);
         }
       }catch{errors++;}
    }
    if(AccessibleObjectFromWindow(handle,0xFFFFFFFC,ref iid,out var acc)==0)try{Visit(acc,0);}finally{Marshal.ReleaseComObject(acc);}
    else errors++;
    return new{visited,roles,errors};
 }
 static int? LegacyCount(nint handle){
    var id=new Guid("618736E0-3C3D-11CF-810C-00AA00389B71");
    try{
       if(AccessibleObjectFromWindow(handle,0xFFFFFFFC,ref id,out var acc)!=0)return null;
       try{return (int)((dynamic)acc).accChildCount;}finally{Marshal.ReleaseComObject(acc);}
    }catch{return null;}
 }
 static void DesktopSession(){
   using var self=Process.GetCurrentProcess();
   Require(WTSQuerySessionInformationW(0,self.SessionId,25,out var ptr,out var size),"Desktop session state unavailable");
   try{Require(size>=20&&Marshal.ReadInt32(ptr)==1&&Marshal.ReadInt32(ptr,8)==self.SessionId&&Marshal.ReadInt32(ptr,12)==0&&Marshal.ReadInt32(ptr,16)==1,"Desktop session inactive, locked or unknown");}
   finally{WTSFreeMemory(ptr);}
 }
 static Rect DesktopBounds(nint h){
    if(DwmGetWindowAttribute(h,9,out Box b,16)!=0)Require(GetWindowRect(h,out b),"No window bounds");
    return b.Bounds;
 }
 static string DesktopApp(){
   DesktopSession();
   var app=S("process");
   Require(app.Length>0&&app.Length<=100&&app.All(c=>char.IsLetterOrDigit(c)||" .-_".Contains(c)),"Exact executable basename required");
   Require(!new[]{"msedge","chrome","firefox","iexplore","brave","opera","msedgewebview2"}.Contains(app,StringComparer.OrdinalIgnoreCase),"Use dedicated web tools for browsers");
   return app;
 }
 [DllImport("user32.dll")]static extern bool IsHungAppWindow(nint hwnd);
 static object DesktopWindows(){
    var app=DesktopApp();
    var windows=new List<object>();
    var ids=new HashSet<int>();
    using var self=Process.GetCurrentProcess();
    foreach(var p in Process.GetProcessesByName(app))using(p)try{if(p.SessionId==self.SessionId)ids.Add(p.Id);}catch(InvalidOperationException){}
    EnumWindows((handle,_)=>{
       GetWindowThreadProcessId(handle,out var pid);
       if(ids.Contains(pid)&&IsWindowVisible(handle))try{
         var r=DesktopBounds(handle);
         if(r.Width>0&&r.Height>0)windows.Add(new{hwnd=(long)handle,pid,width=(int)r.Width,height=(int)r.Height,minimized=IsIconic(handle),foreground=GetForegroundWindow()==handle,enabled=IsWindowEnabled(handle),hung=IsHungAppWindow(handle),ownerHwnd=(long)GetWindow(handle,4)});
       }catch{}
       return true;
    },0);
    return windows;
 }
 static A DesktopRoot(){
    var app=DesktopApp();
    int pid=N("pid");nint handle=N("hwnd");
    Require(pid>0&&handle!=0,"Invalid window or process");
    using var p=Process.GetProcessById(pid);
    Require(app.Equals(p.ProcessName,StringComparison.OrdinalIgnoreCase)&&GetWindowThreadProcessId(handle,out var owner)!=0&&owner==pid&&GetAncestor(handle,2)==handle&&IsWindowVisible(handle)&&!IsIconic(handle),"Recheck process, main window or minimized state");
    var root=A.FromHandle(handle);
    Require(root.Current.ProcessId==pid,"Window changed");
    return root;
 }
 static bool DesktopVisible(A e)=>e.Current.ProcessId==N("pid")&&!e.Current.IsPassword&&!e.Current.IsOffscreen&&!e.Current.BoundingRectangle.IsEmpty;
 static IEnumerable<A> DesktopFind(A root,string label,string id,string role){
    Require(label.Length+id.Length+role.Length>0,"Provide an exact control label, id or role");
    var filters=new List<System.Windows.Automation.Condition>{new PropertyCondition(A.ProcessIdProperty,N("pid")),new PropertyCondition(A.IsPasswordProperty,false),new PropertyCondition(A.IsOffscreenProperty,false)};
    if(id.Length!=0)filters.Add(new PropertyCondition(A.AutomationIdProperty,id));
    if(label.Length!=0)filters.Add(new PropertyCondition(A.NameProperty,label));
    if(role.Length!=0){
       if(typeof(C).GetField(role)?.GetValue(null) is not C c)throw new Exception("Unknown UIA role");
       filters.Add(Role(c));
    }
    return root.FindAll(TreeScope.Descendants,new AndCondition(filters.ToArray())).Cast<A>().Where(DesktopVisible);
 }
 static object DesktopProbe(){
    var root=DesktopRoot();
    var request=new CacheRequest();
    foreach(var p in new[]{A.ProcessIdProperty,A.ControlTypeProperty,A.IsPasswordProperty,A.IsOffscreenProperty,A.IsValuePatternAvailableProperty,A.IsInvokePatternAvailableProperty,A.IsSelectionItemPatternAvailableProperty})request.Add(p);
    AutomationElementCollection all;
    using(request.Activate())all=root.FindAll(TreeScope.Descendants,new PropertyCondition(A.ProcessIdProperty,N("pid")));
    var visible=all.Cast<A>().Where(e=>!e.Cached.IsPassword&&!e.Cached.IsOffscreen).ToArray();
    return new{legacy=LegacySummary(N("hwnd")),legacyChildren=LegacyCount(N("hwnd")),total=all.Count,visible=visible.Length,roles=visible.GroupBy(e=>e.Cached.ControlType.ProgrammaticName).ToDictionary(g=>g.Key,g=>g.Count()),
      value=visible.Count(e=>true.Equals(e.GetCachedPropertyValue(A.IsValuePatternAvailableProperty))),
      invoke=visible.Count(e=>true.Equals(e.GetCachedPropertyValue(A.IsInvokePatternAvailableProperty))),
      select=visible.Count(e=>true.Equals(e.GetCachedPropertyValue(A.IsSelectionItemPatternAvailableProperty)))};
 }
 static object DesktopInspect(){
    var root=DesktopRoot();
    var matches=DesktopFind(root,S("name"),S("id"),S("role")).Take(51).ToArray();
    var list=matches.Take(Math.Clamp(N("limit",10),1,50)).Select(e=>{
      var writable=e.TryGetCurrentPattern(ValuePattern.Pattern,out var v)&&!((ValuePattern)v).Current.IsReadOnly;
      return new{role=RoleName(e),key=Key(e),enabled=e.Current.IsEnabled,writable,
        invoke=e.TryGetCurrentPattern(InvokePattern.Pattern,out _),select=e.TryGetCurrentPattern(SelectionItemPattern.Pattern,out _),
        valueMatches=args["expected"]!=null&&v is ValuePattern vp?(bool?)(vp.Current.Value==S("expected")):null};
    }).ToArray();
    return new{count=matches.Length,truncated=matches.Length>list.Length,controls=list};
 }
 static object DesktopFrame(){
   var root=DesktopRoot();
   var handle=(nint)N("hwnd");
   var bounds=DesktopBounds(handle);
   int x=N("x"),y=N("y"),w=N("width"),height=N("height");
   Require(x>=0&&y>=0&&w>0&&height>0&&x+(long)w<=bounds.Width&&y+(long)height<=bounds.Height&&(long)w*height<=8000000,"Specify a bounded region");
   var r=new Rect(bounds.X+x,bounds.Y+y,w,height);
   var frame=RenderDesktop(handle,r);
   Require(A.Equals(root,DesktopRoot())&&DesktopBounds(handle)==bounds,"Window changed");
   picture=Capture.Encode(frame,0);
   return new{width=w,height,frameHash=FrameHash(frame),foreground=GetForegroundWindow()==handle};
 }

 static string FrameHash(System.Windows.Media.Imaging.BitmapSource frame){
   var stride=frame.PixelWidth*4;
   byte[] pixels=new byte[stride*frame.PixelHeight];
   frame.CopyPixels(pixels,stride,0);
   return Convert.ToHexString(System.Security.Cryptography.SHA256.HashData(pixels));
 }
}
