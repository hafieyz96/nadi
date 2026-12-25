// Takes the band apart: hits of the drums, and the notes of the bass and the guitar. See engine/band.py for what is made of it.
// A drum is short and fills all frequencies at once. A string is a few thin lines that stay. Singers stand in the middle
// of the stereo picture and guitars at its sides, so the difference of left and right holds the guitar without the voice.
using System;

class Band {
    const int N=2048, HOP=512, HALF=N/2, PAST=15, TOP=720; // 46 ms every 12 ms, up to 15.5 kHz
    readonly double[] left=new double[N], right=new double[N], re=new double[N], im=new double[N], window=new double[N];
    readonly double[] all=new double[HALF], side=new double[HALF], heart=new double[HALF], floor=new double[HALF], keep=new double[HALF], line=new double[HALF];
    readonly double[][] past=new double[PAST][];
    readonly double[] pick=new double[PAST+2];
    int write, fresh, turn;
    readonly Hit pluck=new Hit(.09,1.9,.3);
    readonly Drums drums=new Drums();
    public const double QUIET=1e-3; // About -55 dB. All is measured against the song, but what is lower than this is no song.
    double wide, grit, tonal;
    readonly Tone bass=new Tone(8,1024,26,30), guitar=new Tone(4,2048,40,37);
    public Band(){
        for(int i=0;i<N;i++)window[i]=.5-.5*Math.Cos(2*Math.PI*i/(N-1));
        for(int i=0;i<PAST;i++)past[i]=new double[HALF];
    }

    // One kind of hit: a rise that stands out from the rises of the last second and a half, at its highest point.
    class Hit {
        const int LONG=128;
        readonly double gap,usual,least;
        readonly double[] rises=new double[LONG], sorted=new double[LONG];
        int at,since=99;double last,top=.001;
        public int count,power;
        public Hit(double gap,double usual,double least){this.gap=gap;this.usual=usual;this.least=least;}
        // allowed says whether the rise that came one frame earlier may be this kind of hit.
        public bool Hear(double rise,bool allowed){
            Array.Copy(rises,sorted,LONG);Array.Sort(sorted);
            double usually=sorted[LONG*6/10];
            int prior=(at+LONG-1)%LONG,second=(at+LONG-2)%LONG;
            double peak=last,edge=Math.Max(least,usually*usual+least*.5);
            bool hit=allowed&&peak>=rise&&peak>rises[second]&&peak>edge&&peak>top*.28&&since*HOP/44100.0>=gap;
            top=Math.Max(top*.9985,peak);
            rises[at]=rise;at=(at+1)%LONG;last=rise;since++;
            if(!hit)return false;
            since=0;count=(count+1)%10000;power=(int)Math.Min(255,80+175*Math.Min(1,peak/top));
            return true;
        }
    }

