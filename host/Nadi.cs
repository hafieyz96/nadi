// The window of Nadi: one transparent WebView2 that is a widget, lyrics on the wallpaper, or a full screen.
// It also tells the engine what Windows plays, and gives the engine's orders to that player.
using System;
using System.Collections.Generic;
using System.Diagnostics;
using System.Drawing;
using System.IO;
using System.Linq;
using System.Runtime.InteropServices;
using System.Text;
using System.Threading;
using System.Threading.Tasks;
using System.Web.Script.Serialization;
using System.Windows.Forms;
using Microsoft.Web.WebView2.Core;
using Microsoft.Web.WebView2.WinForms;
using Microsoft.Win32;
using Windows.Media.Control;
[assembly: System.Reflection.AssemblyTitle("Nadi")]
[assembly: System.Reflection.AssemblyProduct("Nadi")]
[assembly: System.Reflection.AssemblyVersion("1.2.0.0")]

static class Win {
    [StructLayout(LayoutKind.Sequential)] public struct Blur { public int flags; public bool on; public IntPtr region; public bool max; }
    [StructLayout(LayoutKind.Sequential)] public struct Rect { public int l,t,r,b; }
    [DllImport("dwmapi")] public static extern int DwmEnableBlurBehindWindow(IntPtr h,ref Blur b);
    [DllImport("gdi32")] public static extern IntPtr CreateRectRgn(int a,int b,int c,int d);
    [DllImport("gdi32")] public static extern bool DeleteObject(IntPtr o);
    [DllImport("user32")] public static extern int GetWindowLong(IntPtr h,int i);
    [DllImport("user32")] public static extern int SetWindowLong(IntPtr h,int i,int v);
    [DllImport("user32")] public static extern bool SetWindowPos(IntPtr h,IntPtr after,int x,int y,int w,int t,uint flags);
    [DllImport("user32")] public static extern IntPtr GetWindow(IntPtr h,uint what);
    [DllImport("user32")] public static extern IntPtr GetTopWindow(IntPtr h);
    [DllImport("user32")] public static extern IntPtr GetForegroundWindow();
    [DllImport("user32",CharSet=CharSet.Unicode)] public static extern IntPtr FindWindowEx(IntPtr p,IntPtr after,string cls,string name);
    [DllImport("user32",CharSet=CharSet.Unicode)] public static extern int GetClassName(IntPtr h,StringBuilder s,int n);
    [DllImport("user32",CharSet=CharSet.Unicode)] public static extern int RegisterWindowMessage(string s);
    [DllImport("user32")] public static extern bool PostMessage(IntPtr h,int m,IntPtr w,IntPtr l);
    [DllImport("user32")] public static extern int GetDpiForWindow(IntPtr h);
    [DllImport("user32")] public static extern bool ReleaseCapture();
    [DllImport("user32")] public static extern bool IsIconic(IntPtr h);
    [DllImport("user32")] public static extern int GetWindowThreadProcessId(IntPtr h,out int process);
    [DllImport("user32")] public static extern short GetAsyncKeyState(int key);
    [DllImport("user32")] public static extern IntPtr SendMessage(IntPtr h,int m,IntPtr w,IntPtr l);
}

// The copy from the Microsoft Store. Windows gives it its own data folder and its own way to start with Windows.
static class Store {
    [DllImport("kernel32",CharSet=CharSet.Unicode)] static extern int GetCurrentPackageFullName(ref int length,StringBuilder name);
    public static readonly bool Inside=Look();
    static bool Look() {int n=0;return GetCurrentPackageFullName(ref n,null)!=15700;} // 15700: this program is not in a package.
    // The real path, so that Explorer finds the lyrics folder too.
    public static string Data() {return Windows.Storage.ApplicationData.Current.LocalFolder.Path;}
    static Windows.ApplicationModel.StartupTask Task_() {return Task.Run(()=>Media.Done(Windows.ApplicationModel.StartupTask.GetAsync("Nadi"))).Result;}
    static bool On(Windows.ApplicationModel.StartupTaskState s) {return s==Windows.ApplicationModel.StartupTaskState.Enabled||s.ToString()=="EnabledByPolicy";}
    public static bool Starts() {try{return On(Task_().State);}catch(Exception){return false;}}
    public static void Autostart() {
        try {
            var task=Task_();
            if(On(task.State)){task.Disable();return;}
            // Once turned off in Windows itself, only Windows can turn it on again.
            if(!On(Task.Run(()=>Media.Done(task.RequestEnableAsync())).Result))Process.Start("ms-settings:startupapps");
        } catch(Exception x) {MessageBox.Show("Windows did not change this.\n\n"+x.Message,"Nadi");}
    }
}

