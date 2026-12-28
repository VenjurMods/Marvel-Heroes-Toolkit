using System;
using System.IO;
using System.Linq;
using System.Text;
using System.Drawing;
using System.Collections.Generic;
using System.Windows.Forms;
using System.Web.Script.Serialization;
using System.Diagnostics;
using System.Threading.Tasks;
using System.Reflection;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
[assembly: AssemblyTitle("Marvel Heroes Toolkit")]
[assembly: AssemblyVersion("2.5.0.4")]
[assembly: AssemblyInformationalVersion("2.5.0")]
[assembly: AssemblyCompany("VenjurMods / community release")]
sealed class Toolkit:Form {
    readonly WebView2 web=new WebView2();
    readonly JavaScriptSerializer json=new JavaScriptSerializer { MaxJsonLength=16777216 };
    readonly string runtime=Path.Combine(AppDomain.CurrentDomain.BaseDirectory,"Runtime");
    readonly HashSet<string> outputs=new HashSet<string>();
    readonly ThemeStore themes=new ThemeStore(Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MarvelHeroesToolkit"));
    bool busy;
    Toolkit(){
        Text="Marvel Heroes Toolkit";
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        StartPosition=FormStartPosition.CenterScreen;
        BackColor=themes.Read()=="C"?Color.FromArgb(40,40,40):Color.Black;
        float scale;
        using(Graphics g=CreateGraphics())scale=g.DpiX/96f;
        var area=Screen.FromControl(this).WorkingArea;
        MinimumSize=new Size(Math.Min(area.Width,(int)(720*scale)),Math.Min(area.Height,(int)(575*scale)));
        Size=new Size(Math.Min(area.Width,(int)(1090*scale)),Math.Min(area.Height,(int)(800*scale)));
        web.DefaultBackgroundColor=BackColor;web.Dock=DockStyle.Fill;Controls.Add(web);
        Shown+=async(s,e)=>await Start();
        FormClosing+=(s,e)=>{if(busy)e.Cancel=true;};
    }
    async Task Start(){
        try{
            string profile=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"MarvelHeroesToolkit","View");
            var env=await CoreWebView2Environment.CreateAsync(null,profile);
            await web.EnsureCoreWebView2Async(env);
            var core=web.CoreWebView2;
            web.AllowExternalDrop=true;
            core.Settings.AreDefaultContextMenusEnabled=false;
            core.Settings.AreDevToolsEnabled=false;
            core.Settings.IsStatusBarEnabled=false;
            core.Settings.AreHostObjectsAllowed=false;
            core.NewWindowRequested+=(s,e)=>e.Handled=true;
            core.NavigationStarting+=(s,e)=>{if(e.Uri!="about:blank"&&!e.Uri.StartsWith("data:text/html",StringComparison.OrdinalIgnoreCase))e.Cancel=true;};
            core.WebMessageReceived+=Receive;
            using(var r=new StreamReader(Assembly.GetExecutingAssembly().GetManifestResourceStream("app.html"),Encoding.UTF8))
                core.NavigateToString(themes.Apply(r.ReadToEnd()));
        }catch(Exception ex){
            MessageBox.Show(this,"The toolkit could not open its window. Check that Microsoft Edge WebView2 Runtime is installed and the whole ZIP is extracted.\n\n"+ex.Message,Text);
            Close();
        }
    }
    void Send(object obj){web.CoreWebView2.PostWebMessageAsJson(json.Serialize(obj));}
    void Receive(object sender,CoreWebView2WebMessageReceivedEventArgs e){
        if(busy)return;
        try{
            var q=json.Deserialize<Dictionary<string,object>>(e.WebMessageAsJson);
            if((string)q["action"]=="drop"){
                string[] paths=e.AdditionalObjects.OfType<CoreWebView2File>().Select(x=>x.Path).ToArray();
                if(paths.Length==0) throw new Exception("Use Browse to select local files.");
                Send(new {picked=paths,slot=q["slot"]});return;
            }
            busy=true;
            BeginInvoke(new Action(async()=>{try{await ProcessRequest(q);}catch(Exception ex){Send(new {error=ex.Message});}finally{busy=false;}}));
        }catch(Exception ex){busy=false;Send(new {error=ex.Message});}
    }
    async Task ProcessRequest(Dictionary<string,object> q){
        string action=(string)q["action"],mode=(string)q["mode"];
        if(action=="theme"){
            string theme=(string)q["theme"];
            try {
                themes.Write(theme);
                Send(new {theme=theme});
            } catch(Exception) {
                Send(new {themeError="Theme applied for this session only. Could not save your preference."});
            }
            return;
        }
        if(action=="folder"){
            var saved=(string)q["saved"];
            if(outputs.Contains(saved)&&File.Exists(saved))Process.Start("explorer.exe","/select,\""+saved+"\"");
            Send(new {cancel=true});return;
        }
        if(action=="pick"){
            string kind=(string)q["kind"];
            using(var d=new OpenFileDialog()){
                d.Title=kind=="json"?"Select account exports":"Select an offline database";
                d.Filter=kind=="json"?"Account JSON (*.json)|*.json":kind=="both"?"Account files|*.json;*.db":"SQLite database (*.db)|*.db";
                d.Multiselect=mode=="convert";d.RestoreDirectory=true;
                if(d.ShowDialog(this)==DialogResult.OK)Send(new {picked=d.FileNames,slot=q["slot"]});
                else Send(new {cancel=true});
            }
            return;
        }
        q.Remove("dest");q.Remove("overwrite");
        if(action=="save"){
            bool export=mode=="export";
            using(var d=new SaveFileDialog()){
                d.FileName=export?"Account.json":"Account.db";
                d.DefaultExt=export?"json":"db";d.AddExtension=true;d.OverwritePrompt=false;
                d.Title=export?"Save account JSON":"Save database";
                d.Filter=export?"Account JSON (*.json)|*.json":"SQLite database (*.db)|*.db";
                d.RestoreDirectory=true;
                if(d.ShowDialog(this)!=DialogResult.OK){Send(new {cancel=true});return;}
                bool exists=File.Exists(d.FileName);
                if(exists&&MessageBox.Show(this,(mode=="convert"?"This will replace the entire database with the selected JSON accounts. Existing accounts outside this batch will only remain in the backup.\n\n":"")+"Replace this existing file?\n\n"+d.FileName+
                    "\n\nA verified .bak copy will be kept beside it. Close the server first.","Confirm replacement",
                    MessageBoxButtons.YesNo,MessageBoxIcon.Warning,MessageBoxDefaultButton.Button2)!=DialogResult.Yes){
                    Send(new {cancel=true});return;}
                q["dest"]=d.FileName;q["overwrite"]=exists;
            }
        }
        var result=await RunEngine(json.Serialize(q));
        if(result.ContainsKey("saved"))outputs.Add((string)result["saved"]);
        Send(result);
    }
    async Task<Dictionary<string,object>> RunEngine(string data){
        var pi=new ProcessStartInfo{
            FileName=Path.Combine(runtime,"python.exe"),WorkingDirectory=runtime,
            Arguments="-I -B -X utf8 -m desktop",UseShellExecute=false,CreateNoWindow=true,
            RedirectStandardInput=true,RedirectStandardOutput=true,RedirectStandardError=true,
            StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8};
        using(var p=Process.Start(pi)){
            var output=p.StandardOutput.ReadToEndAsync();var errors=p.StandardError.ReadToEndAsync();
            var bytes=Encoding.UTF8.GetBytes(data);
            await p.StandardInput.BaseStream.WriteAsync(bytes,0,bytes.Length);
            p.StandardInput.BaseStream.Close();
            await Task.Run(()=>p.WaitForExit());
            string result=await output,err=await errors;
            if(p.ExitCode!=0||String.IsNullOrWhiteSpace(result))throw new Exception("Runtime error. Extract all files together.\n"+err);
            return json.Deserialize<Dictionary<string,object>>(result);
        }
    }
    [STAThread] static void Main(){
        Application.EnableVisualStyles();
        Application.SetCompatibleTextRenderingDefault(false);
        Application.Run(new Toolkit());
    }
}
