using Microsoft.Win32;
using System.IO;
using System.Diagnostics;
using System.Text;
using System.Text.Json;
using System.Security.Cryptography;

static class BrowserSetup {
 public static int Run(string[] argv){
  try{
    Console.OutputEncoding=new UTF8Encoding(false);
    if(argv.Length is <2 or >3||argv[1] is not ("edge" or "chrome")||argv.Length==3&&argv[2] is not ("--guide" or "--plan"))
        throw new Exception("Usage: --install-browser edge|chrome [--guide|--plan]");
    string browser=argv[1],app="org.windowsvision."+browser;
    bool edge=browser=="edge";
    string vendor=edge?@"Microsoft\Edge":@"Google\Chrome";
    string browserExe=edge?"msedge.exe":"chrome.exe";
    string key=@"Software\"+vendor+@"\NativeMessagingHosts\"+app;
    var self=Environment.ProcessPath!;
    if(!Path.GetFileName(self).Equals("WindowsVision.exe",StringComparison.OrdinalIgnoreCase)||File.Exists(Path.Combine(AppContext.BaseDirectory,"WindowsVision.dll")))
        throw new Exception("Use the portable WindowsVision.exe.");
    var root=AppContext.BaseDirectory;
    if(!Directory.Exists(Path.Combine(root,"Edge")))root=Path.GetFullPath(Path.Combine(root,"..",".."));
    string source=Path.Combine(root,"Edge");
    var manifest=JsonDocument.Parse(File.ReadAllText(Path.Combine(source,"manifest.json"))).RootElement;
    var id=string.Concat(Convert.ToHexString(SHA256.HashData(Convert.FromBase64String(manifest.GetProperty("key").GetString()!)))[..32].Select(c=>(char)('a'+Convert.ToInt32(c.ToString(),16))));
    if(Bridge.Origin!="chrome-extension://"+id+"/")throw new Exception("Unexpected extension identity.");
    var assets=new[]{"manifest.json","worker.js","page.js","editor.js"};
    if(assets.Any(f=>!File.Exists(Path.Combine(source,f))))throw new Exception("Missing extension files.");
    string data=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"WindowsVisionMcp");
    using var binary=File.OpenRead(self);var fullVersion=Convert.ToHexString(SHA256.HashData(binary))[..16];
    string host=Path.Combine(data,"Native",fullVersion,browser);
    string installed=Path.Combine(host,"WindowsVision.exe");
    string settings=Path.Combine(host,app+".json");
    string ext=File.Exists(Path.Combine(root,".agents","plugins","marketplace.json"))?source:Path.Combine(data,"BrowserExtension");
    var spec=new {name=app,description="Windows Vision local browser bridge",path=installed,type="stdio",allowed_origins=new[]{Bridge.Origin}};
    if(argv.Contains("--plan")){
       Console.WriteLine(JsonSerializer.Serialize(new{browser,key,settings,source,ext,spec}));return 0;
    }
    using(var existing=Registry.CurrentUser.OpenSubKey(key)){
       if(existing?.GetValue("") is string previous&&!Path.GetFullPath(previous).StartsWith(Path.Combine(data,"Native")+Path.DirectorySeparatorChar,StringComparison.OrdinalIgnoreCase))
          throw new Exception("A different host is registered. No change made.");
    }
    Directory.CreateDirectory(host);Directory.CreateDirectory(ext);
    if(!File.Exists(installed))File.Copy(self,installed);
    using(var exe=File.OpenRead(installed)){
      if(!Convert.ToHexString(SHA256.HashData(exe)).StartsWith(fullVersion))throw new IOException("Host verification failed.");
    }
    foreach(string f in assets){
       var from=Path.Combine(source,f);var dest=Path.Combine(ext,f);
       if(!from.Equals(dest,StringComparison.OrdinalIgnoreCase))File.Copy(from,dest,true);
    }
    File.WriteAllText(settings,JsonSerializer.Serialize(spec),new UTF8Encoding(false));
    using(var reg=Registry.CurrentUser.CreateSubKey(key)){reg.SetValue("",settings,RegistryValueKind.String);}
    Console.WriteLine("本机连接已注册到当前用户。扩展目录为 "+ext);
    if(!argv.Contains("--guide"))return 0;
    var page=browser+"://extensions/";
    Console.WriteLine("在 "+page+" 打开开发人员模式，选择“加载解压缩的扩展”，选中上面显示的扩展目录。");
    Console.WriteLine("已加载相同版本时无需重装。如从原开发目录更新，请在已有扩展卡片点“重新加载”。");
    Console.WriteLine("只有扩展显示 ON 并成功连接后，后台标签页工具才能使用。");
    // These windows only open when the user explicitly starts the desktop guide.
    var folders=new[]{Environment.SpecialFolder.ProgramFiles,Environment.SpecialFolder.ProgramFilesX86,Environment.SpecialFolder.LocalApplicationData};
    var path=folders.Select(f=>Path.Combine(Environment.GetFolderPath(f),vendor,"Application",browserExe)).FirstOrDefault(File.Exists);
    if(path!=null)Process.Start(new ProcessStartInfo(path){UseShellExecute=false,ArgumentList={page}});
    else Console.WriteLine("未找到目标浏览器，请在已安装的浏览器中手动打开管理页。");
    Process.Start(new ProcessStartInfo("explorer.exe"){UseShellExecute=false,Arguments="/select,\""+ext+"\""});
    return 0;
  }catch(Exception e){Console.Error.WriteLine(e.Message);return 1;}
 }
}
