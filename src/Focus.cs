using System.Runtime.InteropServices;
using static Native;

partial class Program {
 [DllImport("user32.dll")] static extern bool SetForegroundWindow(nint window);
 [DllImport("user32.dll")] static extern bool IsWindowEnabled(nint hwnd);
 [DllImport("user32.dll")] static extern nint GetWindow(nint hwnd,uint what);
 [StructLayout(LayoutKind.Sequential)]struct Last{public uint size,tick;}
 [DllImport("user32.dll")]static extern bool GetLastInputInfo(ref Last data);
 static uint InputAt(){
   var l=new Last{size=8};Require(GetLastInputInfo(ref l),"No input timestamp");return l.tick;
 }
 record FocusClaim(string Kind,nint Target,int Pid,nint Previous,int OldPid,uint Last,long Until);
 static FocusClaim? claim;
 static int OwnerId(nint hwnd)=>GetWindowThreadProcessId(hwnd,out var pid)==0?0:pid;
 static bool SameTarget(FocusClaim saved,nint current){
   if(current==0||OwnerId(current)!=saved.Pid)return false;
   if(current==saved.Target)return true;
   return saved.Kind=="app"&&OwnerId(saved.Target)==saved.Pid&&GetAncestor(current,3)==saved.Target;
 }
 static object FocusCommand(bool web){
   DesktopSession();
   string kind=web?"web":"app";
   string action=S("action");
   bool commit=B("commit");
   Require(action is "start" or "status" or "finish","Use start, status or finish");
   Require(!commit||action!="status","Status is read-only");
   if(claim!=null&&Environment.TickCount64>=claim.Until)claim=null;
   var current=GetForegroundWindow();
   if(action=="finish"){
      var state=claim??throw new Exception("No live activation to restore");
      Require(state.Kind==kind,"Wrong focus group");
      var prior=state.Previous;
      bool safe=SameTarget(state,current)&&state.Last==InputAt()&&OwnerId(prior)==state.OldPid&&IsWindowVisible(prior)&&!IsIconic(prior)&&IsWindowEnabled(prior);
      if(!commit)return new{canRestore=safe,requested=false};
      claim=null;
      Require(safe&&current==GetForegroundWindow()&&InputAt()==state.Last,"Focus or input changed. Left untouched.");
      SetForegroundWindow(prior); Thread.Sleep(120);
      SpinWait.SpinUntil(()=>GetForegroundWindow()!=current||InputAt()!=state.Last,450);
      return new{requested=true,restored=GetForegroundWindow()==prior&&InputAt()==state.Last};
   }
   nint target=N("hwnd");
   if(web){
      Require(target==h&&h!=0&&Key(Page())==docKey,"Reattach the intended page first");
   }else DesktopRoot();
   var pid=OwnerId(target);
   Require(pid>0&&IsWindowEnabled(target),"Unavailable window");
   uint last=InputAt();
   bool idle=unchecked((uint)Environment.TickCount-last)>850;
   bool ours=claim!=null&&claim.Kind==kind&&SameTarget(claim,target);
   int oldPid=OwnerId(current);
   bool ready=current!=target&&oldPid>0&&idle&&claim==null&&IsWindowVisible(current)&&!IsIconic(current);
   if(!commit)return new{foreground=current==target,canStart=ready,session=ours,requested=false};
   Require(ready,"Busy, already foreground or previous activation pending");
   Thread.Sleep(130);
   if(web)Require(Key(Page())==docKey,"Page changed");else DesktopRoot();
   Require(OwnerId(target)==pid&&GetForegroundWindow()==current&&InputAt()==last&&IsWindowEnabled(target),"Context changed");
   SetForegroundWindow(target);Thread.Sleep(160);
   if(web&&current==GetForegroundWindow()&&InputAt()==last&&Key(Page())==docKey){
      try{if(current==GetForegroundWindow()&&InputAt()==last)doc.SetFocus();}catch(InvalidOperationException){}catch(System.Runtime.InteropServices.COMException){}
      Thread.Sleep(180);
   }
   bool active=GetForegroundWindow()==target;
   if(active)claim=new(kind,target,pid,current,oldPid,last,Environment.TickCount64+120000);
   return new{requested=true,foreground=active,inputStable=InputAt()==last};
 }
}
