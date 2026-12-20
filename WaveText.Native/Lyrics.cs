namespace WaveText;

public sealed class Cue
{
    public string Text { get; set; } = "";
    public List<int> Times { get; set; } = [];
    public int End { get; set; }
    public bool Weak { get; set; }
    public List<int> ReviewWords { get; set; } = [];
    [System.Text.Json.Serialization.JsonIgnore]
    public string? ReviewHint {
        get {
            if(!Weak)return null;
            if(ReviewWords.Count==0)return T("Проверьте время строки","Review line timing","Revisa el tiempo de la línea");
            var words=Lyrics.Words(Text);
            return T("Проверьте время слов","Check word timing","Revisa el tiempo de las palabras")+" · "+
                string.Join(", ",ReviewWords.Where(i=>i>=0 && i<words.Length).Select(i=>words[i].Value));
        }
    }
    public int Start => Times.Count == 0 ? 0 : Times[0];
    public string Stamp => Lyrics.Stamp(Start);
    public Cue Copy() => new(){Text=Text, End=End, Weak=Weak, ReviewWords=[..ReviewWords], Times=[..Times]};
}

public static class Lyrics
{
    static readonly Regex line = new(@"\[(\d{1,5}:[0-5]\d(?:[.,]\d{1,3})?)\]");
    static readonly Regex word = new(@"<(\d{1,5}:[0-5]\d(?:[.,]\d{1,3})?)>");
    public static string Key(string value) => string.Concat(value.Normalize().ToLowerInvariant().Replace('ё','е').Where(char.IsLetterOrDigit));
    public static string[] Lines(string s) => s.Split('\n',StringSplitOptions.TrimEntries|StringSplitOptions.RemoveEmptyEntries)
        .Where(x=>!Regex.IsMatch(x,@"^\[[^\[\]]+\]$") && Key(x).Length>0).ToArray();
    public static Match[] Words(string s) => Regex.Matches(s,@"\S+").Where(x=>Key(x.Value).Length>0).ToArray();
    public static string Stamp(int ms)
    {
        long ticks = (Math.Max(0,ms)+5L)/10;
        return $"{ticks/6000:00}:{ticks/100%60:00}.{ticks%100:00}";
    }
    public static int Time(string s)
    {
        var m=Regex.Match(s.Trim(),@"^(\d{1,5}):([0-5]\d)(?:[.,](\d{1,3}))?$");
        if(!m.Success) throw new FormatException(T("Формат времени 00:12.50","Use 00:12.50","Usa 00:12.50"));
        return checked(int.Parse(m.Groups[1].Value)*60000+int.Parse(m.Groups[2].Value)*1000+int.Parse(m.Groups[3].Value.PadRight(3,'0')));
    }
    public static string Read(string path)
    {
        if(new FileInfo(path).Length>8_000_000) throw new InvalidDataException(T("Слишком большой текст","Text too large","Texto demasiado grande"));
        try { return File.ReadAllText(path,new UTF8Encoding(false,true)); }
        catch(DecoderFallbackException){return File.ReadAllText(path,Encoding.GetEncoding(1251));}
    }
    public static List<Cue> Parse(string s)
    {
        var rows=new List<Cue>();
        foreach(var raw in s.Split('\n',StringSplitOptions.TrimEntries)){
            var stamps=line.Matches(raw);
            if(stamps.Count==0)continue;
            var text=line.Replace(raw,"");
            var words=word.Matches(text).Select(x=>Time(x.Groups[1].Value)).ToArray();
            text=word.Replace(text,"").Trim();
            if(text.Length==0)continue;
            foreach(Match m in stamps){
                int first=Time(m.Groups[1].Value);
                var times=words.Length>0 && words.Length==Words(text).Length && stamps.Count==1 && words.SequenceEqual(words.Order()) ? words.ToList() : [first];
                rows.Add(new Cue{Text=text,Times=times});
            }
        }
        rows=rows.OrderBy(r=>r.Start).ToList();
        for(int i=rows.Count-4;i>=0;i--){
            if(rows[i].Text=="3" && rows[i+1].Text=="2" && rows[i+2].Text=="1" &&
               Enumerable.Range(1,3).All(k=>rows[i+k].Start-rows[i].Start==k*1000))rows.RemoveRange(i,3);
        }
        for(int i=0;i<rows.Count;i++)rows[i].End=Math.Min(i+1<rows.Count?rows[i+1].Start:int.MaxValue,rows[i].Times[^1]+(rows[i].Times.Count>1?400:2500));
        return rows;
    }
    static readonly Regex playerTag = new(@"(?m)^\[re:WaveText delay=(\d{1,4})ms\][ \t]*(?:\r?\n|$)");
    static readonly Regex offsetTag = new(@"(?im)^\[offset\s*:\s*([+-]?\d+)\][ \t]*(?:\r?\n|$)");
    static readonly Regex playerTime = new(@"(\[|<)(\d{1,5}):([0-5]\d)(?:[.,:](\d{1,3}))?(\]|>)");
    // Both the line and word timestamps must work in players that ignore [offset:].
    // The editor tag lets us change or remove our delay instead of adding it twice.
    public static string ForPlayer(string text,int delayMs){
        var previous=playerTag.Match(text);
        if(delayMs==0&&!previous.Success)return text;
        int old=previous.Success?int.Parse(previous.Groups[1].Value):0;
        var offset=offsetTag.Match(text);
        if(previous.Success&&old==delayMs&&!offset.Success)return text;
        int delta=checked(delayMs-old-(offset.Success?int.Parse(offset.Groups[1].Value):0));
        bool found=false;
        string result=playerTime.Replace(offsetTag.Replace(playerTag.Replace(text,""),""),match=>{
            var g=match.Groups;
            string left=g[1].Value,right=g[5].Value;
            if((left+right) is not ("[]" or "<>"))return match.Value;
            found|=left=="[";
            int ms=Math.Max(0,checked(Time($"{g[2].Value}:{g[3].Value}."+g[4].Value.PadRight(3,'0'))+delta));
            string stamp=ms%10==0?Stamp(ms):$"{ms/60000:00}:{ms/1000%60:00}.{ms%1000:000}";
            return left+stamp+right;
        });
        if(!found)throw new InvalidDataException(T("В LRC нет таймкодов","No LRC timestamps","El LRC no tiene marcas de tiempo"));
        if(delayMs>0)result+=(result.EndsWith('\n')?"":"\n")+$"[re:WaveText delay={delayMs}ms]\n";
        return result;
    }
    public static bool UpdatePlayerFile(string path,int delayMs,string backupFolder){
        var info=new FileInfo(path);
        if(!info.Extension.Equals(".lrc",StringComparison.OrdinalIgnoreCase)||info.Attributes.HasFlag(FileAttributes.ReparsePoint)||info.Length>8_000_000)
            throw new InvalidDataException(T("Проверьте файл LRC","Check the LRC file","Comprueba el LRC"));
        var original=File.ReadAllBytes(path);
        var text=Read(path);
        var updated=ForPlayer(text,delayMs);
        if(text==updated)return false;
        Directory.CreateDirectory(backupFolder);
        using(var backup=new FileStream(Path.Combine(backupFolder,info.Name),FileMode.CreateNew,FileAccess.Write,FileShare.None)){
            backup.Write(original);backup.Flush(true);
        }
        if(!File.ReadAllBytes(path).AsSpan().SequenceEqual(original))
            throw new IOException(T("LRC изменился","LRC changed","El LRC ha cambiado"));
        Atomic(path,updated,true);
        return true;
    }
    public static string Render(IList<Cue> rows,bool enhanced,bool countdown,int delayMs=0)
    {
        if(rows.Count==0)throw new InvalidDataException(T("Нет таймкодов","No timestamps","Sin marcas"));
        int previous=0,last=-1;
        var b=new StringBuilder();
        foreach(var row in rows){
            if(row.Times.Count==0 || row.Start<last || row.Times.Any(t=>t<0) || !row.Times.SequenceEqual(row.Times.Order()))
                throw new InvalidDataException(T("Проверьте порядок таймкодов","Check timestamp order","Comprueba el orden de las marcas"));
            var words=Words(row.Text);
            bool timed=enhanced && words.Length>0 && row.Times.Count==words.Length;
            if(countdown && row.Start-previous>=10000)
                for(int n=3;n>=1;n--){
                    string tag=Stamp(row.Start-1000*n);
                    b.Append($"[{tag}]").Append(timed?$"<{tag}>":"").Append(n).Append('\n');
                }
            b.Append($"[{row.Stamp}]");
            if(timed){
                int cursor=0;
                for(int k=0;k<words.Length;k++){
                    int next=k==0?0:words[k].Index;
                    b.Append(row.Text,cursor,next-cursor).Append($"<{Stamp(row.Times[k])}>");
                    cursor=next;
                }
                b.Append(row.Text[cursor..]);
            } else b.Append(row.Text);
            b.Append('\n');
            last=row.Times[^1];
            previous=Math.Max(previous,Math.Max(last,row.End));
        }
        return ForPlayer(b.ToString(),delayMs);
    }
    public static void Atomic(string path,string text,bool replace=false)
    {
        string tmp=Path.Combine(Path.GetDirectoryName(path)!, $".wavetext-{Guid.NewGuid():N}.tmp");
        try{
            using(var f=new FileStream(tmp,FileMode.CreateNew,FileAccess.Write,FileShare.None)){
                f.Write(Encoding.UTF8.GetBytes(text));f.Flush(true);
            }
            File.Move(tmp,path,replace);
        }finally{if(File.Exists(tmp))File.Delete(tmp);}
    }

