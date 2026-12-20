using Microsoft.VisualBasic.FileIO;
namespace WaveText;
public static class Lang
{
    public static string Code="ru";
    public static string T(string ru,string en,string es)=>Code=="ru"?ru:Code=="es"?es:en;
    public static string State(string s)=>s switch{
        "existing"=>T("LRC уже есть","Has LRC","Con LRC"),
        "ready"=>T("Текст загружен","Lyrics loaded","Letra lista"),
        "saved"=>T("LRC сохранён","LRC saved","LRC guardado"),
        "missing"=>T("Без текста","No lyrics","Sin letra"),
        "error"=>T("Ошибка","Error","Error"),
        "queued"=>T("В очереди","Queued","En cola"),
        "work"=>T("Синхронизация","Syncing","Sincronizando"),
        "search"=>T("Ищу текст","Searching","Buscando"),
        "check"=>T("Проверить","Review","Revisar"),
        "folder"=>T("Папка","Folder","Carpeta"),
        _=>T("В ожидании","Waiting","En espera")};
}

public class Song:INotifyPropertyChanged
{
    public string FilePath {get;init;}="";
    public bool IsFolder {get;init;}
    public string? Txt {get;set;}
    public string Lrc=>Path.ChangeExtension(FilePath,".lrc");
    public string Format=>IsFolder?"":Path.GetExtension(FilePath).TrimStart('.').ToUpperInvariant();
    public string Title {get;set;}="";
    public string Artist {get;set;}="";
    public string Name=>Artist==""?Title:Artist+" - "+Title;
    public string Detail {get;set;}="";
    public string Length {get;set;}="";
    public BitmapSource? Art{get;set;}
    public Info? Tags {get;set;}
    string status="wait";
    public string Status{get=>status;set{status=value;Refresh();}}
    public string Label=>State(Status);
    public string Color=>Status switch{"saved" or "existing"=>"#75dfc5","missing" or "check"=>"#ffca86","error"=>"#ff919a","work" or "search" or "queued"=>"#96baff","ready"=>"#c1b2ff",_=>"#b4c1d3"};
    public event PropertyChangedEventHandler? PropertyChanged;
    public void Refresh()=>PropertyChanged?.Invoke(this,new(null));
    public void Update(Info info){Tags=info;Title=info.Title;Artist=info.Artist;Length=Lyrics.Stamp(info.Duration).Split('.')[0];Refresh();}
    public static Song Make(string path,bool folder=false){
        var parts=Library.Parts(path);
        string? txt=Path.ChangeExtension(path,".txt");
        if(!File.Exists(txt))txt=null;
        return new(){FilePath=path,IsFolder=folder,Title=folder?Path.GetFileName(path):parts.title,Artist=folder?"":parts.artist,Txt=txt,
            Status=folder?"folder":File.Exists(Path.ChangeExtension(path,".lrc"))?"existing":txt!=null?"ready":"wait"};
    }
}

