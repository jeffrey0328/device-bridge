using System.IO;
using System.IO.Pipes;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using System.Security.Principal;

static class Bridge {
 [System.Runtime.InteropServices.DllImport("kernel32.dll",CharSet=System.Runtime.InteropServices.CharSet.Unicode,SetLastError=true)]
 static extern bool WaitNamedPipeW(string name,uint timeout);
 static bool Missing(string pipe)=>!WaitNamedPipeW(@"\\.\pipe\"+pipe,1)&&System.Runtime.InteropServices.Marshal.GetLastWin32Error()==2;
 public const string Origin="chrome-extension://ikinlecpohlobibacnmlloihdfllicfi/";
 static string Pipe(string browser)=>"WindowsVision.v2."+browser+"."+WindowsIdentity.GetCurrent().User?.Value;
 static void Write(Stream s,JsonObject o){
    byte[] data=Encoding.UTF8.GetBytes(o.ToJsonString());
    if(data.Length>700000)throw new Exception("Message too large");
    s.Write(BitConverter.GetBytes(data.Length));s.Write(data);s.Flush();
 }
 static JsonObject Read(Stream s){
    var len=new byte[4];s.ReadExactly(len);
    int n=BitConverter.ToInt32(len);
    if(n<2||n>1000000)throw new Exception("Invalid message size");
    var data=new byte[n];s.ReadExactly(data);return JsonNode.Parse(data)!.AsObject();
 }
 public static void Host(){
    var browser=new DirectoryInfo(AppContext.BaseDirectory).Name.ToLowerInvariant();
    if(browser is not ("edge" or "chrome"))throw new Exception("Unregistered host folder");
    using var input=Console.OpenStandardInput();
    using var output=Console.OpenStandardOutput();
    var incoming=Task.Run(()=>Read(input));
    Write(output,new JsonObject{["hello"]=true});
    while(true){
       using var server=new NamedPipeServerStream(Pipe(browser),PipeDirection.InOut,1,PipeTransmissionMode.Byte,PipeOptions.Asynchronous|PipeOptions.CurrentUserOnly);
       var connection=server.WaitForConnectionAsync();
       if(Task.WaitAny(connection,incoming)==1)return;
       connection.GetAwaiter().GetResult();
       try{
           var request=Task.Run(()=>Read(server)).WaitAsync(TimeSpan.FromSeconds(5)).GetAwaiter().GetResult();
           if(request["method"]?.ToString() is not ("web_tabs" or "web_inspect" or "web_editor_read")){
              Write(server,new JsonObject{["id"]=request["id"]?.DeepClone(),["error"]="Read-only browser bridge"});
              continue;
           }
          Write(output,request);
          var response=incoming.WaitAsync(TimeSpan.FromSeconds(50)).GetAwaiter().GetResult();
          incoming=Task.Run(()=>Read(input));
          if(response["id"]?.ToString()!=request["id"]?.ToString())return;
          Write(server,response);
       }catch(TimeoutException){return;}catch(IOException){if(incoming.IsCompleted)return;}
    }
 }
 public static object Send(string method,JsonObject args){
    string browser=args["browser"]?.ToString()??"edge";
    string old="WindowsVision.Local."+WindowsIdentity.GetCurrent().User?.Value;
    bool legacy=browser=="edge"&&Missing(Pipe(browser))&&!Missing(old);
    if(legacy){
       if(method is not ("web_tabs" or "web_inspect"))throw new Exception("Reload the browser extension for editor inspection.");
       args=(JsonObject)args.DeepClone(); args.Remove("browser");
    }
    using var pipe=new NamedPipeClientStream(".",legacy?old:Pipe(browser),PipeDirection.InOut,PipeOptions.Asynchronous|PipeOptions.CurrentUserOnly,TokenImpersonationLevel.Identification);
    try{pipe.Connect(7000);}catch(TimeoutException){throw new Exception("Selected browser extension is not connected.");}
    var id=Guid.NewGuid().ToString("N");
    Write(pipe,new JsonObject{["id"]=id,["method"]=method,["args"]=args.DeepClone()});
    var reply=Task.Run(()=>Read(pipe)).WaitAsync(TimeSpan.FromSeconds(52)).GetAwaiter().GetResult();
    if(reply["id"]?.ToString()!=id)throw new Exception("Unexpected reply");
    if(reply["error"]!=null)throw new Exception(reply["error"]!.ToString());
    return reply["result"]!;
 }
}