// Every browser on this PC, as Windows itself lists them: no browser has to be known by name.
static class Browsers {
    static Dictionary<string,string> names=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
    static DateTime read;static string last;
    static void Look() {
        var found=new Dictionary<string,string>(StringComparer.OrdinalIgnoreCase);
        foreach(var root in new[]{Registry.LocalMachine,Registry.CurrentUser})try{
            using(var all=root.OpenSubKey(@"SOFTWARE\RegisteredApplications")){
                if(all==null)continue;
                foreach(var name in all.GetValueNames())try{
                    using(var web=root.OpenSubKey(all.GetValue(name)+@"\URLAssociations")){
                        var kind=web==null?null:web.GetValue("http") as string;
                        if(string.IsNullOrEmpty(kind))continue;
                        // "Firefox-308046B0AF4A39CB" is the name of one installation.
                        var shown=System.Text.RegularExpressions.Regex.Replace(name,"-[0-9A-Fa-f]{16}$","");
                        using(var app=Registry.ClassesRoot.OpenSubKey(kind+@"\Application")){
                            var id=app==null?null:app.GetValue("AppUserModelId") as string;
                            if(!string.IsNullOrEmpty(id))found[id]=shown;
                        }
                        using(var open=Registry.ClassesRoot.OpenSubKey(kind+@"\shell\open\command")){
                            var line=open==null?null:open.GetValue(null) as string;
                            var exe=System.Text.RegularExpressions.Regex.Match(line??"",@"([^\\/""]+\.exe)",System.Text.RegularExpressions.RegexOptions.IgnoreCase);
                            if(exe.Success)found[exe.Value]=shown;
                        }
                    }
                }catch(Exception){}
            }
        }catch(Exception){}
        names=found;read=DateTime.UtcNow;
    }
    // The name of the browser, or "" for any other app. A browser adds its profile to its id: "Chrome.UserData.Profile1".
    public static string Name(string app) {
        if(string.IsNullOrEmpty(app))return "";
        // A browser that was installed while Nadi runs is seen when it starts to play.
        if(app!=last&&(DateTime.UtcNow-read).TotalSeconds>5)Look();
        last=app;
        string name;
        if(names.TryGetValue(app,out name)||names.TryGetValue(app.Substring(app.LastIndexOfAny(new[]{'\\','/'})+1),out name))return name;
        return names.Where(n=>app.StartsWith(n.Key+".",StringComparison.OrdinalIgnoreCase)).Select(n=>n.Value).FirstOrDefault()??"";
    }
}