public record Draft(string Text,List<Cue> Rows,bool Dirty=true)
{
    public static bool Same(Draft? a,Draft? b){
        if(a==null||b==null)return a==b;
        return a.Text==b.Text && a.Rows.Count==b.Rows.Count &&
            a.Rows.Zip(b.Rows).All(p=>p.First.Text==p.Second.Text && p.First.End==p.Second.End &&
                p.First.Weak==p.Second.Weak && p.First.ReviewWords.SequenceEqual(p.Second.ReviewWords) && p.First.Times.SequenceEqual(p.Second.Times));
    }
}
public class ProgressState
{
    public string? Track{get;set;}
    public int Position{get;set;}
    public string Filter{get;set;}="all";
    public Dictionary<string,string> Results{get;set;}=new(StringComparer.OrdinalIgnoreCase);
}
public class Session
{
    public string? Active{get;set;}
    public string? Card{get;set;}
    public string Palette{get;set;}="mint";
    public string Language{get;set;}="ru";
    public int Speech{get;set;}
    public bool Accurate{get;set;}
    public bool Countdown{get;set;}=true;
    public const int MaxWordDelay=1000;
    int wordDelayMs;
    public int WordDelayMs {
        get=>wordDelayMs;
        set=>wordDelayMs=Math.Clamp(value,0,MaxWordDelay);
    }
    public bool Online{get;set;}=true;
    public bool Enhanced{get;set;}=true;
    public Dictionary<string,ProgressState> Folders{get;set;}=new(StringComparer.OrdinalIgnoreCase);
    public Dictionary<string,Draft> Drafts{get;set;}=new(StringComparer.OrdinalIgnoreCase);
    public Draft? Loose{get;set;}
    public static string Home=Path.Combine(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData),"WaveText.Native");
    public static string PathName=>Path.Combine(Home,"session.json");
    public void Save(){Directory.CreateDirectory(Home);Lyrics.Atomic(PathName,JsonSerializer.Serialize(this),true);}
    public static Session Load(){
        if(File.Exists(PathName)){
            var saved=JsonSerializer.Deserialize<Session>(File.ReadAllText(PathName))??new();
            saved.Folders=new(saved.Folders,StringComparer.OrdinalIgnoreCase);saved.Drafts=new(saved.Drafts,StringComparer.OrdinalIgnoreCase);
            return saved;
        }
        return FromLegacy(Path.GetDirectoryName(Home)!);
    }
    internal static Session FromLegacy(string appData){
        var state=new Session();
        string legacy=Path.Combine(appData,"Stroki","library.json");
        if(!File.Exists(legacy))return state;
        var src=JsonNode.Parse(File.ReadAllText(legacy))!;
        state.Language=src["ui_language"]?.ToString()??"ru";state.Palette=src["accent"]?.ToString()??"mint";
        if(src["word_delay_ms"] is JsonValue delay && delay.TryGetValue<int>(out int ms))state.WordDelayMs=ms;
        state.Active=src["active"]?.ToString();state.Card=src["card_destination"]?.ToString();
        foreach(var (folder,p) in src["folders"]?.AsObject()??new JsonObject()){
            var progress=new ProgressState{Track=p?["track"]?.ToString(),Position=p?["position"]?.GetValue<int>()??0};
            foreach(var (file,res) in p?["outcomes"]?.AsObject()??new JsonObject())progress.Results[file]=res?["state"]?.ToString()??"wait";
            state.Folders[folder]=progress;
        }
        foreach(var (audio,d) in src["drafts"]?.AsObject()??new JsonObject()){
            var cues=new List<Cue>();string text=d?["text"]?.ToString()??"";
            if(d?["lines"] is JsonArray lines && d["marks"] is JsonArray marks){
                for(int i=0;i<Math.Min(lines.Count,marks.Count);i++){
                    var times=marks[i]?.Deserialize<List<int>>()??[];
                    if(times.Count!=0)cues.Add(new(){Text=lines[i]!.ToString(),Times=times,End=d["ends"]?[i]?.GetValue<int>()??times[^1]});
                }
            }
            if(d?["weak"] is JsonArray weak){
                foreach(var pos in weak.OfType<JsonArray>()){
                    if(pos.Count==2&&pos[0]?.GetValue<int>() is int i&&i>=0&&i<cues.Count)cues[i].Weak=true;
                }
            }
            state.Drafts[audio]=new(text,cues);
        }
        return state;
    }
}

