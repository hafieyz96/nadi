// Installs Nadi for this user, without administrator rights. The program files are inside this file as app.zip.
using System;
using System.Diagnostics;
using System.IO;
using System.IO.Compression;
using System.Linq;
using System.Reflection;
using System.Windows.Forms;
using Microsoft.Win32;
[assembly: AssemblyTitle("Nadi Setup")]
[assembly: AssemblyProduct("Nadi")]
[assembly: AssemblyVersion("1.1.0.0")]
class Setup {
    const string VIEW=@"Microsoft\EdgeUpdate\Clients\{F3017226-FE2A-4295-8BDF-00C3A9A7E4C5}";
    static bool HasWebView() {
        foreach(var path in new[]{@"HKEY_LOCAL_MACHINE\SOFTWARE\WOW6432Node\"+VIEW,@"HKEY_LOCAL_MACHINE\SOFTWARE\"+VIEW,@"HKEY_CURRENT_USER\Software\"+VIEW}){
            var v=Registry.GetValue(path,"pv",null) as string;
            if(!string.IsNullOrEmpty(v)&&v!="0.0.0.0")return true;
        }
        return false;
    }
    static void Unpack(string to) {
        // Only a folder that is empty or already holds Nadi is replaced.
        if(Directory.Exists(to)&&Directory.EnumerateFileSystemEntries(to).Any()&&!File.Exists(to+@"\Nadi.exe"))throw new IOException("This folder holds other files: "+to);
        foreach(var p in Process.GetProcessesByName("Nadi"))
            try{if(string.Equals(p.MainModule.FileName,to+@"\Nadi.exe",StringComparison.OrdinalIgnoreCase)){p.Kill();p.WaitForExit(4000);}}catch(Exception){}
        // The helpers end by themselves after that. Their files cannot be replaced before they are gone.
        foreach(var name in new[]{"engine","Spectrum"})foreach(var p in Process.GetProcessesByName(name))
            try{if(p.MainModule.FileName.StartsWith(to+@"\",StringComparison.OrdinalIgnoreCase)&&!p.WaitForExit(4000)){p.Kill();p.WaitForExit(4000);}}catch(Exception){}
        for(int i=0;Directory.Exists(to+@"\engine");i++)
            try{Directory.Delete(to+@"\engine",true);}
            catch(Exception x){if(i>=20||!(x is IOException||x is UnauthorizedAccessException))throw;System.Threading.Thread.Sleep(250);}
        string root=Path.GetFullPath(to)+@"\";
        using(var zip=new ZipArchive(Assembly.GetExecutingAssembly().GetManifestResourceStream("app.zip")))
            foreach(var e in zip.Entries){
                string file=Path.GetFullPath(root+e.FullName);
                if(!file.StartsWith(root,StringComparison.OrdinalIgnoreCase))throw new IOException("Bad file name");
                if(e.Name=="")continue;
                Directory.CreateDirectory(Path.GetDirectoryName(file));e.ExtractToFile(file,true);
            }
    }
    static void Shortcut(string folder,string exe) {
        dynamic shell=Activator.CreateInstance(Type.GetTypeFromProgID("WScript.Shell"));
        dynamic link=shell.CreateShortcut(Path.Combine(folder,"Nadi.lnk"));
        link.TargetPath=exe;link.WorkingDirectory=Path.GetDirectoryName(exe);link.Description="Lyrics that move with your music";link.Save();
    }
    [STAThread] static int Main(string[] a) {
        Application.EnableVisualStyles();
        try {
            // Setup.exe /dir <folder> only unpacks the files.
            if(a.Length==2&&a[0]=="/dir"){Unpack(Path.GetFullPath(a[1]));return 0;}
            if(!Environment.Is64BitOperatingSystem){MessageBox.Show("Nadi needs 64-bit Windows 10 or 11.","Nadi");return 1;}
            if(MessageBox.Show("Install Nadi on this PC?\n\nIt is installed for you only and needs no administrator rights.","Nadi",MessageBoxButtons.OKCancel)!=DialogResult.OK)return 1;
            string to=Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData)+@"\Programs\Nadi",exe=to+@"\Nadi.exe";
            Cursor.Current=Cursors.WaitCursor;
            Unpack(to);
            Shortcut(Environment.GetFolderPath(Environment.SpecialFolder.Programs),exe);
            Shortcut(Environment.GetFolderPath(Environment.SpecialFolder.DesktopDirectory),exe);
            using(var k=Registry.CurrentUser.CreateSubKey(@"Software\Microsoft\Windows\CurrentVersion\Uninstall\Nadi")){
                k.SetValue("DisplayName","Nadi");k.SetValue("DisplayVersion","1.1.0");k.SetValue("DisplayIcon",exe);k.SetValue("InstallLocation",to);
                k.SetValue("UninstallString","\""+exe+"\" --uninstall");k.SetValue("NoModify",1);k.SetValue("NoRepair",1);
            }
            if(!HasWebView())MessageBox.Show("Nadi is installed, but this PC has no Microsoft Edge WebView2 yet.\n\nInstall the \"Evergreen Bootstrapper\" from developer.microsoft.com/microsoft-edge/webview2, then start Nadi.","Nadi");
            else Process.Start(exe);
            return 0;
        } catch(Exception x) {MessageBox.Show("Nadi could not be installed.\n\n"+x.Message,"Nadi");return 1;}
    }
}