// What Windows plays, from any browser or music app that tells Windows about it.
class Media {
    // For tests: follow this player only, so that a test never touches the music of the user.
    static readonly string ONLY=Environment.GetEnvironmentVariable("NADI_ONLY");
    GlobalSystemMediaTransportControlsSessionManager manager;
    GlobalSystemMediaTransportControlsSession chosen;
    // Some players tell their new position only seconds after a jump. Until then the asked position counts.
    double jumped;DateTimeOffset jumpedAt;string jumpedIn;
    readonly Dictionary<string,DateTime> since=new Dictionary<string,DateTime>();
    public static Task<T> Done<T>(Windows.Foundation.IAsyncOperation<T> op) {
        var t=new TaskCompletionSource<T>();
        op.Completed=(o,state)=>{try{t.TrySetResult(o.GetResults());}catch(Exception x){t.TrySetException(x);}};
        return t.Task;
    }
    public async Task Start() { manager=await Done(GlobalSystemMediaTransportControlsSessionManager.RequestAsync()); }
    static bool Plays(GlobalSystemMediaTransportControlsSession s) {
        var i=s.GetPlaybackInfo();
        return i!=null && i.PlaybackStatus==GlobalSystemMediaTransportControlsSessionPlaybackStatus.Playing;
    }
    // The player that started last. When nothing plays, the one that Nadi followed before.
    GlobalSystemMediaTransportControlsSession Choose() {
        var all=manager.GetSessions().Where(s=>ONLY==null||s.SourceAppUserModelId==ONLY).ToList();
        var playing=all.Where(Plays).ToList();
        var names=playing.Select(s=>s.SourceAppUserModelId).ToList();
        foreach(var gone in since.Keys.Where(k=>!names.Contains(k)).ToList())since.Remove(gone);
        foreach(var name in names)if(!since.ContainsKey(name))since[name]=DateTime.UtcNow;
        if(playing.Count>0)return playing.OrderByDescending(s=>since[s.SourceAppUserModelId]).First();
        var old=chosen==null?null:all.FirstOrDefault(s=>s.SourceAppUserModelId==chosen.SourceAppUserModelId);
        return old??(ONLY==null?manager.GetCurrentSession():all.FirstOrDefault());
    }
    public async Task<Dictionary<string,object>> Read() {
        var s=chosen=Choose();
        if(s==null)return null;
        var what=await Done(s.TryGetMediaPropertiesAsync());
        var time=s.GetTimelineProperties();
        var info=s.GetPlaybackInfo();
        if(what==null||info==null)return null;
        bool playing=info.PlaybackStatus==GlobalSystemMediaTransportControlsSessionPlaybackStatus.Playing;
        double rate=info.PlaybackRate??1,length=(time.EndTime-time.StartTime).TotalSeconds,at=(time.Position-time.StartTime).TotalSeconds;
        var now=DateTimeOffset.UtcNow;
        // Windows gives the position of the last change only.
        var known=time.LastUpdatedTime;
        if(jumpedIn!=null){
            if(jumpedIn==s.SourceAppUserModelId+what.Title&&known<jumpedAt&&(now-jumpedAt).TotalSeconds<12){at=jumped;known=jumpedAt;}
            else jumpedIn=null;
        }
        if(playing&&known.Year>2000)at+=Math.Max(0,(now-known).TotalSeconds)*rate;
        if(length>0)at=Math.Min(at,length);
        return new Dictionary<string,object>{{"app",s.SourceAppUserModelId},{"browser",Browsers.Name(s.SourceAppUserModelId)},{"title",what.Title},{"artist",what.Artist},{"album",what.AlbumTitle},
            {"playing",playing},{"rate",rate},{"pos",Math.Max(0,at)},{"duration",Math.Max(0,length)},{"seek",info.Controls.IsPlaybackPositionEnabled},
            {"stamp",(now-new DateTimeOffset(1970,1,1,0,0,0,TimeSpan.Zero)).TotalMilliseconds}};
    }
    public async Task Order(string what,double at) {
        var s=chosen;
        if(s==null)return;
        if(what=="toggle")await Done(s.TryTogglePlayPauseAsync());
        else if(what=="next")await Done(s.TrySkipNextAsync());
        else if(what=="previous")await Done(s.TrySkipPreviousAsync());
        else if(what=="seek"){
            var title=(await Done(s.TryGetMediaPropertiesAsync())).Title;
            var when=DateTimeOffset.UtcNow;
            if(await Done(s.TryChangePlaybackPositionAsync((long)(at*1e7)+s.GetTimelineProperties().StartTime.Ticks))){jumped=at;jumpedAt=when;jumpedIn=s.SourceAppUserModelId+title;}
        }
    }
}

// The engine runs beside this window and ends with it, because its input then ends.
class Engine {
    readonly JavaScriptSerializer json=new JavaScriptSerializer();
    Process proc;
    public event Action<int> Ready;
    public event Action<string,double> Order;
    public event Action Lost;
    public void Start(string data) {
        string home=AppDomain.CurrentDomain.BaseDirectory,exe=home+@"engine\engine.exe";
        // While developing there is no built engine yet.
        string python=Environment.GetEnvironmentVariable("NADI_PYTHON"),script=Environment.GetEnvironmentVariable("NADI_ENGINE");
        var start=python!=null&&script!=null?new ProcessStartInfo(python,"-u \""+script+"\""):new ProcessStartInfo(exe);
        start.UseShellExecute=false;start.CreateNoWindow=true;start.RedirectStandardInput=start.RedirectStandardOutput=true;
        start.EnvironmentVariables["NADI_DATA"]=data;
        var p=proc=new Process{StartInfo=start,EnableRaisingEvents=true};
        p.OutputDataReceived+=(s,e)=>{
            if(string.IsNullOrEmpty(e.Data)||p!=proc)return;
            Dictionary<string,object> m;
            try{m=json.Deserialize<Dictionary<string,object>>(e.Data);}catch(Exception){return;}
            if(m==null)return;
            if(m.ContainsKey("port"))Ready(Convert.ToInt32(m["port"]));
            else if(m.ContainsKey("do"))Order((string)m["do"],m.ContainsKey("at")?Convert.ToDouble(m["at"]):0);
        };
        p.Exited+=(s,e)=>{if(p==proc)Lost();};
        p.Start();p.BeginOutputReadLine();
    }
    public void Tell(Dictionary<string,object> media) {
        var p=proc;
        if(p==null)return;
        var line=Encoding.UTF8.GetBytes(json.Serialize(new Dictionary<string,object>{{"media",media}})+"\n");
        try{var pipe=p.StandardInput.BaseStream;pipe.Write(line,0,line.Length);pipe.Flush();}catch(IOException){}catch(InvalidOperationException){}
    }
    public void Stop() {
        var p=proc;proc=null;
        if(p==null)return;
        try{p.StandardInput.Close();if(!p.WaitForExit(2500))p.Kill();}catch(Exception){}
    }
}