    // Kick, snare and hi-hat. Six parts of the sound are followed: each one's rise in the last 35 ms is measured against its own
    // highest level, and against how much it trembles anyway. So a snare is found in a quiet song and behind loud guitars.
    class Drums {
        const int PARTS=6, LAG=3; // Deep, body 170-340 Hz, then the noise at 0.3-1, 1-2.5, 2.5-6 and 7.3-15.5 kHz
        readonly double[][] level=Rows(8), rise=Rows(8), over=Rows(8);
        readonly double[] top=new double[PARTS], usual=new double[PARTS];
        readonly double[] plain=new double[12], order=new double[12];
        readonly int[] at=new int[3];
        int n,kicks;double loud=1e-6,playing;
        public readonly int[] count=new int[3], power=new int[3];
        static double[][] Rows(int n){var r=new double[n][];for(int i=0;i<n;i++)r[i]=new double[PARTS];return r;}
        public Drums(){for(int q=0;q<PARTS;q++){top[q]=1e-6;usual[q]=.05;}for(int k=0;k<3;k++)at[k]=-99;}
        public int Playing(){return (int)Math.Min(255,playing*64);}
        double Best(double[][] v,int q){return Math.Max(v[n&7][q],Math.Max(Math.Max(v[(n-1)&7][q],v[(n-2)&7][q]),Math.Max(v[(n-3)&7][q],v[(n-4)&7][q])));}
        static double Noise(double[] v){return v[1]+v[2]+v[3]+v[4];}
        void Count(int k,double strength){count[k]=(count[k]+1)%10000;power[k]=(int)(255*Math.Max(.35,Math.Min(1,strength)));at[k]=n;}
        public void Hear(double[] now,double all){
            n++;
            double[] was=level[(n-LAG)&7],lv=level[n&7],r=rise[n&7],z=over[n&7];
            loud=Math.Max(Band.QUIET,Math.Max(loud*.9985,all));playing*=.99768; // Five seconds without a kick, and nobody plays the drums.
            for(int q=0;q<PARTS;q++){
                top[q]=Math.Max(top[q]*.9985,now[q]);
                r[q]=Math.Max(0,now[q]-was[q])/top[q];z[q]=r[q]/(usual[q]*2.2+.1);
                usual[q]+=(Math.Min(r[q],.5)-usual[q])*.012;
            }
            Array.Copy(now,lv,PARTS);
            if(n<9)return;
            // The hit is judged two frames after its peak, when all parts of it have been heard.
            double[] mine=over[(n-2)&7];
            double zl=Best(over,0),z1=Best(over,1),z2=Best(over,2),z3=Best(over,3),z4=Best(over,4),z5=Best(over,5);
            double rl=Best(rise,0),r1=Best(rise,1),r2=Best(rise,2),r3=Best(rise,3),r4=Best(rise,4),r5=Best(rise,5);
            bool noisy=top[3]>.01*loud;
            double kick=Math.Min(zl,3)*.6+Math.Min(z3+z4,4)*.25,snare=(Math.Min(z1,3)*.7+Math.Min(z2,3)+Math.Min(z3,3)+Math.Min(z4,3)*.8)/3.5,body=r1+r2+r3;
            bool there=playing>1.6;
            // A kick has some of the sound of a snare. How much is learned from the plainest kicks of this song.
            double like=.8;int known=Math.Min(kicks,12);
            if(known>0){Array.Copy(plain,order,12);Array.Sort(order,0,known);like=order[known/4];}
            bool crest=true;for(int d=0;d<5;d++)if(Noise(over[(n-d)&7])>Noise(mine))crest=false;
            if(there&&crest&&noisy&&r2>.22&&r3>.25&&Math.Max(r2,r3)>.35&&snare>1.15&&body>Math.Max(.9,1.3*like)&&n-at[1]>10)Count(1,body/2.4);
            if(noisy&&top[0]>.12*loud&&Math.Max(lv[0],level[(n-1)&7][0])>.35*top[0]&&mine[0]>=zl&&rl>.38&&zl>1.1&&r3+r4>.18&&kick>1.15&&n-at[0]>7){
                Count(0,.25+.75*rl);plain[kicks%12]=body;kicks++;playing=Math.Min(4,playing+1);}
            if(there&&mine[5]>=z5&&top[5]>.0022*loud&&r5>.2&&z5>1.2&&n-at[2]>6)Count(2,r5);
        }
    }

