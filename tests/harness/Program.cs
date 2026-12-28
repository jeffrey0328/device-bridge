using System;using System.Collections.Generic;using System.Diagnostics;using System.IO;using System.Runtime.InteropServices;using System.Text.Json;using System.Threading;
using WF=System.Windows.Forms;using W=System.Windows;using WC=System.Windows.Controls;
static class P{
 static string outFile;static readonly object g=new();
 static void Log(string ev,object v){lock(g)File.AppendAllText(outFile,JsonSerializer.Serialize(new{t=Environment.TickCount64,ev,v})+"\n");}
 [STAThread] static void Main(string[] a){outFile=a[1];
  if(a[0]=="winforms")Forms();else if(a[0]=="wpf")Wpf();else Monitor(int.Parse(a[2]));}
 class NoAct:WF.Form{protected override bool ShowWithoutActivation=>true;}
 static void Forms(){WF.Application.EnableVisualStyles();
  var f=new NoAct{Text="BG Test WinForms",Width=520,Height=420,StartPosition=WF.FormStartPosition.Manual,Left=200,Top=200};
  var t=new WF.TextBox{Name="note",AccessibleName="Note",Multiline=true,Left=20,Top=20,Width=440,Height=90};
  var b=new WF.Button{Name="save",Text="Save note",Left=20,Top=125,Width=120,Height=34};
  var c=new WF.CheckBox{Name="agree",Text="Agree",Left=170,Top=130,Width=100};
  var p=new WF.Panel{Name="canvas",Left=20,Top=180,Width=440,Height=170,BackColor=System.Drawing.Color.LightSteelBlue};
  b.Click+=(s,e)=>Log("save",t.Text);c.CheckedChanged+=(s,e)=>Log("check",c.Checked);
  p.MouseDown+=(s,e)=>Log("canvasDown",new[]{e.X,e.Y});p.MouseUp+=(s,e)=>Log("canvasUp",new[]{e.X,e.Y});
  f.Controls.AddRange(new WF.Control[]{t,b,c,p});WF.Application.Run(f);}
 static void Wpf(){var w=new W.Window{Title="BG Test WPF",Width=520,Height=420,Left=760,Top=200,ShowActivated=false};
  var s=new WC.StackPanel{Margin=new W.Thickness(16)};var t=new WC.TextBox{Name="note",Height=80,AcceptsReturn=true};
  W.Automation.AutomationProperties.SetName(t,"Note");
  var b=new WC.Button{Content="Save note",Width=120,Height=34,Margin=new W.Thickness(0,10,0,10)};var c=new WC.CheckBox{Content="Agree"};
  var r=new WC.Border{Height=140,Margin=new W.Thickness(0,10,0,0),Background=W.Media.Brushes.LightSteelBlue};
  b.Click+=(x,e)=>Log("save",t.Text);c.Checked+=(x,e)=>Log("check",true);
  r.MouseLeftButtonDown+=(x,e)=>{var q=e.GetPosition(r);Log("canvasDown",new[]{(int)q.X,(int)q.Y});};
  s.Children.Add(t);s.Children.Add(b);s.Children.Add(c);s.Children.Add(r);w.Content=s;new W.Application().Run(w);}

 delegate nint Hook(int n,nint w,nint l);delegate void WinEv(nint h,uint e,nint w,int o,int c,uint t,uint tm);
 [DllImport("user32")]static extern nint SetWindowsHookExW(int id,Hook f,nint m,uint t);
 [DllImport("user32")]static extern nint CallNextHookEx(nint h,int n,nint w,nint l);
 [DllImport("user32")]static extern nint SetWinEventHook(uint a,uint b,nint m,WinEv f,uint p,uint t,uint fl);
 [DllImport("user32")]static extern bool GetCursorPos(out Pt p);[DllImport("user32")]static extern nint GetForegroundWindow();
 [DllImport("user32")]static extern uint GetWindowThreadProcessId(nint h,out uint p);
 [DllImport("user32")]static extern void mouse_event(uint f,int x,int y,uint d,nint e);
 [DllImport("user32")]static extern bool SetProcessDpiAwarenessContext(nint v);
 [DllImport("winmm")]static extern uint timeBeginPeriod(uint ms);
 [DllImport("kernel32",CharSet=CharSet.Unicode)]static extern nint GetModuleHandleW(string s);
 struct Pt{public int X,Y;}
 static Hook mh,kh;static WinEv we;
 static string Name(nint h){GetWindowThreadProcessId(h,out var p);try{return Process.GetProcessById((int)p).ProcessName+":"+p;}catch{return "?:"+p;}}
 // Content of real key presses is never read or stored.
 static void Monitor(int seconds){SetProcessDpiAwarenessContext(-4);int realMouse=0,realKeys=0,control=0;bool armed=false;
  Pt expected;GetCursorPos(out expected);
  mh=(n,w,l)=>{if(n>=0){int fl=Marshal.ReadInt32(l,12);if((fl&3)!=0){if(!armed)control++;else Log("injectedMouse",(long)w);}else realMouse++;
    if((long)w==0x200){expected.X=Marshal.ReadInt32(l);expected.Y=Marshal.ReadInt32(l,4);}}return CallNextHookEx(0,n,w,l);};
  kh=(n,w,l)=>{if(n>=0){int fl=Marshal.ReadInt32(l,8);if((fl&0x12)!=0)Log("injectedKey",Marshal.ReadInt32(l));else realKeys++;}return CallNextHookEx(0,n,w,l);};
  we=(h,e,w,o,c,t,tm)=>Log("foregroundNotice",new{to=Name(w),actual=Name(GetForegroundWindow())});
  var m=GetModuleHandleW(null);bool hooks=SetWindowsHookExW(14,mh,m,0)!=0&&SetWindowsHookExW(13,kh,m,0)!=0;
  SetWinEventHook(3,3,0,we,0,0,0);
  int drift=0,maxDrift=0,ticks=0;nint lastFg=0;var timer=new WF.Timer{Interval=15};var sw=Stopwatch.StartNew();
  new Thread(()=>{Thread.Sleep(150);mouse_event(1,1,0,0,0);Thread.Sleep(20);mouse_event(1,-1,0,0,0);}){IsBackground=true}.Start();
  timer.Tick+=(s,e)=>{if(!armed&&sw.ElapsedMilliseconds>400){armed=true;Log("ready",new{hooks,control,fg=Name(GetForegroundWindow())});}
   GetCursorPos(out var q);int d=Math.Max(Math.Abs(q.X-expected.X),Math.Abs(q.Y-expected.Y));ticks++;if(d>8){drift++;maxDrift=Math.Max(maxDrift,d);}
   if(sw.Elapsed.TotalSeconds>seconds||File.Exists(outFile+".stop")){Log("end",new{realMouse,realKeys,ticks,unexplainedCursorTicks=drift,maxDrift,fg=Name(GetForegroundWindow())});WF.Application.Exit();}};
  // Foreground notices also arrive when nothing changes, so watch the real foreground window about every millisecond.
  timeBeginPeriod(1);long polls=0,longest=0;
  new Thread(()=>{long previous=Environment.TickCount64;while(true){var now=GetForegroundWindow();long t=Environment.TickCount64;longest=Math.Max(longest,t-previous);previous=t;polls++;
    if(now!=lastFg){lastFg=now;Log("foreground",Name(now));}
    if(File.Exists(outFile+".stop")){Log("polling",new{polls,longestGapMs=longest});return;}Thread.Sleep(1);}}){IsBackground=true,Priority=ThreadPriority.Highest}.Start();
  timer.Start();WF.Application.Run();Thread.Sleep(60);}
}