class Settings {
    public string mode="widget";
    public bool top=false,told=false,follow=true;
    public double size=1;
    public Dictionary<string,int[]> places=new Dictionary<string,int[]>();
}

class Shell:Form {
    const int EX=-20,TOOL=0x80,APP=0x40000,LAYER=0x80000,THROUGH=0x20,NOACTIVATE=0x08000000;
    const uint STAY=0x1|0x2|0x10; // No move, no size, no focus.
    static readonly IntPtr TOPMOST=new IntPtr(-1),NORMAL=new IntPtr(-2),BOTTOM=new IntPtr(1);
    const string RUN=@"Software\Microsoft\Windows\CurrentVersion\Run";
    static int wake;
    readonly string data;
    readonly WebView2 view=new WebView2();
    readonly NotifyIcon tray=new NotifyIcon();
    readonly Engine engine=new Engine();
    readonly Media media=new Media();
    readonly System.Windows.Forms.Timer order=new System.Windows.Forms.Timer{Interval=400};
    readonly JavaScriptSerializer json=new JavaScriptSerializer();
    Settings set=new Settings();
    string back="widget",origin="";
    bool moving,raised,ending,placing;
    int failures;
    DateTime started;

    public Shell(string folder) {
        data=folder;
        try{set=json.Deserialize<Settings>(File.ReadAllText(data+@"\window.json"))??set;}catch(Exception){}
        if(set.places==null)set.places=new Dictionary<string,int[]>();
        if(set.mode!="desktop")set.mode="widget";
        if(!(set.size>=.5&&set.size<=2))set.size=1;
        Text="Nadi";FormBorderStyle=FormBorderStyle.None;StartPosition=FormStartPosition.Manual;AutoScaleMode=AutoScaleMode.None;
        Icon=Icon.ExtractAssociatedIcon(Application.ExecutablePath);
        view.Dock=DockStyle.Fill;Controls.Add(view);
        tray.Icon=Icon;tray.Text="Nadi";tray.Visible=true;
        tray.ContextMenuStrip=new ContextMenuStrip();
        tray.ContextMenuStrip.Opening+=(s,e)=>{e.Cancel=false;Fill(tray.ContextMenuStrip.Items);};
        tray.MouseDoubleClick+=(s,e)=>Go("widget");
        engine.Ready+=port=>Post(()=>Open(port));
        engine.Order+=(what,at)=>Post(async()=>{try{await media.Order(what,at);await Report();}catch(Exception){}});
        engine.Lost+=()=>Post(Recover);
        order.Tick+=(s,e)=>{Follow();Arrange();};
        Place();
    }
    void Post(Action what) {try{if(IsHandleCreated&&!ending)BeginInvoke(what);}catch(InvalidOperationException){}}
    void Save() {
        try{File.WriteAllText(data+@"\window.json",json.Serialize(set));}catch(IOException){}catch(UnauthorizedAccessException){}
    }