    // The deepest note that explains the lines of a spectrum. It listens to a slower copy of the sound, where low notes come apart.
    class Tone {
        readonly int slow,size,low,count;
        readonly double[] ring,wr,wi,hann,mag;
        readonly double[] z=new double[8];
        int place,skip;double hold;
        readonly double a0,a1,a2,b1,b2;
        public int tone,clear,loud;
        public Tone(int slow,int size,int low,int count){
            this.slow=slow;this.size=size;this.low=low;this.count=count;
            ring=new double[size];hann=new double[size];wr=new double[size*2];wi=new double[size*2];mag=new double[size];
            for(int i=0;i<size;i++)hann[i]=.5-.5*Math.Cos(2*Math.PI*i/(size-1));
            double w=Math.PI*.36*2/slow/2*1.0,k=Math.Tan(w/1.0),q=.7071,n=1/(1+k/q+k*k);
            a0=k*k*n;a1=2*a0;a2=a0;b1=2*(k*k-1)*n;b2=(1-k/q+k*k)*n;
        }
        double Pass(double x,int o){double y=a0*x+z[o];z[o]=a1*x-b1*y+z[o+1];z[o+1]=a2*x-b2*y;return y;}
        public void Take(double x){
            hold=Pass(Pass(Pass(x,0),2),4);
            if(++skip<slow)return;
            skip=0;ring[place]=hold;place=(place+1)%size;
        }
        public void Clear(){Array.Clear(ring,0,size);Array.Clear(z,0,8);}
        public void Look(){
            int n=size*2;double power=0;
            Array.Clear(wr,0,n);Array.Clear(wi,0,n);
            for(int i=0,j=0;i<n;i++){
                if(i<size){double v=ring[(place+i)%size];power+=v*v;wr[j]=v*hann[i];}
                int mask=n/2;while((j&mask)!=0){j^=mask;mask>>=1;}
                j|=mask;
            }
            Spectrum.Transform(wr,wi,n);
            double step=44100.0/slow/n;
            for(int k=0;k<size;k++)mag[k]=Math.Sqrt(wr[k]*wr[k]+wi[k]*wi[k])*4/size;
            double best=0;int where=0;double total=1e-9;
            int from=(int)(440*Math.Pow(2,(low-1-69)/12.0)/step),to=Math.Min(size-2,(int)(440*Math.Pow(2,(low+count-69)/12.0)*3/step));
            for(int k=Math.Max(1,from);k<to;k++)total+=mag[k]*mag[k];
            for(int t=0;t<count*4;t++){
                double f=440*Math.Pow(2,(low+t/4.0-69)/12),s=0,weight=1;
                for(int h=1;h<=6;h++,weight*=.8){
                    double at=f*h/step;int k=(int)Math.Round(at);
                    if(k+2>=size)break;
                    double m=Math.Max(mag[k],Math.Max(mag[k-1],mag[k+1])*.8);
                    // The sound half way to the next overtone speaks against this note: it belongs to one an octave lower.
                    int half=(int)Math.Round(at+f/step/2);
                    s+=weight*(m-(half<size?.5*mag[half]:0));
                }
                if(s>best){best=s;where=t;}
            }
            double root=440*Math.Pow(2,(low+where/4.0-69)/12),own=0;
            for(int h=1;h<=8;h++){
                int k=(int)Math.Round(root*h/step);if(k+3>=to)break;
                for(int d=-3;d<=3;d++)own+=mag[k+d]*mag[k+d];
            }
            loud=(int)Math.Max(0,Math.Min(255,(10*Math.Log10(1e-10+power/size)+70)*255/70));
            clear=(int)Math.Min(255,255*own/total);
            tone=loud>40?low*10+(int)Math.Round(where*2.5):0;
        }
    }

    public void Take(double l,double r){
        left[write]=l;right[write]=r;write=(write+1)&(N-1);
        bass.Take((l+r)/2);
        guitar.Take((l-r)/2+(l+r)*.5*narrow);
        if(++fresh>=HOP){fresh=0;Frame();}
    }
    double narrow=1; // 1 for a mono sound, whose sides are empty: the guitar must then be looked for in the middle.
    public void Clear(){Array.Clear(left,0,N);Array.Clear(right,0,N);bass.Clear();guitar.Clear();}

    static double Middle(double[] v,int n){
        for(int i=1;i<n;i++){double x=v[i];int j=i-1;while(j>=0&&v[j]>x){v[j+1]=v[j];j--;}v[j+1]=x;}
        return v[n/2];
    }
    readonly double[] near=new double[17];
    static double Sum(double[] v,int a,int b){double s=0;for(int k=a;k<b;k++)s+=v[k];return s/(b-a);}

