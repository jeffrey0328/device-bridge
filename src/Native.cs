using System.Runtime.InteropServices;
using System.Diagnostics;
using System.Text;
using System.Windows.Automation;
using System.Windows;
using A=System.Windows.Automation.AutomationElement;
using C=System.Windows.Automation.ControlType;
using static System.Windows.Automation.TreeScope;

static class Native {
 [DllImport("user32")] public static extern bool SetProcessDpiAwarenessContext(nint context);
 [DllImport("user32")] public static extern nint GetForegroundWindow();
 [DllImport("user32")] public static extern bool IsIconic(nint h);
 [DllImport("user32")] static extern bool IsWindowVisible(nint h);
 [DllImport("user32")] static extern uint GetWindowThreadProcessId(nint h, out uint pid);
 delegate bool Callback(nint h,nint p);
 [DllImport("user32")] static extern bool EnumWindows(Callback callback,nint p);
 [DllImport("user32",CharSet=CharSet.Unicode)] static extern int GetClassName(nint h,StringBuilder s,int max);
 [DllImport("user32")] public static extern bool GetWindowRect(nint h,out Box b);
 [StructLayout(LayoutKind.Sequential)] public struct Box { public int L,T,R,B; public Rect Bounds=>new Rect(L,T,R-L,B-T); }
 public static bool BrowserWindow(nint h,string browser){
    var cls=new StringBuilder(100);GetClassName(h,cls,100);
    if(!IsWindowVisible(h)||!cls.ToString().StartsWith("Chrome_WidgetWin"))return false;
    GetWindowThreadProcessId(h,out var pid);
    try{using var proc=Process.GetProcessById((int)pid);return proc.ProcessName==(browser=="chrome"?"chrome":"msedge");}catch{return false;}
 }
 public static List<nint> Windows(string browser){
    var hs=new List<nint>();
    EnumWindows((h,_)=>{if(BrowserWindow(h,browser))hs.Add(h);return true;},0);
    return hs;
 }
 public static void Require(bool pass,string message){if(!pass)throw new InvalidOperationException(message);}
 public static System.Windows.Automation.Condition Role(C c)=>new PropertyCondition(A.ControlTypeProperty,c);
 public static IEnumerable<A> Tabs(nint h)=>A.FromHandle(h).FindAll(Descendants,Role(C.TabItem)).Cast<A>().Where(t=>t.Current.ClassName.Contains("Tab",StringComparison.OrdinalIgnoreCase));
 public static string Cut(string? s,int n=100)=>string.IsNullOrEmpty(s)?"":s.Substring(0,Math.Min(s.Length,n));
 public static string Value(A e)=>!e.Current.IsPassword&&e.TryGetCurrentPattern(ValuePattern.Pattern,out var o)?((ValuePattern)o).Current.Value:"";
 public static string Address(nint h){
    var w=A.FromHandle(h);
    var e=w.FindFirst(Descendants,new PropertyCondition(A.AutomationIdProperty,"addressEditBox"));
    if(e==null)e=w.FindAll(Descendants,Role(C.Edit)).Cast<A>().FirstOrDefault(x=>x.Current.Name.Contains("地址和搜索")||x.Current.Name.Contains("地址栏和搜索")||x.Current.Name.Contains("Address and search",StringComparison.OrdinalIgnoreCase)||x.Current.ClassName.Contains("Omnibox"));
    if(e==null)return "";
    var s=Value(e).Trim();
    if(!s.Contains("://")){
       var visible="https://"+s;
       if(Uri.TryCreate(visible,UriKind.Absolute,out var shown)&&shown.IsLoopback){
          var doc=Document(h);
          var actual=Value(doc);
          if(!Uri.TryCreate(actual,UriKind.Absolute,out var exact)||exact.Scheme is not ("http" or "https")||
             exact.UserInfo!=""||!exact.IsLoopback||exact.Host!=shown.Host||exact.AbsolutePath!=shown.AbsolutePath||
             exact.Port!=shown.Port&&!(exact.IsDefaultPort&&shown.IsDefaultPort))return "";
          return exact.GetLeftPart(UriPartial.Path);
       }
       s=visible;
    }
    return Uri.TryCreate(s,UriKind.Absolute,out var u)&&u.Scheme is "https" or "http"?u.GetLeftPart(UriPartial.Path):"";
 }
 public static A Document(nint h){
    var w=A.FromHandle(h);
    var docs=w.FindAll(Descendants,Role(C.Document)).Cast<A>()
      .Where(d=>!d.Current.IsOffscreen&&!d.Current.BoundingRectangle.IsEmpty)
      .OrderByDescending(d=>d.Current.BoundingRectangle.Width*d.Current.BoundingRectangle.Height);
    return docs.FirstOrDefault()??throw new Exception("No visible web document");
 }
 public static string RoleName(A e)=>e.Current.ControlType.ProgrammaticName.Replace("ControlType.","");
 public static bool Within(A e,A doc){
    for(int i=0;i<80&&e!=null;i++,e=TreeWalker.RawViewWalker.GetParent(e))if(A.Equals(e,doc))return true;
    return false;
 }
}