    // ---- the window itself
    protected override void OnHandleCreated(EventArgs e) {
        base.OnHandleCreated(e);
        // An empty blur region gives the window an alpha channel. Black without alpha is then clear.
        var region=Win.CreateRectRgn(0,0,-1,-1);
        var b=new Win.Blur{flags=3,on=true,region=region};
        Win.DwmEnableBlurBehindWindow(Handle,ref b);Win.DeleteObject(region);
    }
    protected override void OnPaintBackground(PaintEventArgs e) {e.Graphics.Clear(Color.Black);}
    protected override void WndProc(ref Message m) {
        if(m.Msg==wake&&wake!=0){Go(set.mode=="cinema"?"cinema":"widget");return;}
        if(m.Msg==0x2E0&&set.mode!="cinema"){ // Another scale: the monitor changed.
            var r=(Win.Rect)Marshal.PtrToStructure(m.LParam,typeof(Win.Rect));
            var size=Wanted((m.WParam.ToInt32()&0xFFFF)/96.0,Screen.FromRectangle(Rectangle.FromLTRB(r.l,r.t,r.r,r.b)).WorkingArea);
            Win.SetWindowPos(Handle,IntPtr.Zero,r.l,r.t,size.Width,size.Height,0x14);return;
        }
        base.WndProc(ref m);
    }
    protected override void OnMove(EventArgs e) {
        base.OnMove(e);
        if(!placing&&Visible&&set.mode!="cinema"&&WindowState==FormWindowState.Normal)set.places[set.mode]=new[]{Left,Top};
    }
    protected override void OnFormClosing(FormClosingEventArgs e) {
        // Closing from the taskbar only hides the widget. Exit is in the menu of the tray icon.
        if(!ending&&e.CloseReason==CloseReason.UserClosing){e.Cancel=true;Hide();return;}
        End();base.OnFormClosing(e);
    }
    void End() {
        if(ending)return;
        ending=true;order.Stop();tray.Visible=false;Save();engine.Stop();
    }
    Size Wanted(double scale,Rectangle area) {
        double w=set.mode=="desktop"?1152*set.size:720,h=set.mode=="desktop"?620*set.size:456;
        // On a screen that is too narrow for them, such as an upright one, the lyrics get smaller, so that no word is cut off.
        if(set.mode=="desktop")scale=Math.Min(scale,Math.Min(area.Width/w,area.Height/h));
        return new Size((int)Math.Round(w*scale),(int)Math.Round(h*scale));
    }
    void Place() {
        placing=true;
        try {
            if(set.mode=="cinema"){Bounds=Screen.FromControl(this).Bounds;return;}
            int[] at;
            bool known=set.places.TryGetValue(set.mode,out at)&&at!=null&&at.Length==2;
            var area=(known?Screen.FromPoint(new Point(at[0]+100,at[1]+60)):Screen.PrimaryScreen).WorkingArea;
            // First onto that monitor, because its scale decides the size.
            Location=known&&area.Contains(at[0]+100,at[1]+60)?new Point(at[0],at[1]):area.Location;
            var size=Wanted(IsHandleCreated?Win.GetDpiForWindow(Handle)/96.0:1,area);
            Size=size;
            if(!known||!area.IntersectsWith(Bounds)||!area.Contains(Left+100,Top+60))
                Location=new Point(area.Left+(area.Width-size.Width)/2,set.mode=="desktop"?area.Top+(area.Height-size.Height)/2:area.Bottom-size.Height-24);
        } finally {placing=false;}
    }
    void Go(string mode) {
        if(mode=="cinema"&&set.mode!="cinema")back=set.mode;
        if(mode=="back")mode=back;
        bool other=set.mode!=mode;
        set.mode=mode;moving=false;raised=false;
        if(other)Visible=false;
        Style();Place();
        Visible=true;
        if(WindowState==FormWindowState.Minimized)WindowState=FormWindowState.Normal;
        Arrange();
        if(mode!="desktop"){Activate();view.Focus();}
        order.Enabled=mode=="desktop";
        Send();Save();
        if(mode=="desktop"&&!set.told){
            set.told=true;
            tray.ShowBalloonTip(9000,"Lyrics are on your desktop","Right-click the Nadi icon near the clock to move them or to go back. Double-click it for the widget.",ToolTipIcon.None);
        }
    }
    // On the wallpaper the mouse goes through the words, so the icons below stay in reach.
    void Style() {
        bool desk=set.mode=="desktop";
        int style=Win.GetWindowLong(Handle,EX)&~(TOOL|APP|LAYER|THROUGH|NOACTIVATE);
        style|=desk?TOOL|NOACTIVATE|(moving?0:LAYER|THROUGH):APP;
        Win.SetWindowLong(Handle,EX,style);
    }
    static string Class(IntPtr h) {var s=new StringBuilder(64);Win.GetClassName(h,s,64);return s.ToString();}
    static bool Wallpaper(IntPtr h) {
        var c=Class(h);
        return (c=="WorkerW"||c=="Progman")&&Win.FindWindowEx(h,IntPtr.Zero,"SHELLDLL_DefView",null)!=IntPtr.Zero;
    }
    // Below all windows, but above the wallpaper. "Show desktop" lifts the wallpaper over everything, so follow it.
    void Arrange() {
        if(set.mode!="desktop"){
            Win.SetWindowPos(Handle,set.top&&set.mode=="widget"?TOPMOST:NORMAL,0,0,0,0,STAY);return;
        }
        if(moving){Win.SetWindowPos(Handle,TOPMOST,0,0,0,0,STAY);raised=true;return;}
        bool covered=false;
        for(var h=Win.GetTopWindow(IntPtr.Zero);h!=IntPtr.Zero&&h!=Handle;h=Win.GetWindow(h,2))if(Wallpaper(h)){covered=true;break;}
        if(covered){Win.SetWindowPos(Handle,TOPMOST,0,0,0,0,STAY);raised=true;}
        else if(!raised||!Wallpaper(Win.GetForegroundWindow())){
            if(raised)Win.SetWindowPos(Handle,NORMAL,0,0,0,0,STAY);
            Win.SetWindowPos(Handle,BOTTOM,0,0,0,0,STAY);raised=false;
        }
    }

