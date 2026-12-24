// Windows process loopback -> 24 spectrum values, and how loud the middle of the stereo picture is where voices are.
// Spectrum.exe <edge> <helper> hears Edge. Spectrum.exe all <helper> hears the whole PC. No file output or audio renderer.
using System;
using System.Diagnostics;
using System.Threading;
using System.Runtime.InteropServices;

[ComImport, Guid("72A22D78-CDE4-431D-B8CC-843A71199B6D"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IOperation {
    void GetActivateResult(out int hr, [MarshalAs(UnmanagedType.IUnknown)]out object value);
}
[ComVisible(true), Guid("41D949AB-9862-444A-80F6-C261334DA5EB"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface ICompletion {
    [PreserveSig] int ActivateCompleted(IOperation op);
}
[StructLayout(LayoutKind.Sequential,Pack=2)]
public struct Format {
    public ushort type, channels;
    public uint rate, bytes;
    public ushort align, bits, extra;
}
[ComImport, Guid("1CB9AD4C-DBFA-4c32-B178-C2F568A703B2"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IClient {
    void Initialize(int mode,uint flags,long duration,long period,ref Format fmt,IntPtr session);
    void GetBufferSize(out uint size);
    void GetStreamLatency(out long ticks);
    void GetCurrentPadding(out uint frames);
    void IsFormatSupported();
    void GetMixFormat();
    void GetDevicePeriod();
    void Start();
    void Stop();
    void Reset();
    void SetEventHandle(IntPtr evt);
    void GetService(ref Guid id,[MarshalAs(UnmanagedType.IUnknown)]out object service);
}
[ComImport, Guid("C8ADBD64-E71E-48a0-A4DE-185C395CD317"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface ICapture {
    void GetBuffer(out IntPtr data,out uint frames,out uint flags,IntPtr deviceTime,IntPtr qpcTime);
    void ReleaseBuffer(uint frames);
    void GetNextPacketSize(out uint frames);
}
[ComVisible(true),Guid("94EA2B94-E9CC-49E0-C0FF-EE64CA8F5B90"), InterfaceType(ComInterfaceType.InterfaceIsIUnknown)]
public interface IAgileObject {}
[ComVisible(true),ClassInterface(ClassInterfaceType.None)]
public class Completion : ICompletion, IAgileObject {
    public ManualResetEvent done=new ManualResetEvent(false);
    public IClient client;
    public int hr;
    public int ActivateCompleted(IOperation op) {
        try {
            object value;
            op.GetActivateResult(out hr,out value);
            if(hr>=0)client=(IClient)value;
        } catch(Exception ex) {hr=ex.HResult;}
        finally {done.Set();}
        return 0;
    }
}

class Spectrum {
    [StructLayout(LayoutKind.Explicit,Size=24)]
    struct Variant {
        [FieldOffset(0)] public ushort vt;
        [FieldOffset(8)] public int size;
        [FieldOffset(16)] public IntPtr data;
    }
    [DllImport("Mmdevapi.dll",CharSet=CharSet.Unicode,ExactSpelling=true)]
    static extern int ActivateAudioInterfaceAsync(string name,ref Guid id,ref Variant parameters,
        [MarshalAs(UnmanagedType.Interface)]ICompletion handler,out IOperation operation);

    static IClient Open(int pid,bool all) {
        var parameters=new Variant {vt=65,size=12,data=Marshal.AllocCoTaskMem(12)};
        try {
            Marshal.Copy(new int[]{1,pid,all?1:0},0,parameters.data,3);
            Guid id=typeof(IClient).GUID;
            var handler=new Completion();
            IOperation op;
            int result=ActivateAudioInterfaceAsync(@"VAD\Process_Loopback",ref id,ref parameters,handler,out op);
            if(result<0)throw new COMException("Activation call failed",result);
            if(!handler.done.WaitOne(5000))throw new TimeoutException();
            GC.KeepAlive(op);
            Marshal.ThrowExceptionForHR(handler.hr);
            return handler.client;
        } finally {Marshal.FreeCoTaskMem(parameters.data);}
    }
    const int N=2048;
    readonly double[] left=new double[N], right=new double[N], real=new double[N], imag=new double[N], window=new double[N];
    readonly int[] bands=new int[24];
    int write;
    short[] buffer=new short[N*4];
    Spectrum(){
        for(int i=0;i<N;i++)window[i]=.5-.5*Math.Cos(2*Math.PI*i/(N-1));
    }
    void Read(ICapture capture){
        uint frames,flags;
        IntPtr data;
        for(;;){
            capture.GetNextPacketSize(out frames);
            if(frames==0)return;
            capture.GetBuffer(out data,out frames,out flags,IntPtr.Zero,IntPtr.Zero);
            try {
                bool silent=(flags&2)!=0 || data==IntPtr.Zero;
                if(buffer.Length<frames*2)buffer=new short[frames*2];
                if(!silent)Marshal.Copy(data,buffer,0,(int)frames*2);
                for(int i=0;i<frames;i++){
                    left[write]=silent?0:buffer[i*2]/32768.0;
                    right[write]=silent?0:buffer[i*2+1]/32768.0;
                    write=(write+1)&(N-1);
                }
            } finally {capture.ReleaseBuffer(frames);}
        }
    }
    void Report(){
        for(int i=0,j=0;i<N;i++){
            // Two real signals in one transform. They are taken apart below.
            real[j]=left[(write+i)&(N-1)]*window[i];
            imag[j]=right[(write+i)&(N-1)]*window[i];
            int mask=N/2;
            while((j&mask)!=0){j^=mask;mask>>=1;}
            j|=mask;
        }
        for(int len=2;len<=N;len*=2){
            double a=Math.Cos(-2*Math.PI/len),b=Math.Sin(-2*Math.PI/len);
            for(int start=0;start<N;start+=len){
                double c=1,s=0;
                for(int i=start;i<start+len/2;i++){
                    int j=i+len/2;
                    double x=real[j]*c-imag[j]*s,y=real[j]*s+imag[j]*c;
                    real[j]=real[i]-x;imag[j]=imag[i]-y;
                    real[i]+=x;imag[i]+=y;
                    double u=c*a-s*b;s=s*a+c*b;c=u;
                }
            }
        }
        int lo=2;double voice=0,heart=0;
        for(int i=0;i<24;i++){
            int hi=Math.Max(lo+1,(int)Math.Round(48*Math.Pow(310,(i+1)/24.0)*N/44100));
            double peak=0;
            for(int j=lo;j<hi;j++){
                int k=N-j;
                double lr=(real[j]+real[k])/2,li=(imag[j]-imag[k])/2,rr=(imag[j]+imag[k])/2,ri=(real[k]-real[j])/2;
                double both=((lr+rr)*(lr+rr)+(li+ri)*(li+ri))/4;
                peak=Math.Max(peak,both);
                if(i<9||i>17)continue;
                // 1 when left and right are the same, 0 when a sound comes from one side.
                double same=2*(lr*rr+li*ri)/(lr*lr+li*li+rr*rr+ri*ri+1e-20),middle=both*Math.Max(0,(same-.8)/.2);
                voice+=middle;if(i>10&&i<16)heart+=middle;
            }
            double db=10*Math.Log10(1e-14+peak*16/(N*N));
            bands[i]=(int)Math.Max(0,Math.Min(255,(db+84)*255/76));
            lo=hi;
        }
        // In tenths of a decibel. See voice.py.
        double loud=5*Math.Log10(1e-10+voice*16/(N*N))+5*Math.Log10(1e-10+heart*16/(N*N));
        Console.WriteLine(string.Join(",",bands)+","+(int)Math.Round(10*(loud+100)));
    }
    // all: everything except this process tree, which makes no sound itself.
    void Run(Process edge,Process parent,bool all){
        var client=Open(edge.Id,all);
        var fmt=new Format{type=1,channels=2,rate=44100,bytes=176400,align=4,bits=16};
        using(var evt=new AutoResetEvent(false)){
            client.Initialize(0,0x80060000,0,0,ref fmt,IntPtr.Zero);
            client.SetEventHandle(evt.SafeWaitHandle.DangerousGetHandle());
            object service;
            Guid id=typeof(ICapture).GUID;
            client.GetService(ref id,out service);
            var capture=(ICapture)service;
            var timer=Stopwatch.StartNew();
            client.Start();
            try{
                while(!edge.HasExited && !parent.HasExited){
                    if(evt.WaitOne(120))Read(capture);
                    else{Array.Clear(left,0,N);Array.Clear(right,0,N);}
                    if(timer.ElapsedMilliseconds>=38){Report();timer.Restart();}
                }
            }finally{client.Stop();}
        }
    }
    [MTAThread] static int Main(string[] args){
        try{
            var parent=Process.GetProcessById(int.Parse(args[1]));
            if(args[0]=="all"){new Spectrum().Run(parent,parent,true);return 0;}
            var edge=Process.GetProcessById(int.Parse(args[0]));
            if(!edge.ProcessName.Equals("msedge",StringComparison.OrdinalIgnoreCase))return 2;
            new Spectrum().Run(edge,parent,false);
            return 0;
        }catch(Exception ex){Console.Error.WriteLine(ex.ToString());return 1;}
    }
}
