using System.Runtime.InteropServices;
namespace WaveText;

static class Engine
{
    static readonly string Root=
#if NATIVE_CHECKS
        AppContext.GetData("WaveText.CheckEngines") as string ??
#endif
        Path.Combine(AppContext.BaseDirectory,"Engines");
    static readonly string FF=Path.Combine(Root,"ffmpeg","bin","ffmpeg.exe");
    static readonly string Probe=Path.Combine(Root,"ffmpeg","bin","ffprobe.exe");
    static readonly string Cli=Path.Combine(Root,"whisper","whisper-cli.exe");
    static readonly SemaphoreSlim ModelLock=new(1,1);
    public static string Scratch(string ext) => Path.Combine(Path.GetTempPath(),"wavetext-"+Guid.NewGuid().ToString("N")+ext);
    public static void Drop(string? path){try{if(path!=null&&Path.GetFileName(path).StartsWith("wavetext-"))File.Delete(path);}catch(IOException){}catch(UnauthorizedAccessException){}}
    static async Task<string> Run(string exe,CancellationToken cancel,params string[] args)
    {
        cancel.ThrowIfCancellationRequested();
        using var p=new Process{StartInfo=new(exe){UseShellExecute=false,CreateNoWindow=true,RedirectStandardError=true,RedirectStandardOutput=true,StandardOutputEncoding=Encoding.UTF8,StandardErrorEncoding=Encoding.UTF8,WorkingDirectory=Path.GetDirectoryName(exe)!}};
        foreach(var arg in args)p.StartInfo.ArgumentList.Add(arg);
        p.Start();
        using var reg=cancel.Register(()=>{try{if(!p.HasExited)p.Kill(true);}catch(Exception){}});
        var errors=p.StandardError.ReadToEndAsync();
        var output=p.StandardOutput.ReadToEndAsync();
        await p.WaitForExitAsync().ConfigureAwait(false);
        var err=await errors;var result=await output;
        cancel.ThrowIfCancellationRequested();
        if(p.ExitCode!=0) throw new InvalidDataException(err.Trim().Split('\n').LastOrDefault()?.Trim()??Path.GetFileName(exe));
        return result;
    }

    public static async Task<Info> Metadata(string path,CancellationToken ct)
    {
        var data=JsonNode.Parse(await Run(Probe,ct,"-v","error","-select_streams","a:0","-show_entries","stream=codec_name:format=duration:format_tags=artist,title,album","-of","json","-i",path));
        var fmt=data?["format"];
        string Tag(string name)=>fmt?["tags"]?.AsObject().FirstOrDefault(p=>p.Key.Equals(name,StringComparison.OrdinalIgnoreCase)).Value?.ToString()??"";
        var parts=Library.Parts(path);
        string title=Tag("title"), artist=Tag("artist");
        double.TryParse(fmt?["duration"]?.ToString(),NumberStyles.Float,CultureInfo.InvariantCulture,out double sec);
        var codec=data?["streams"]?.AsArray().FirstOrDefault()?["codec_name"]?.ToString();
        if(codec==null)throw new InvalidDataException(T("Нет аудиодорожки","Missing audio stream","Sin audio"));
        return new(artist.Length>0?artist:parts.artist,title.Length>0?title:parts.title,Tag("album"),(int)(sec*1000),codec);
    }
    public static async Task<BitmapSource?> Cover(string path,CancellationToken ct)
    {
        string temp=Scratch(".png");
        try {
            await Run(FF,ct,"-v","error","-nostdin","-i",path,"-map","0:v:0","-frames:v","1","-vf","scale=160:160:force_original_aspect_ratio=increase,crop=160:160",temp);
            var img=new BitmapImage();
            img.BeginInit();img.CacheOption=BitmapCacheOption.OnLoad;img.UriSource=new Uri(temp);img.EndInit();img.Freeze();return img;
        }catch(Exception){return null;}finally{Drop(temp);}
    }
    public static async Task Check(string path,CancellationToken ct) =>
        await Run(FF,ct,"-nostdin","-v","error","-xerror","-i",path,"-map","0:a:0","-f","null","-");
    static Task<string> ConvertAudio(string path,string temp,bool speech,CancellationToken ct) =>
        Run(FF,ct,"-nostdin","-v","error","-i",path,"-map","0:a:0","-vn","-map_metadata","-1","-c:a","pcm_s16le","-ar",speech?"16000":"44100","-ac",speech?"1":"2","-fflags","+bitexact",temp);
    public static async Task<Preview> Prepare(string path,CancellationToken ct)
    {
        string temp=Scratch(".wav");
        try{
            await ConvertAudio(path,temp,false,ct);
            using var stream=File.OpenRead(temp);
            var peaks=new double[2600];
            long size=stream.Length-44;
            if(size<=0)throw new InvalidDataException(T("Пустая запись","Empty audio","Audio vacío"));
            stream.Position=44;
            byte[] buf=new byte[65536];
            int len;
            while((len=stream.Read(buf))>1){
                ct.ThrowIfCancellationRequested();
                for(int i=0;i<len-1;i+=12){
                    int slot=(int)((stream.Position-len+i-44)*peaks.Length/size);
                    peaks[slot]=Math.Max(peaks[slot],Math.Abs((int)BitConverter.ToInt16(buf,i))/32768d);
                }
            }
            return new(temp,(int)(size*1000/176400),peaks);
        }catch{Drop(temp);throw;}
    }