    // Parts of Windows that come to the front for a moment: the taskbar, Start, Alt+Tab. They do not say which screen is in use.
    static readonly string[] PASSING={"Shell_TrayWnd","Shell_SecondaryTrayWnd","NotifyIconOverflowWindow","TopLevelWindowForOverflowXamlIsland",
        "XamlExplorerHostIslandWindow","MultitaskingViewFrame","ForegroundStaging","Windows.UI.Core.CoreWindow"};
    // The screen that is in use: the one with the active window, or where the wallpaper was clicked. Null when that is not clear.
    static Screen InUse() {
        // Asked every time, because Windows also tells of a click since the last question. Left and right button only.
        bool clicked=(Win.GetAsyncKeyState(1)|Win.GetAsyncKeyState(2))!=0;
        var h=Win.GetForegroundWindow();
        if(h==IntPtr.Zero||Win.IsIconic(h))return null;
        int process;Win.GetWindowThreadProcessId(h,out process);
        if(process==Process.GetCurrentProcess().Id)return null;
        var c=Class(h);
        // The wallpaper is one window over all screens.
        if(c=="WorkerW"||c=="Progman")return clicked?Screen.FromPoint(Cursor.Position):null;
        return PASSING.Contains(c)?null:Screen.FromHandle(h);
    }
    // The name of a screen's place for the lyrics. By where the screen is, because Windows can number the screens anew.
    static string Spot(Screen s) {var r=s.Bounds;return "desktop "+r.Left+","+r.Top+" "+r.Width+"x"+r.Height;}
    // The lyrics go to the screen in use. Every screen keeps its own place for them, as the middle of the window.
    void Follow() {
        if(!set.follow||set.mode!="desktop"||moving||!Visible||Screen.AllScreens.Length<2)return;
        var to=InUse();
        if(to==null)return;
        var middle=new Point(Left+Width/2,Top+Height/2);
        var from=Screen.FromPoint(middle);
        if(from.DeviceName==to.DeviceName)return;
        set.places[Spot(from)]=new[]{middle.X,middle.Y};
        Rectangle a=from.WorkingArea,b=to.WorkingArea;
        int[] at;
        bool known=set.places.TryGetValue(Spot(to),out at)&&at!=null&&at.Length==2&&b.Contains(at[0],at[1]);
        // A screen without a place gets the same spot in proportion.
        var spot=known?new Point(at[0],at[1]):new Point(b.Left+(int)((middle.X-a.Left)*(double)b.Width/a.Width),b.Top+(int)((middle.Y-a.Top)*(double)b.Height/a.Height));
        placing=true;
        try {
            // Twice, because the scale of the new screen decides the size, and Windows tells it only there.
            for(int i=0;i<2;i++){
                var size=Wanted(Win.GetDpiForWindow(Handle)/96.0,b);
                int x=spot.X-size.Width/2,y=spot.Y-size.Height/2;
                if(!known){x=Inside(x,size.Width,b.Left,b.Width);y=Inside(y,size.Height,b.Top,b.Height);}
                Bounds=new Rectangle(x,y,size.Width,size.Height);
            }
        } finally {placing=false;}
        set.places["desktop"]=new[]{Left,Top};
    }
    static int Inside(int at,int size,int start,int room) {
        return size>=room?start+(room-size)/2:Math.Max(start,Math.Min(at,start+room-size));
    }