    // Global monotone matching of supplied words to whisper.cpp timestamps.
    // Unknown runs interpolate only between anchors, never replace the user's text.
    public static List<Cue> Align(string lyrics,List<Spoken> detected,int duration)
    {
        var lines=Lines(lyrics);
        var groups=lines.Select(Words).ToArray();
        var expected=groups.SelectMany(x=>x).Select(w=>Key(w.Value)).ToArray();
        int n=expected.Length,m=detected.Count;
        if(n==0||m==0 || (long)n*m>36_000_000)throw new InvalidDataException(T("Не удалось сопоставить слова","Cannot match words","No se pudieron alinear las palabras"));
        int[] previous=new int[m+1],current=new int[m+1];
        var path=new byte[n+1,m+1];
        for(int i=1;i<=n;i++){
            string a=expected[i-1];
            for(int j=1;j<=m;j++){
                string b=detected[j-1].Key;
                int score=a==b? Math.Min(9,a.Length+2) :
                    Math.Min(a.Length,b.Length)>=5 && Math.Abs(a.Length-b.Length)<=2 && a.AsSpan(0,4).SequenceEqual(b.AsSpan(0,4)) ? 2 : 0;
                int best=previous[j];byte step=1;
                if(current[j-1]>best){best=current[j-1];step=2;}
                if(score>0 && previous[j-1]+score>=best){best=previous[j-1]+score;step=(byte)(a==b?3:4);}
                current[j]=best;path[i,j]=step;
            }
            (previous,current)=(current,previous);
        }
        int[] marks=Enumerable.Repeat(-1,n).ToArray(),ends=new int[n];
        bool[] weak=Enumerable.Repeat(true,n).ToArray();
        for(int i=n,j=m;i>0&&j>0;){
            byte step=path[i,j];
            if(step==1){i--;continue;}
            if(step==2){j--;continue;}
            var d=detected[--j];--i;
            marks[i]=Math.Clamp(d.Start,0,duration); ends[i]=Math.Clamp(d.End,marks[i],duration);
            weak[i]=step!=3||d.End<=d.Start;
        }
        int matches=marks.Count(t=>t>=0);
        if(matches*2<n)throw new InvalidDataException(T("Совпало меньше половины слов. Проверьте текст или выберите «Точнее».","Fewer than half the words match. Check the lyrics or use Accurate.","Coincide menos de la mitad del texto. Revisa la letra o usa Preciso."));
        int last=-1;
        for(int i=0;i<=n;i++){
            if(i<n&&marks[i]<0)continue;
            int right=i==n?Math.Min(duration,(last>=0?ends[last]:0)+400*(i-last)):marks[i];
            int left=last<0?Math.Max(0,right-400*i):Math.Min(right,Math.Max(marks[last]+10,ends[last]));
            for(int k=last+1;k<i;k++){
                marks[k]=left+(int)((long)(right-left)*(k-last-1)/(i-last-1));
                ends[k]=Math.Min(right,marks[k]+320);
            }
            last=i;
        }
        var result=new List<Cue>();int at=0;
        for(int i=0;i<lines.Length;i++){
            int length=groups[i].Length;
            if(length<1)continue;
            for(int k=at;k<at+length;k++)if(k>0&&marks[k]<=marks[k-1]){
                marks[k]=Math.Min(duration,marks[k-1]+10);weak[k]=true;
            }
            var review=Enumerable.Range(0,length).Where(i=>weak[at+i]).ToList();
            result.Add(new(){Text=lines[i],Times=marks[at..(at+length)].ToList(),End=ends[at+length-1],Weak=review.Count>0,ReviewWords=review});
            at+=length;
        }
        return result;
    }
}
public record Spoken(string Key,int Start,int End);
