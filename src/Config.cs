using System.IO;
using System.Text;
using System.Text.Json;
using System.Text.Json.Nodes;

// Explicit, opt-in configuration. Never called from the MCP request loop.
static class Config {
 const string Name="device-bridge";
 static readonly JsonDocumentOptions opts=new(){CommentHandling=JsonCommentHandling.Skip,AllowTrailingCommas=true};
 static string Home=>Environment.GetFolderPath(Environment.SpecialFolder.UserProfile);
 static string Roam=>Environment.GetFolderPath(Environment.SpecialFolder.ApplicationData);
 static string Env(string key,string fallback)=>Environment.GetEnvironmentVariable(key) is string s&&s.Length>0?s:fallback;
 static string Either(string path){
    if(File.Exists(path)&&File.Exists(path+"c"))throw new Exception("Multiple configs. Choose --file.");
    return File.Exists(path+"c")?path+"c":path;
 }
 static string FileFor(string client)=>client switch{
   "cursor"=>Path.Combine(Home,".cursor","mcp.json"),
   "claude-desktop"=>Path.Combine(Roam,"Claude","claude_desktop_config.json"),
   "claude-code"=>Path.Combine(Env("CLAUDE_CONFIG_DIR",Home),".claude.json"),
   "vscode"=>Path.Combine(Roam,"Code","User","mcp.json"),
   "copilot"=>Path.Combine(Env("COPILOT_HOME",Path.Combine(Home,".copilot")),"mcp-config.json"),
   "windsurf"=>Path.Combine(Home,".codeium","windsurf","mcp_config.json"),
   "gemini"=>Path.Combine(Home,".gemini","settings.json"),
   "opencode" or "opencode-v1"=>Env("OPENCODE_CONFIG",Either(Path.Combine(Env("OPENCODE_CONFIG_DIR",Path.Combine(Env("XDG_CONFIG_HOME",Path.Combine(Home,".config")),"opencode")),"opencode.json"))),
   "cline"=>Path.Combine(Roam,"Code","User","globalStorage","saoudrizwan.claude-dev","settings","cline_mcp_settings.json"),
   "cline-cli"=>Env("CLINE_MCP_SETTINGS_PATH",Path.Combine(Home,".cline","data","settings","cline_mcp_settings.json")),
   "generic"=>"",
   _=>throw new Exception("Choose cursor, claude-code, claude-desktop, vscode, copilot, windsurf, gemini, cline, cline-cli, opencode, opencode-v1 or generic.")
 };
 static byte[] Insert(byte[] src,string[] path,JsonObject entry){
    using var parsed=JsonDocument.Parse(src,opts);
    var node=parsed.RootElement;
    int i=0;
    // Walk only the keys we own and insert before the first sibling. Preserve
    // comments, formatting, paths, and opaque numeric values outside this entry.
    var reader=new Utf8JsonReader(src,new JsonReaderOptions{CommentHandling=JsonCommentHandling.Skip,AllowTrailingCommas=true});
    if(!reader.Read())throw new Exception("Empty configuration");
    while(i<path.Length){
        if(node.ValueKind!=JsonValueKind.Object)throw new Exception("Expected a configuration object");
        var hits=node.EnumerateObject().Where(p=>p.NameEquals(path[i])).ToArray();
        if(hits.Length==0)break;
        if(hits.Length!=1)throw new Exception("Duplicate config key "+path[i]);
        while(reader.Read()&&reader.TokenType==JsonTokenType.PropertyName){
           var found=reader.GetString()==path[i];
           reader.Read();if(found)break;reader.Skip();
        }
        node=hits[0].Value;i++;
    }
    if(i==path.Length){
       if(JsonNode.DeepEquals(JsonNode.Parse(node.GetRawText(),null,opts),entry))return src;
       throw new Exception("Existing device-bridge entry differs. Preserve it; compare with preview.");
    }
    var offset=(int)reader.BytesConsumed;
    JsonNode data=entry;
    for(int j=path.Length-1;j>i;j--)data=new JsonObject{[path[j]]=data};
    var add=Encoding.UTF8.GetBytes("\n"+new string(' ',(i+1)*2)+JsonSerializer.Serialize(path[i])+": "+data.ToJsonString()+(node.EnumerateObject().Any()?",":"")+"\n");
    byte[] updated=[..src.AsSpan(0,offset),..add,..src.AsSpan(offset)];
    using var check=JsonDocument.Parse(updated,opts);
    var result=check.RootElement;
    foreach(var key in path)result=result.GetProperty(key);
    if(!JsonNode.DeepEquals(JsonNode.Parse(result.GetRawText()),entry))throw new Exception("Config verification failed");
    return updated;
 }
 public static int Run(string[] args){
    try{
       var name=args.Length>=2?args[1].ToLowerInvariant():"";
       var file=FileFor(name);var apply=false;
       for(int i=2;i<args.Length;i++){
          if(args[i]=="--apply")apply=true;
          else if(args[i]=="--file"&&i+1<args.Length)file=args[++i];
          else throw new Exception("Expected [--file PATH] [--apply]");
       }
       var exe=Environment.ProcessPath!;
       if(Path.GetFileName(exe).Equals("dotnet.exe",StringComparison.OrdinalIgnoreCase))throw new Exception("Run the executable directly.");
       string[] path=name switch{"vscode"=>["servers",Name],"opencode"=>["mcp","servers",Name],"opencode-v1"=>["mcp",Name],_=>["mcpServers",Name]};
       JsonObject entry=name switch{
         "opencode" or "opencode-v1"=>new(){["type"]="local",["command"]=new JsonArray(exe)},
         "vscode" or "claude-code"=>new(){["type"]="stdio",["command"]=exe,["args"]=new JsonArray()},
         "copilot"=>new(){["type"]="local",["command"]=exe,["args"]=new JsonArray(),["tools"]=new JsonArray("*")},
         _=>new(){["command"]=exe,["args"]=new JsonArray()}
       };
       if(!apply){
          var node=entry;
          foreach(var key in path.Reverse())node=new JsonObject{[key]=node};
          Console.WriteLine(node.ToJsonString(new JsonSerializerOptions{WriteIndented=true}));return 0;
       }
       if(string.IsNullOrWhiteSpace(file)||Path.GetExtension(file).ToLowerInvariant() is not (".json" or ".jsonc"))throw new Exception("Select a .json or .jsonc file");
       file=Path.GetFullPath(file);
       var exists=File.Exists(file);
       var initial=exists?File.ReadAllBytes(file):"{}"u8.ToArray();
       var bom=initial.AsSpan().StartsWith(Encoding.UTF8.Preamble);
       var src=bom?initial[3..]:initial;
       var result=Insert(src,path,entry);
       if(ReferenceEquals(src,result)){Console.WriteLine("Already installed: "+file);return 0;}
       var dir=Path.GetDirectoryName(file)!;
       Directory.CreateDirectory(dir);
       var scratch=Path.Combine(dir,Path.GetRandomFileName());
       try{
          File.WriteAllBytes(scratch,bom?[..Encoding.UTF8.Preamble,..result]:result);
          if(exists){
             if(!File.ReadAllBytes(file).SequenceEqual(initial))throw new Exception("Concurrent change, canceled");
             var backup=file+".device-bridge."+DateTime.UtcNow.ToString("yyyyMMddHHmmssffff")+".bak";
             File.Replace(scratch,file,backup);
             Console.WriteLine("Backup: "+backup);
          }else File.Move(scratch,file);
       }finally{if(File.Exists(scratch))File.Delete(scratch);}
       Console.WriteLine("Installed: "+file);return 0;
    }catch(Exception ex){Console.Error.WriteLine(ex.Message);return 1;}
 }
}