    // ---- the menu of the tray icon
    void Add(ToolStripItemCollection to,string text,Action what,bool check=false) {
        to.Add(new ToolStripMenuItem(text,null,(s,e)=>what()){Checked=check});
    }
    void Fill(ToolStripItemCollection m) {
        m.Clear();
        Add(m,"Widget",()=>Go("widget"),Visible&&set.mode=="widget");
        Add(m,"Lyrics on the desktop",()=>Go("desktop"),Visible&&set.mode=="desktop");
        Add(m,"Cinema",()=>Go("cinema"),Visible&&set.mode=="cinema");
        Add(m,"Hide",Hide);
        m.Add(new ToolStripSeparator());
        if(set.mode=="desktop"){
            Add(m,"Move the lyrics",()=>Shift(!moving),moving);
            if(Screen.AllScreens.Length>1)Add(m,"Follow the screen I use",()=>{set.follow=!set.follow;Save();},set.follow);
            var sizes=new ToolStripMenuItem("Size of the lyrics");m.Add(sizes);
            foreach(var p in new[]{new KeyValuePair<string,double>("Small",.7),new KeyValuePair<string,double>("Normal",1),new KeyValuePair<string,double>("Large",1.35)}){
                var v=p.Value;Add(sizes.DropDownItems,p.Key,()=>{set.size=v;Resize_();},Math.Abs(set.size-v)<.01);}
        } else Add(m,"Always on top",()=>Pin(!set.top),set.top);
        m.Add(new ToolStripSeparator());
        Add(m,"Play or pause",()=>Player("toggle"));
        Add(m,"Next",()=>Player("next"));
        Add(m,"Previous",()=>Player("previous"));
        m.Add(new ToolStripSeparator());
        Add(m,"Folder for my own lyrics",()=>Process.Start("explorer.exe","\""+data+"\\Library\""));
        Add(m,"Start with Windows",Autostart,Starts());
        Add(m,"Exit",()=>{End();Close();});
    }
    async void Player(string what) {try{await media.Order(what,0);}catch(Exception){}}
    void Pin(bool on) {set.top=on;Arrange();Send();Save();}
    void Shift(bool on) {moving=on;if(!on&&set.mode=="desktop")Resize_();Style();Arrange();Send();Save();}
    void Resize_() {
        var middle=new Point(Left+Width/2,Top+Height/2);var size=Wanted(Win.GetDpiForWindow(Handle)/96.0,Screen.FromPoint(middle).WorkingArea);
        Bounds=new Rectangle(middle.X-size.Width/2,middle.Y-size.Height/2,size.Width,size.Height);Save();
    }
    static bool Starts() {if(Store.Inside)return Store.Starts();using(var k=Registry.CurrentUser.OpenSubKey(RUN))return k!=null&&k.GetValue("Nadi")!=null;}
    static void Autostart() {
        if(Store.Inside){Store.Autostart();return;}
        using(var k=Registry.CurrentUser.CreateSubKey(RUN))
            if(k.GetValue("Nadi")!=null)k.DeleteValue("Nadi");else k.SetValue("Nadi","\""+Application.ExecutablePath+"\"");
    }

