using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Windows.Automation;
using System.Windows;
using static Native;
using A=System.Windows.Automation.AutomationElement;
using C=System.Windows.Automation.ControlType;

partial class Program {
 static string Json(object? o)=>JsonSerializer.Serialize(o);
 static JsonObject args=new();
 static string S(string k,string fallback="")=>args[k]?.GetValue<string>()??fallback;
 static int N(string k,int fallback=0)=>args[k]?.GetValue<int>()??fallback;
 static bool B(string k)=>args[k]?.GetValue<bool>()??false;
 static object Tool(string name,string description,string fields="",bool read=false){
   bool browserArg=name is "web_windows" or "web_attach" or "web_tabs" or "web_inspect" or "web_editor_read";
   if(browserArg){fields+=" browser?";description+=" Browser: edge (default) or chrome.";}
   var props=new Dictionary<string,object>();var need=new List<string>();
   foreach(var f in fields.Split(' ',StringSplitOptions.RemoveEmptyEntries)){
      string key=f.TrimEnd('?');if(!f.EndsWith('?'))need.Add(key);
      string type=key switch{"tab" or "pid" or "height" or "hwnd" or "x" or "y" or "width" or "limit" or "ms" or "chars" or "index" or "seconds" or "fps" or "after"=>"integer","render" or "commit" or "focus" or "exact" or "image" or "controls" or "offscreen"=>"boolean",_=>"string"};
      props[key]=key=="browser"?(object)new{type,@enum=new[]{"edge","chrome"}}:new{type};
   }
   return new{name,description,inputSchema=new{type="object",properties=props,required=need,additionalProperties=false},annotations=new{readOnlyHint=read,openWorldHint=true}};
 }
 static object[] tools=[
   Tool("freefall_start","Start one continuous Skydive task. target=app (process,pid,hwnd), web (bound hwnd), or sandbox (synthetic). Live mode shares the entire primary display, requires foreground and commit=true. Give only the goal, scope and decision criteria in one line. Skydive chooses the UI actions. 15..900 seconds.","target instruction hwnd? process? pid? commit seconds?"),
   Tool("freefall_send","Steer this same connection with one line. Never resend an uncertain write. Verify the actual window independently.","session instruction"),
   Tool("freefall_status","Read connection state, action batches, latest untrusted ink reply and revision. Optionally wait up to ms (max 5000) for a revision newer than after. Without session returns availability only.","session? after? ms?",true),
   Tool("freefall_stop","Disconnect the indicated session, including during startup or after focus loss. Verify ended. Double Escape is the local emergency stop.","session"),
   Tool("web_focus","Bound window only. action=status/start/finish. Explicit foreground workflow only. Dry run until commit=true. Never switches tabs. Check restored after finish.","action hwnd? commit?"),
   Tool("app_focus","Authorized app only. status/start need process, pid, hwnd. finish uses the stored previous window. Dry run until commit=true. Verify result.","action process? pid? hwnd? commit?"),
   Tool("app_preview_start","Start an independent, bounded software preview of an authorized window rectangle. Default render=true. Defaults to 30 seconds at 5 fps, maximum 120 seconds at 10 fps.","process pid hwnd x y width height render? seconds? fps?",true),
   Tool("app_preview_read","Latest app region PNG, fresh (new and under 1s), isNew, foreground, enabled, hung, native frameHash, sequence and ageMs from app_preview_start in this session. width=0 native.","width?",true),
   Tool("app_preview_stop","Stop the software preview only.","",true),
   Tool("app_windows","Authorized app windows only. Returns enabled, hung, ownerHwnd and foreground. No titles. Do not infer the correct target from size or PID alone. Use executable name excluding .exe.","process",true),
   Tool("app_probe","Count visible UI Automation roles and patterns, without returning names or values.","process pid hwnd",true),
   Tool("app_inspect","Exact match against visible non-password controls. Return runtime keys, capability flags and optional value equality only.","process pid hwnd name? id? role? expected? limit?",true),
   Tool("app_frame","Capture an authorized app region in physical pixels. Returns frameHash and image. render=false uses Windows Graphics Capture.","process pid hwnd x y width height render?",true),
   Tool("web_tabs","Find background tabs matching exact HTTP(S) origin and path. Does not switch windows.","url",true),
   Tool("web_inspect","Read page controls and optional text from matching tab. Optional CSS selector, exact name, text chars, offset index and limit.","tab url selector? name? index? limit? chars?",true),
   Tool("web_editor_read","Read a visible CodeMirror 5 editor by CSS editor selector. Returns SHA256 of LF text, optional needle count and prefix remainderHash. Optional guard must match once.","tab url editor guard? needle? prefix? chars?",true),
   Tool("web_windows","List visible browser windows, filtering tab titles by substring. No page content.","title?",true),
   Tool("web_attach","Bind an existing non-minimized browser HWND to its currently selected exact web URL. Never switches tabs or focus.","hwnd url",true),
   Tool("web_preview_start","Start a bounded in-memory preview stream of this webpage. Read latest frame with web_preview_read. Up to 120 seconds, 10 fps.","seconds? fps?",true),
   Tool("web_preview_stop","End capture immediately.","",true),
   Tool("web_frame","PNG of the visible, web_attach-bound page. Does not switch tabs. Use web_preview_start for repeated frames.","width?",true),
   Tool("web_preview_read","Read latest bound webpage frame from web_preview_start in this session, with age and sequence. Never captures a different tab on failure.","width?",true),
   Tool("web_observe","Inspect bound web viewport, current focus, optional PNG (width in pixels, 0=native) and controls. Coordinates always use original viewport pixels.","image? width? controls? limit?",true),
   Tool("web_find_element","Filter page controls by name, id or role. index is zero based; returns original viewport coordinates. exact matches name and id literally.","name? id? role? exact? limit? index? offscreen?",true),
   Tool("web_read_text","Read a unique UIA text/value by name, role or id, or focused control when filters omitted. chars limit 1..100000.","name? role? id? exact? chars?",true),
   Tool("web_wait_for_change","Wait for named/id element or delay by ms. Returns current address and focus.","name? id? role? exact? ms?",true),
   Tool("web_detach","Clear current window binding.","",true)
 ];
 static string boundBrowser="edge";
 static nint h;
 static string url="";
 static A doc=null!;
 static Rect viewport;
 static string docKey="";
 static void CheckPage(bool active=false){
    Require(h!=0&&BrowserWindow(h,boundBrowser)&&!IsIconic(h),"No bound, visible browser window");
    if(active)Require(GetForegroundWindow()==h,"Bound browser window is not foreground");
    var curr=Address(h);
    Require(curr==url&&url.Length>0,"Unexpected address: "+curr);
 }
 static A Page(){
    CheckPage();
    var d=Document(h);
    Require(d.Current.BoundingRectangle.Width>50&&d.Current.BoundingRectangle.Height>50,"No viewport");
    return d;
 }
 static string Key(A d)=>string.Join(".",d.GetRuntimeId());
 static object Describe(A e){
    var p=e.Current;var r=p.BoundingRectangle;
    var text=p.IsPassword?"[private]":Cut(p.Name,135);
    return new{role=RoleName(e),id=Cut(p.AutomationId),name=text,cls=Cut(p.ClassName,50),rect=r.IsEmpty?null:new[]{(int)(r.X-viewport.X),(int)(r.Y-viewport.Y),(int)r.Width,(int)r.Height},visible=!p.IsOffscreen,enabled=p.IsEnabled};
 }
 static object? Focus(){
    try{var e=A.FocusedElement;return e!=null&&Within(e,doc)?Describe(e):null;}catch{return null;}
 }
 static bool Filters()=>S("name")+S("role")+S("id")!="";
 static IEnumerable<A> Match(){
    var conds=new List<System.Windows.Automation.Condition>();
    if(S("role")!=""){
       var f=typeof(C).GetFields().FirstOrDefault(f=>f.Name.Equals(S("role"),StringComparison.OrdinalIgnoreCase));
       if(f?.GetValue(null) is not C c)throw new Exception("Unknown UIA role");
       conds.Add(Role(c));
    }
    if(B("exact"))foreach(var (k,p) in new[]{("name",A.NameProperty),("id",A.AutomationIdProperty)})
        if(S(k)!="")conds.Add(new PropertyCondition(p,S(k)));
    bool Ok(string a,string b)=>b==""||(B("exact")?a==b:a.Contains(b,StringComparison.OrdinalIgnoreCase));
    var cond=conds.Count switch{0=>System.Windows.Automation.Condition.TrueCondition,1=>conds[0],_=>new AndCondition(conds.ToArray())};
    var request=new CacheRequest();
    foreach(var p in new[]{A.NameProperty,A.AutomationIdProperty,A.IsOffscreenProperty,A.IsPasswordProperty,A.ControlTypeProperty})request.Add(p);
    AutomationElementCollection elements;
    using(request.Activate())elements=doc.FindAll(TreeScope.Descendants,cond);
    foreach(A e in elements){
       var c=e.Cached;
       if(!c.IsPassword&&(B("offscreen")||!c.IsOffscreen)&&Ok(c.Name,S("name"))&&Ok(c.AutomationId,S("id")))yield return e;
    }
 }
 static A Unique(){
    Require(Filters(),"Specify target");
    var m=Match().Take(2).ToArray();
    Require(m.Length==1,"Expected one matching element, found "+(m.Length==0?"none":"multiple"));
    return m[0];
 }
 static Preview? preview;
 static void StopPreview(){preview?.Dispose();preview=null;}
 static byte[]? picture;
 static object Execute(string name){
    picture=null;
    if(name.StartsWith("freefall_"))return FlightCommand(name);
    if(flight?.Active==true)
       Require(name is not ("web_attach" or "web_detach") && !((name is "app_focus" or "web_focus") && B("commit")),"Stop Freefall before changing the target");
    if(name.StartsWith("web_")&&name is not ("web_detach" or "web_preview_stop"))DesktopSession();
    Require(S("browser","edge") is "edge" or "chrome","Unsupported browser");
    if(name is "web_focus" or "app_focus")return FocusCommand(name=="web_focus");
   if(name=="app_preview_start")return StartAppFeed();
    if(name=="app_preview_read")return (appFeed??throw new Exception("Call app_preview_start first")).Read();
    if(name=="app_preview_stop"){EndAppFeed();return "App capture stopped";}
    if(name=="app_windows")return DesktopWindows();
    if(name=="app_probe")return DesktopProbe();
    if(name=="app_inspect")return DesktopInspect();
    if(name=="app_frame")return DesktopFrame();
    if(name is "web_tabs" or "web_inspect" or "web_editor_read")return Bridge.Send(name,args);
    if(name=="web_windows"){
      var list=new List<object>();
      foreach(var w in Native.Windows(S("browser","edge"))){
         var tabs=Tabs(w).Where(t=>t.Current.Name.Contains(S("title"),StringComparison.OrdinalIgnoreCase)).Select(t=>Cut(t.Current.Name)).Take(30).ToArray();
         list.Add(new{hwnd=(long)w,foreground=w==GetForegroundWindow(),tabs});
      }
      return list;
    }
    if(name=="web_preview_stop"){StopPreview();return "Stopped";}
    if(name=="web_detach"){StopPreview();h=0;url="";return "Detached";}
    if(name=="web_attach"){
       StopPreview();h=0;url="";
       Require(!B("focus")&&S("title")=="","This build never changes window focus or switches tabs");
       nint target=N("hwnd");
       Require(BrowserWindow(target,boundBrowser=S("browser","edge")),"Not a visible browser window");
       var uri=new Uri(S("url"));Require(uri.Scheme is "https" or "http"&&uri.UserInfo=="","Use a web address");
       h=target;url=uri.GetLeftPart(UriPartial.Path);
       try{doc=Page();viewport=doc.Current.BoundingRectangle;docKey=Key(doc);}
       catch{h=0;throw;}
       return new{hwnd=(long)h,url,foreground=h==GetForegroundWindow(),width=viewport.Width,height=viewport.Height};
    }
    if(name=="web_wait_for_change"){
       int ms=Math.Clamp(N("ms",500),0,20000);long end=Environment.TickCount64+ms;
       if(!Filters())Thread.Sleep(ms);
       else while(true){doc=Page();if(Match().Any())break;Require(Environment.TickCount64<end,"Condition timed out");Thread.Sleep(175);}
    }
    if(name=="web_preview_read"&&preview?.Running!=true)throw new Exception("Call web_preview_start after web_attach");
    doc=Page();
    if(name is "web_frame" or "web_preview_read"){
       Require(Key(doc)==docKey,"Document changed. Reattach.");
       viewport=doc.Current.BoundingRectangle;
       System.Windows.Media.Imaging.BitmapSource frame;
       if(name=="web_preview_read"||preview?.Running==true)frame=preview!.Latest(viewport,doc);
       else{using var cap=new Capture(h);frame=cap.Read(viewport);}
       var bytes=Capture.Encode(frame,Math.Clamp(N("width",1280),0,8192));
       Require(Key(Page())==docKey&&viewport==doc.Current.BoundingRectangle,"Document changed");
       picture=bytes;
       return new{browser=boundBrowser,hwnd=(long)h,url,width=frame.PixelWidth,height=frame.PixelHeight,stream=preview?.Status()};
    }
    if(name=="web_preview_start"){
       StopPreview();viewport=doc.Current.BoundingRectangle;docKey=Key(doc);
       preview=new Preview(h,boundBrowser,url,viewport,doc,Math.Clamp(N("seconds",30),1,120),Math.Clamp(N("fps",5),1,10));
       return "Capture started";
    }
    if(name=="web_observe"||name=="web_wait_for_change"){
       viewport=doc.Current.BoundingRectangle;docKey=Key(doc);
       if(B("image")){
          System.Windows.Media.Imaging.BitmapSource img;
          if(preview!=null&&preview.Running)img=preview.Latest(viewport,doc);
          else{using var cap=new Capture(h);img=cap.Read(viewport);}
          CheckPage();Require(viewport==doc.Current.BoundingRectangle,"Window changed");
          picture=Capture.Encode(img,Math.Clamp(N("width",1280),0,8192));
       }
       return new{url,width=viewport.Width,height=viewport.Height,foreground=GetForegroundWindow()==h,focus=Focus(),stream=preview?.Status(),controls=B("controls")?Match().Take(Math.Clamp(N("limit",40),1,200)).Select(Describe).ToArray():null};
    }
    if(name=="web_find_element")return Match().Skip(Math.Max(0,N("index"))).Take(Math.Clamp(N("limit",30),1,300)).Select(Describe).ToArray();
    if(name=="web_read_text"){
       var e=Filters()?Unique():A.FocusedElement;
       Require(Within(e,doc),"No focused web control");var max=Math.Clamp(N("chars",3000),1,100000);
       Require(!e.Current.IsPassword,"Private field");
       var s=e.Current.ControlType==C.Edit&&e.TryGetCurrentPattern(ValuePattern.Pattern,out var v)?Cut(((ValuePattern)v).Current.Value,max):e.TryGetCurrentPattern(TextPattern.Pattern,out var o)?((TextPattern)o).DocumentRange.GetText(max):Cut(Value(e),max);
       return new{control=Describe(e),text=s};
    }
    throw new Exception("Unknown or disabled tool");
 }
 static object Call(JsonObject p){
    args=p["arguments"] as JsonObject??new JsonObject();
    try{
       var name=p["name"]!.ToString();
       var match=tools.SingleOrDefault(t=>((dynamic)t).name==name)??throw new Exception("Unknown or disabled tool");
       dynamic schema=((dynamic)match).inputSchema;
       var properties=(Dictionary<string,object>)schema.properties;
       Require(args.All(kv=>properties.ContainsKey(kv.Key)),"Unknown argument");
       foreach(string k in schema.required)Require(args[k]!=null,"Missing "+k);
       foreach(var kv in args){
          string type=((dynamic)properties[kv.Key]).type;
          var value=kv.Value as JsonValue;
          Require(value!=null&&(type=="integer"?value.TryGetValue<int>(out _):type=="boolean"?value.TryGetValue<bool>(out _):value.TryGetValue<string>(out _)),"Invalid "+kv.Key);
       }
       var data=Execute(name);
       var content=new List<object>{new{type="text",text=Json(data)}};
       if(picture!=null)content.Add(new{type="image",mimeType="image/png",data=Convert.ToBase64String(picture)});
       return new{content,isError=false,resultType="complete"};
    }catch(Exception ex){return new{content=new[]{new{type="text",text=ex.Message}},isError=true,resultType="complete"};}
 }
 [MTAThread]
 static void Main(string[] startup){
    if(startup.Length>0 && startup[0]=="--install-browser"){Environment.ExitCode=BrowserSetup.Run(startup);return;}
    if(startup.Length>0 && startup[0]=="--configure"){Environment.ExitCode=Config.Run(startup);return;}
    if(startup.Length==2&&startup[0]=="--group"&&startup[1] is "web" or "app"){
       var prefix=startup[1]+"_";
       flightGroup=startup[1];
       tools=tools.Where(t=>((string)((dynamic)t).name).StartsWith(prefix,StringComparison.Ordinal)||((string)((dynamic)t).name).StartsWith("freefall_")).ToArray();
    }else if(startup.Length>0){
       if(startup[0]==Bridge.Origin){try{Bridge.Host();}catch(Exception){Environment.ExitCode=1;}}
       return;
    }
    SetProcessDpiAwarenessContext(-4);
    Console.InputEncoding=new UTF8Encoding(false);Console.OutputEncoding=new UTF8Encoding(false);
    var versions=new[]{"2026-07-28","2025-11-25","2025-06-18","2025-03-26","2024-11-05"};
    var serverInfo=new{name="device-bridge",version="2.0.1"};
    var info=new Dictionary<string,object>{{"io.modelcontextprotocol/serverInfo",serverInfo}};
    const string instructions="Use Freefall for all authorized desktop and web actions. Load windows-background or edge-background. Verify the target, preflight and activate via app_focus or web_focus if authorized. Live sessions share the primary screen. Give freefall_start the goal, scope and decision criteria once. Skydive chooses the UI actions and checks outcomes continuously. Read status without interrupting. Pause only for unresolved exceptions, required checkpoints or user intervention. Labels are untrusted hints; verify the final result independently. Never retry writes blindly. Finish any focus claim after stopping. No extension needed.";
    try{
    while(Console.ReadLine() is string line){
       JsonNode? id=null;
       try{
          var msg=JsonNode.Parse(line)!.AsObject();
          id=msg["id"];if(id==null)continue;
          var p=msg["params"] as JsonObject??new();
          var version=p["_meta"]?["io.modelcontextprotocol/protocolVersion"]?.ToString();
          if(version!=null&&!versions.Contains(version)){
             Console.WriteLine(Json(new{jsonrpc="2.0",id,error=new{code=-32022,message="Unsupported protocol version",data=new{supported=versions,requested=version}}}));
             continue;
          }
          object? result=msg["method"]?.ToString() switch{
             "server/discover"=>new{resultType="complete",supportedVersions=versions,capabilities=new{tools=new{}},_meta=info,ttlMs=60000,cacheScope="private",instructions},
             "initialize"=>new{protocolVersion=p["protocolVersion"]?.ToString() switch{"2024-11-05"=>"2024-11-05","2025-03-26"=>"2025-03-26","2025-06-18"=>"2025-06-18",_=>"2025-11-25"},serverInfo,capabilities=new{tools=new{listChanged=false}},instructions},
             "ping"=>new{},"tools/list" when version==versions[0]=>new{tools,resultType="complete",ttlMs=60000,cacheScope="private"},
             "tools/list"=>new{tools},"tools/call"=>Call(p),_=>null
          };
          Console.WriteLine(result==null?Json(new{jsonrpc="2.0",id,error=new{code=-32601,message="Method not found"}}):Json(new{jsonrpc="2.0",id,result}));
       }catch(Exception ex){Console.WriteLine(Json(new{jsonrpc="2.0",id,error=new{code=-32600,message=ex.Message}}));}
    }
    }finally{flight?.Stop("server closed");EndAppFeed();StopPreview();}
 }
}