    double floor2(int k){return keep[k];}
    void Frame(){
        for(int i=0,j=0;i<N;i++){
            re[j]=left[(write+i)&(N-1)]*window[i];im[j]=right[(write+i)&(N-1)]*window[i];
            int mask=HALF;while((j&mask)!=0){j^=mask;mask>>=1;}
            j|=mask;
        }
        Spectrum.Transform(re,im,N);
        double middles=0,sides=0,whole=0,deep=0;
        for(int k=1;k<TOP+10;k++){
            int n=N-k;
            double lr=(re[k]+re[n])/2,li=(im[k]-im[n])/2,rr=(im[k]+im[n])/2,ri=(re[n]-re[k])/2;
            double m=(lr+rr)*(lr+rr)+(li+ri)*(li+ri),s=(lr-rr)*(lr-rr)+(li-ri)*(li-ri);
            all[k]=Math.Sqrt((m+s)/2)*2/N;side[k]=Math.Sqrt(s)*2/N;heart[k]=Math.Sqrt(Math.Max(0,m-s))/N;
            whole+=(m+s)/((double)N*N);
            if(k<6&&k>1)deep+=m/((double)N*N);
            if(k>8&&k<170){middles+=m;sides+=s;}
        }
        wide+=(sides/(middles+sides+1e-12)-wide)*.01;
        narrow=wide<.012?1:0;
        // The floor between the lines: what is there over many neighbours is noise, so it is a drum or a cymbal.
        // Drums stand in the middle and loud guitars at the sides. Cymbals may be anywhere.
        for(int k=8;k<TOP;k++){
            double[] from=k<300?heart:all;
            for(int d=0;d<17;d++)near[d]=from[k-8+d];
            floor[k]=Middle(near,17);
        }
        parts[0]=Math.Sqrt(deep);
        parts[1]=0;for(int k=8;k<16;k++)parts[1]+=heart[k]*heart[k];
        parts[1]=Math.Sqrt(parts[1]);
        parts[2]=Sum(floor,16,46);parts[3]=Sum(floor,46,116);parts[4]=Sum(floor,116,280);parts[5]=Sum(floor,340,TOP);
        drums.Hear(parts,Math.Sqrt(whole));
        loud=Math.Max(QUIET,Math.Max(loud*.9992,Math.Sqrt(whole)));
        // The deep sound that is still there between the kicks is the bass.
        lows[place]=parts[0];place=(place+1)%lows.Length;Array.Copy(lows,lowest,lows.Length);Array.Sort(lowest);
        deepest=lowest[lows.Length*2/5];
        double[] now=past[turn];turn=(turn+1)%PAST;
        double[] sound=narrow>0?all:side;
        for(int k=1;k<TOP;k++)now[k]=sound[k];
        // Lines of the strings: what has been there for the last 0.17 seconds, without what comes and goes.
        double held=0,dense=0,rise=0;
        for(int k=10;k<250;k++){
            for(int t=0;t<PAST;t++)pick[t]=past[t][k];
            keep[k]=Middle(pick,PAST);
        }
        for(int k=18;k<162;k++){
            for(int d=0;d<17;d++)near[d]=keep[k-8+d];
            double f=Middle(near,17);
            held+=keep[k];dense+=f;
        }
        for(int k=8;k<140;k++){
            // A new line: louder than two frames ago, and higher than the floor around it.
            double over=Math.Max(0,sound[k]-1.5*floor2(k));
            rise+=Math.Max(0,over-line[k]*1.15);line[k]=Math.Max(over,line[k]*.93);
        }
        double high=0,body=1e-7;for(int k=95;k<240;k++)high+=keep[k];
        for(int k=10;k<47;k++)body+=keep[k];
        bright+=(high/body-bright)*.03;
        tonal=held/144;grit+=((held>1e-6?dense/held:0)-grit)*.08;
        double sum=rise/132;
        pluck.Hear(Math.Min(3,sum/(tonal*.25+1e-4)),tonal>2e-5);
    }
    readonly double[] parts=new double[6], lows=new double[26], lowest=new double[26];
    double loud=1e-6, deepest, bright;int place;
    static int Decibels(double v,double all){return (int)Math.Max(0,Math.Min(255,(20*Math.Log10(1e-9+v/all)+80)*255/80));}
    // kick, power, snare, power, hat, power | bass: loud, clear, tone | guitar: held sound, grit, clear, tone, plucks, power | width of the picture, drums playing, brightness, loudness of the low notes
    public string Report(){
        bass.Look();guitar.Look();
        return string.Join(",",new int[]{drums.count[0],drums.power[0],drums.count[1],drums.power[1],drums.count[2],drums.power[2],Decibels(deepest,loud),bass.clear,bass.tone,
            Decibels(tonal,loud),(int)(255*Math.Min(1,grit)),guitar.clear,guitar.tone,pluck.count,pluck.power,(int)(1000*wide),drums.Playing(),(int)Math.Min(999,1000*bright),bass.loud});
    }
}