    // ---- the page
    protected override async void OnShown(EventArgs e) {
        base.OnShown(e);
        Style();Place();Arrange();order.Enabled=set.mode=="desktop";
        try {
            var env=await CoreWebView2Environment.CreateAsync(null,data+@"\WebView");
            await view.EnsureCoreWebView2Async(env);
        } catch(WebView2RuntimeNotFoundException) {
            MessageBox.Show("Nadi needs Microsoft Edge WebView2, which is part of Windows 11.\n\nInstall the \"Evergreen Bootstrapper\" from developer.microsoft.com/microsoft-edge/webview2 and start Nadi again.","Nadi");
            End();Close();return;
        }
        view.DefaultBackgroundColor=Color.Transparent;
        var o=view.CoreWebView2.Settings;
        o.AreDefaultContextMenusEnabled=o.IsStatusBarEnabled=o.IsZoomControlEnabled=o.AreBrowserAcceleratorKeysEnabled=false;
        o.IsPasswordAutosaveEnabled=o.IsGeneralAutofillEnabled=false;
        o.AreDevToolsEnabled=Environment.GetEnvironmentVariable("NADI_ENGINE")!=null;
        // Only our own page is ever shown here.
        view.CoreWebView2.NavigationStarting+=(s,a)=>{if(origin==""||!a.Uri.StartsWith(origin))a.Cancel=true;};
        view.CoreWebView2.NewWindowRequested+=(s,a)=>a.Handled=true;
        view.CoreWebView2.PermissionRequested+=(s,a)=>a.State=CoreWebView2PermissionState.Deny;
        view.CoreWebView2.NavigationCompleted+=(s,a)=>Send();
        view.CoreWebView2.ProcessFailed+=(s,a)=>{if(a.ProcessFailedKind==CoreWebView2ProcessFailedKind.RenderProcessExited)Post(()=>view.CoreWebView2.Reload());};
        view.CoreWebView2.WebMessageReceived+=(s,a)=>{
            if(origin==""||!a.Source.StartsWith(origin))return;
            string m;try{m=a.TryGetWebMessageAsString();}catch(ArgumentException){return;}
            if(m=="widget"||m=="desktop"||m=="cinema"||m=="back")Post(()=>Go(m));
            else if(m=="hide")Hide();
            else if(m=="top")Pin(!set.top);
            else if(m=="done")Shift(false);
            else if(m=="drag"&&set.mode!="cinema")Post(()=>{Win.ReleaseCapture();Win.SendMessage(Handle,0xA1,new IntPtr(2),IntPtr.Zero);Save();});
        };
        Launch();
        try{await media.Start();}catch(Exception){}
        while(!ending){
            await Report();
            await Task.Delay(350);
        }
    }
    async Task Report() {
        Dictionary<string,object> now=null;
        try{now=await media.Read();}catch(Exception){} // The player closed between two questions.
        engine.Tell(now);
    }
    void Launch() {
        started=DateTime.UtcNow;
        try{engine.Start(data);}catch(Exception x){MessageBox.Show("Nadi could not start its engine.\n\n"+x.Message,"Nadi");End();Close();}
    }
    void Recover() {
        failures=(DateTime.UtcNow-started).TotalSeconds>60?1:failures+1;
        if(failures<4){Launch();return;}
        MessageBox.Show("The engine of Nadi stopped several times. Details are in\n"+data+@"\error.log","Nadi");
        End();Close();
    }
    void Open(int port) {
        origin="http://127.0.0.1:"+port+"/";
        view.CoreWebView2.Navigate(origin+"?view="+set.mode);
    }
    void Send() {
        if(view.CoreWebView2!=null&&origin!="")view.CoreWebView2.PostWebMessageAsString(set.mode+(moving?" moving":"")+(set.top?" top":""));
    }

    // Only an installed copy removes itself. Saved lyrics and settings stay.
    static void Uninstall() {
        string home=AppDomain.CurrentDomain.BaseDirectory.TrimEnd('\\');
        string installed=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData)+@"\Programs\Nadi";
        if(!string.Equals(home,installed,StringComparison.OrdinalIgnoreCase))return;
        if(MessageBox.Show("Remove Nadi from this PC?\n\nSaved lyrics and settings stay in %LOCALAPPDATA%\\NadiApp.","Nadi",MessageBoxButtons.OKCancel)!=DialogResult.OK)return;
        int me=Process.GetCurrentProcess().Id;
        foreach(var p in Process.GetProcessesByName("Nadi"))
            try{if(p.Id!=me&&string.Equals(p.MainModule.FileName,Application.ExecutablePath,StringComparison.OrdinalIgnoreCase)){p.Kill();p.WaitForExit(4000);}}catch(Exception){}
        foreach(var f in new[]{Environment.SpecialFolder.Programs,Environment.SpecialFolder.DesktopDirectory})File.Delete(Environment.GetFolderPath(f)+@"\Nadi.lnk");
        using(var k=Registry.CurrentUser.OpenSubKey(RUN,true))if(k!=null)k.DeleteValue("Nadi",false);
        Registry.CurrentUser.DeleteSubKeyTree(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\Nadi",false);
        // This file is in use until the process ends.
        Process.Start(new ProcessStartInfo("cmd.exe","/c ping -n 4 127.0.0.1 >nul & rmdir /s /q \""+installed+"\""){CreateNoWindow=true,UseShellExecute=false,WorkingDirectory=Path.GetTempPath()});
    }
    [STAThread] static void Main(string[] args) {
        if(args.Length==1&&args[0]=="--uninstall"){Uninstall();return;}
        bool first;
        string data=Environment.GetEnvironmentVariable("NADI_DATA")??(Store.Inside?Store.Data():null)??Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData)+@"\NadiApp";
        // One Nadi for each data folder.
        string id="Nadi-"+data.ToLowerInvariant().Replace('\\','/');
        wake=Win.RegisterWindowMessage(id);
        using(new Mutex(true,"Local\\"+id,out first)){
            if(!first){Win.PostMessage(new IntPtr(0xFFFF),wake,IntPtr.Zero,IntPtr.Zero);return;}
            Directory.CreateDirectory(data);
            Application.EnableVisualStyles();
            Application.Run(new Shell(data));
        }
    }
}