static class Library
{
    static readonly HashSet<string> Ext=new(".flac .mp3 .wav .wave .m4a .m4b .alac .aac .ogg .oga .opus .wma .aif .aiff .aifc .ape .wv .dsf .dff .tta .mpc .shn .caf .au .ac3 .eac3 .mp2 .spx .mka .mkv .mp4 .webm".Split(' '),StringComparer.OrdinalIgnoreCase);
    public static bool IsAudio(string p)=>Ext.Contains(Path.GetExtension(p));
    public static string FileMask=>string.Join(';',Ext.Select(x=>"*"+x));
    public static (string artist,string title) Parts(string path){
        string name=Regex.Replace(Path.GetFileNameWithoutExtension(path),@"^\d{1,3}[.)_-]\s+","").Trim();
        var xy=new Regex(@"\s+[-\u2013\u2014]\s+").Split(name,2);
        return xy.Length==2?(xy[0],xy[1]):("",name);
    }
    public static IEnumerable<string> Walk(string dir,bool deep=true)=>Directory.EnumerateFiles(dir,"*",new EnumerationOptions{RecurseSubdirectories=deep,IgnoreInaccessible=true,AttributesToSkip=FileAttributes.ReparsePoint|FileAttributes.System|FileAttributes.Hidden});
    static string Stem(string p)=>Path.GetFileNameWithoutExtension(p).Normalize().ToLowerInvariant();
    public static List<Song> Scan(string folder,bool deep,CancellationToken cancel){
        var songs=new List<Song>();
        var texts=new Dictionary<string,List<string>>();
        foreach(var path in Walk(folder,deep)){
            cancel.ThrowIfCancellationRequested();
            if(IsAudio(path))songs.Add(Song.Make(path));
            if(Path.GetExtension(path).Equals(".txt",StringComparison.OrdinalIgnoreCase)){
                var key=Stem(path);if(!texts.TryGetValue(key,out var list))texts[key]=list=[];
                list.Add(path);
            }
        }
        foreach(var group in songs.GroupBy(s=>Stem(s.FilePath))){
            if(group.Count()==1 && texts.TryGetValue(group.Key,out var paths) && paths.Count==1){
                var song=group.First();
                if(song.Txt==null){song.Txt=paths[0];if(song.Status=="wait")song.Status="ready";}
            }
        }
        return songs.OrderBy(x=>x.FilePath,StringComparer.CurrentCultureIgnoreCase).ToList();
    }
    public static IEnumerable<string> Sidecars(Song s){
        yield return s.FilePath;
        foreach(var ext in new[]{".lrc",".txt"}){
            string p=Path.ChangeExtension(s.FilePath,ext);if(File.Exists(p))yield return p;
        }
    }
    public static void Transfer(Song song,string dest,bool move,int delayMs=0){
        if(!Directory.Exists(dest))throw new DirectoryNotFoundException(dest);
        var pairs=Sidecars(song).Select(p=>(src:p,dst:Path.Combine(dest,Path.GetFileName(p)))).ToList();
        if(pairs.Any(x=>File.Exists(x.dst))||File.Exists(Path.ChangeExtension(pairs[0].dst,".lrc"))||File.Exists(Path.ChangeExtension(pairs[0].dst,".txt")))
            throw new IOException(T("Имя уже занято","Name already exists","El nombre ya existe"));
        if(move && pairs.Count>1 && SharedStem(song))throw new IOException(T("Общий текст у двух аудиофайлов","Shared sidecar","Letra compartida"));
        var done=new Stack<(string src,string dst)>();
        try{
            foreach(var pair in pairs){
                if(move)File.Move(pair.src,pair.dst);
                else if(delayMs>0&&pair.src.Equals(song.Lrc,StringComparison.OrdinalIgnoreCase))
                    Lyrics.Atomic(pair.dst,Lyrics.ForPlayer(Lyrics.Read(pair.src),delayMs));
                else File.Copy(pair.src,pair.dst,false);
                done.Push(pair);
            }
        }catch{
            foreach(var pair in done){
                try{if(move)File.Move(pair.dst,pair.src);else File.Delete(pair.dst);}catch(IOException){}
            }
            throw;
        }
    }
    public static bool SharedStem(Song s)=>Walk(Path.GetDirectoryName(s.FilePath)!,false).Any(x=>IsAudio(x)&&Stem(x)==Stem(s.FilePath)&&!StringComparer.OrdinalIgnoreCase.Equals(x,s.FilePath));
    public static void Recycle(Song song){
        var files=Sidecars(song).ToList();
        if(files.Count>1&&SharedStem(song))throw new IOException(T("Общий текст у двух аудиофайлов","Shared sidecar","Letra compartida"));
        foreach(var file in files)FileSystem.DeleteFile(file,UIOption.OnlyErrorDialogs,RecycleOption.SendToRecycleBin,UICancelOption.ThrowException);
    }
}
