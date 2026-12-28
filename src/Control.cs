using System.Diagnostics;
using System.IO;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;
using static Native;

// Forwards control_* calls to control/host.py. Drivers and models are chosen there, so neither is named here.
sealed class ControlHost:IDisposable {
 static readonly string local=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"WindowsVisionMcp");
 readonly Process process;
 ControlHost(Process p){process=p;}
 static string Script(){
    foreach(var root in new[]{AppContext.BaseDirectory,Path.Combine(AppContext.BaseDirectory,"..")}){
       var file=Path.GetFullPath(Path.Combine(root,"control","host.py"));
       if(File.Exists(file))return file;
    }
    throw new Exception("control/host.py is missing from this installation");
 }
 public static ControlHost Start(){
    var python=Environment.GetEnvironmentVariable("DEVICE_BRIDGE_PYTHON");
    if(string.IsNullOrEmpty(python))python=Path.Combine(local,"control","Scripts","python.exe");
    Require(File.Exists(python),"Control runtime is not installed. See INSTALL.md");
    var info=new ProcessStartInfo(python){
       UseShellExecute=false,CreateNoWindow=true,RedirectStandardInput=true,RedirectStandardOutput=true,RedirectStandardError=true,
       StandardInputEncoding=new UTF8Encoding(false),StandardOutputEncoding=Encoding.UTF8,ArgumentList={"-B","-u",Script()}
    };
    var p=Process.Start(info)??throw new Exception("Control host did not start");
    p.ErrorDataReceived+=(_,_)=>{};p.BeginErrorReadLine();
    return new ControlHost(p);
 }
 public bool Alive=>!process.HasExited;
 public JsonNode Call(string method,JsonObject args){
    string? line;
    try{
       process.StandardInput.WriteLine(new JsonObject{["method"]=method,["args"]=args.DeepClone()}.ToJsonString());
       process.StandardInput.Flush();
       line=Task.Run(()=>process.StandardOutput.ReadLine()).WaitAsync(TimeSpan.FromSeconds(180)).GetAwaiter().GetResult();
    }catch(Exception e) when(e is IOException or TimeoutException){line=null;}
    if(line==null){Dispose();throw new Exception("Control host ended. Look at the target before doing anything again");}
    var reply=JsonNode.Parse(line)!.AsObject();
    if(reply["error"]!=null)throw new Exception(reply["error"]!.ToString());
    return reply["result"]!;
 }
 public void Dispose(){
    try{process.StandardInput.Close();if(!process.WaitForExit(15000))process.Kill(true);}catch(Exception){}
 }
}

partial class Program {
 static ControlHost? control;
 static object ControlCommand(string name){
    if(control?.Alive!=true){
       Require(name is "control_drivers" or "control_open","No open session");
       control=ControlHost.Start();
    }
    if(name!="control_drivers"&&name!="control_close"&&name!="control_stop")DesktopSession();
    var result=control.Call(name,args);
    if(result is JsonObject o&&o["image"] is JsonNode image){
       picture=Convert.FromBase64String(image.GetValue<string>());
       o.Remove("image");
    }
    return result;
 }
}