    public static async Task<List<Cue>> Sync(string path,string lyrics,string lang,bool accurate,CancellationToken ct)
    {
        await ModelLock.WaitAsync(ct);
        string temp=Scratch(".wav");
        try{
            await ConvertAudio(path,temp,true,ct);
            int duration=(int)((new FileInfo(temp).Length-44)/32);
            string model=Path.Combine(Root,"whisper-model",accurate?"ggml-small.bin":"ggml-base.bin");
            await Run(Cli,ct,"-m",model,"-l",lang,"-ojf","-ml","1","-sow","-t",Math.Clamp(Environment.ProcessorCount/2,2,6).ToString(),"-np","-f",temp,"-of",temp);
            var data=JsonNode.Parse(await File.ReadAllTextAsync(temp+".json",ct));
            var words=new List<Spoken>();
            foreach(var seg in data!["transcription"]!.AsArray()){
                var times=seg!["offsets"]!;
                int s=times["from"]!.GetValue<int>(),e=times["to"]!.GetValue<int>();
                var text=Regex.Replace(seg["text"]!.ToString(),@"\[[^\]]+\]"," ");
                var tokens=Lyrics.Words(text);
                for(int i=0;i<tokens.Length;i++)words.Add(new(Lyrics.Key(tokens[i].Value),s+(e-s)*i/tokens.Length,s+(e-s)*(i+1)/tokens.Length));
            }
            return Lyrics.Align(lyrics,words,duration);
        }finally{Drop(temp);Drop(temp+".json");ModelLock.Release();}
    }
}
public record Info(string Artist,string Title,string Album,int Duration,string Codec){
    public string Name=>Artist.Length==0?Title:Artist+" - "+Title;
}
record Preview(string Path,int Duration,double[] Peaks);

sealed class AudioPlayer:IDisposable
{
    [DllImport("winmm.dll",CharSet=CharSet.Unicode)]
    static extern int mciSendString(string command,StringBuilder output,int size,IntPtr callback);
    readonly string id="wt"+Guid.NewGuid().ToString("N");
    public Preview? Audio {get;private set;}
    public bool Playing {get;private set;}
    public int Position {get;private set;}
    string Call(string s){
        var b=new StringBuilder(128);
        int error=mciSendString(s,b,b.Capacity,IntPtr.Zero);
        if(error!=0)throw new IOException(T("Ошибка аудиоустройства","Audio device error","Error de audio")+" "+error);
        return b.ToString();
    }
    public void Open(Preview audio){
        Dispose();
        Audio=audio;
        Call($"open \"{audio.Path}\" type waveaudio alias {id}");
        Call($"set {id} time format milliseconds");
    }
    public void Seek(int ms){
        if(Audio==null)return;
        Position=Math.Clamp(ms,0,Audio.Duration);
        if(Playing){Pause();Play();}
    }
    public void Play(){
        if(Audio==null||Playing)return;
        if(Position>=Audio.Duration)Position=0;
        Call($"play {id} from {Position}"); Playing=true;
    }
    public void Pause(){
        if(Playing){Playing=false;Call($"stop {id}");}
    }
    public int Poll(){
        if(Playing&&Audio!=null){
            if(Call($"status {id} mode")=="stopped"){Playing=false;Position=Audio.Duration;}
            else if(int.TryParse(Call($"status {id} position"),out int ms))Position=ms;
        }
        return Position;
    }
    public void Dispose(){
        Playing=false;
        if(Audio!=null){try{Call($"close {id}");}catch(IOException){}Engine.Drop(Audio.Path);}
        Audio=null;Position=0;
    }
}
