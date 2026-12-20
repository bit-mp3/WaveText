using System.Net;
using System.Xml.Linq;
namespace WaveText;
public record Result(string Artist,string Title,string Album,string Source,string Link,string Details,bool File=false);
public record VersionText(string Provider,string Text);
static class Online
{
    static readonly HttpClient Client=new(new HttpClientHandler{AutomaticDecompression=DecompressionMethods.All}){
        Timeout=Timeout.InfiniteTimeSpan,MaxResponseContentBufferSize=3_000_000};
    static Online(){Client.DefaultRequestHeaders.UserAgent.ParseAdd("WaveText/2.0");}
    static string Q(string value)=>Uri.EscapeDataString(value);
    static string Text(JsonNode? n)=>n is JsonArray a?string.Join(", ",a.Select(Text)):n?.ToString().Replace("\0","").Trim()??"";
    static string Norm(string s)=>Regex.Replace(s.ToLowerInvariant().Replace('ё','е'),@"[^\p{L}\d]+"," ").Trim();
    static string[] Terms(string s)=>Norm(s).Split(' ',StringSplitOptions.RemoveEmptyEntries);
    public static bool Match(string s,string query)=>Terms(query).All(Norm(s).Contains);
    static async Task<JsonNode> Get(string url,CancellationToken cancel){
        async Task<JsonNode> Read(int seconds){
            using var timeout=CancellationTokenSource.CreateLinkedTokenSource(cancel);
            timeout.CancelAfter(TimeSpan.FromSeconds(seconds));
            return JsonNode.Parse(await Client.GetStringAsync(url,timeout.Token))??throw new InvalidDataException();
        }
        try{return await Read(8);}
        catch(Exception ex) when(!cancel.IsCancellationRequested && ex is OperationCanceledException or
            HttpRequestException{StatusCode:null or HttpStatusCode.RequestTimeout or HttpStatusCode.BadGateway or HttpStatusCode.ServiceUnavailable or HttpStatusCode.GatewayTimeout}){
            await Task.Delay(350,cancel);
            return await Read(new Uri(url).Host is "api.deezer.com" or "archive.org"?15:8);
        }
    }
    public static async Task Catalog(string query,Action<Result> send,CancellationToken ct){
        var data=await Get("https://api.deezer.com/search?limit=20&q="+Q(query),ct);
        foreach(var item in data["data"]!.AsArray()){
            string artist=Text(item!["artist"]?["name"]),title=Text(item["title"]);
            if(!Match(artist+" "+title,query)||!long.TryParse(Text(item["id"]),out long id)||id<=0)continue;
            var url="https://www.deezer.com/track/"+id;
            send(new(artist,title,Text(item["album"]?["title"]),"Deezer",url,url));
        }
    }
    public static async Task Archive(string query,Action<Result> send,CancellationToken ct){
        const string archive="https://archive.org";
        string Clause(string value)=>string.Join(" AND ",Terms(value).Distinct().Select(w=>"\""+w+"\""));
        string terms=Clause(query);
        var parts=new Regex(@"\s+[-\u2013\u2014]\s+").Split(query,2);
        var queries=parts.Length==2?
            new[]{$"(creator:({Clause(parts[0])}) AND ({Clause(parts[1])})) OR title:({terms})",$"creator:({Clause(parts[0])}) OR ({terms})"}:
            new[]{$"creator:({terms}) OR title:({terms})",terms};
        var seen=new HashSet<string>();
        int found=0,bad=0;
        foreach(var phrase in queries){
            string q=$"mediatype:audio AND format:Flac AND NOT access-restricted-item:true AND ({phrase})";
            var listing=await Get(archive+"/advancedsearch.php?rows=12&fl%5B%5D=identifier&output=json&q="+Q(q),ct);
            var ids=listing["response"]!["docs"]!.AsArray().Select(d=>Text(d?["identifier"]))
                .Where(x=>Regex.IsMatch(x,@"^[a-zA-Z0-9_][a-zA-Z0-9_.-]*$")&&seen.Add(x)).ToList();
            await Parallel.ForEachAsync(ids,new ParallelOptions{MaxDegreeOfParallelism=5,CancellationToken=ct},async(id,cancel)=>{
                try{
                    var album=await Get(archive+"/metadata/"+id,cancel);
                    var meta=album["metadata"];
                    if(Text(meta?["access-restricted-item"])=="true"||Text(album["is_dark"])=="true")return;
                    foreach(var f in album["files"]!.AsArray()){
                        string path=Text(f?["name"]);
                        if(!path.EndsWith(".flac",StringComparison.OrdinalIgnoreCase)||path.Contains('\\')||path.Split('/').Any(s=>s is "" or "." or "..")||Text(f?["private"]) is "true" or "1")continue;
                        var name=Library.Parts(path);
                        string artist=Text(f?["artist"]),title=Text(f?["title"]);
                        if(artist=="")artist=name.artist!=""?name.artist:Text(meta?["creator"]);
                        if(title=="")title=name.title;
                        if(!Match(artist+" "+title+" "+Path.GetFileNameWithoutExtension(path),query))continue;
                        if(Interlocked.Increment(ref found)>150)return;
                        var target=archive+"/download/"+id+"/"+string.Join("/",path.Split('/').Select(Q));
                        send(new(artist,title,Text(f?["album"]??meta?["title"]),"FLAC · Archive",target,archive+"/details/"+id,true));
                    }
                }catch(Exception) when(!cancel.IsCancellationRequested){Interlocked.Increment(ref bad);}
            });
            if(found>0)return;
        }
        if(bad>0&&bad==seen.Count)throw new IOException("Archive");
    }

    public static async Task<List<VersionText>> Versions(Info track,bool all,CancellationToken ct){
        var results=new List<VersionText>();
        int errors=0;
        var (artist,title,album,duration,_)=track;
        async Task Try(string provider,Func<Task<string?>> action){
            if(!all&&results.Count>0)return;
            ct.ThrowIfCancellationRequested();
            try{
                var text=(await action())?.Trim();
                if(!string.IsNullOrEmpty(text)&&results.All(x=>x.Text!=text))results.Add(new(provider,text));
            }catch(HttpRequestException ex) when(ex.StatusCode==HttpStatusCode.NotFound){}
            catch(Exception) when(!ct.IsCancellationRequested){errors++;}
        }
        await Try("LRCLIB",async()=>{
            string q="https://lrclib.net/api/search?track_name="+Q(title)+(artist==""?"":"&artist_name="+Q(artist));
            var records=(await Get(q,ct)).AsArray().Where(a=>Lyrics.Key(Text(a?["trackName"]))==Lyrics.Key(title) &&
                (artist==""||Lyrics.Key(Text(a?["artistName"]))==Lyrics.Key(artist))&&
                (duration==0||double.TryParse(Text(a?["duration"]),CultureInfo.InvariantCulture,out double t)&&Math.Abs(duration/1000d-t)<2.6))
                .OrderByDescending(a=>Text(a?["albumName"])==album).ToList();
            if(artist==""&&records.Select(a=>Text(a?["artistName"])).Distinct().Count()!=1)return null;
            foreach(var r in records){
                var raw=Text(r?["plainLyrics"]);
                if(raw=="")raw=string.Join('\n',Lyrics.Parse(Text(r?["syncedLyrics"])).Select(x=>x.Text));
                if(raw.Length>0&&results.All(v=>v.Text!=raw))results.Add(new("LRCLIB",raw));
                if(!all&&results.Count>0)break;
            }
            return null;
        });
        if(artist!=""){
            await Try("Lyrics.ovh",async()=>Regex.Replace(Text((await Get($"https://api.lyrics.ovh/v1/{Q(artist)}/{Q(title)}",ct))["lyrics"]),@"(?i)^paroles de la chanson[^\n]*\n",""));
            await Try("Better Lyrics",async()=>{
                string url=$"https://api.betterlyrics.org/getLyrics?s={Q(title)}&a={Q(artist)}&al={Q(album==""?title:album)}&d={Math.Round(duration/1000d)}";
                var xml=Text((await Get(url,ct))["ttml"]);if(xml=="")return null;
                return string.Join('\n',XDocument.Parse(xml).Descendants().Where(x=>x.Name.LocalName=="p").Select(x=>x.Value.Trim()));
            });
            await Try("LyricsHub",()=>Page(artist,title,true,ct));
            await Try("Pesni.net",()=>Page(artist,title,false,ct));
        }
        if(results.Count==0&&errors==(artist==""?1:5))throw new IOException(T("Источники текста недоступны","Lyrics services unavailable","Servicios no disponibles"));
        return results;
    }
    static async Task<string?> Page(string artist,string title,bool hub,CancellationToken ct){
        string host=hub?"https://www.lyricshub.org":"https://www.pesni.net";
        string html=await Client.GetStringAsync(host+(hub?"/search?mode=songs&q="+Q(title):"/search?q="+Q(artist+" "+title)),ct);
        var links=Regex.Matches(html,@"(?is)<a\b[^>]*?href=[""']([^""']+)[""'][^>]*>(.*?)</a>",RegexOptions.None,TimeSpan.FromSeconds(1));
        var seen=new HashSet<string>();
        foreach(Match m in links){
            string href=WebUtility.HtmlDecode(m.Groups[1].Value);
            if(!Uri.TryCreate(new Uri(host),href,out var url)||url.GetLeftPart(UriPartial.Authority)!=host||
                !url.AbsolutePath.StartsWith(hub?"/lyrics/":"/text/"))continue;
            string label=Lyrics.Key(WebUtility.HtmlDecode(Regex.Replace(m.Groups[2].Value,"<[^>]+>"," ")));
            if(label!=Lyrics.Key(title)&&label!=Lyrics.Key(artist+title)&&label!=Lyrics.Key(title+artist))continue;
            if(!seen.Add(href))continue;
            if(seen.Count>3)break;
            string page=await Client.GetStringAsync(url,ct);
            foreach(Match script in Regex.Matches(page,@"(?is)<script[^>]+application/ld\+json[^>]*>(.*?)</script>")){
                JsonNode? doc;
                try{doc=JsonNode.Parse(script.Groups[1].Value);}catch(JsonException){continue;}
                foreach(var rec in Objects(doc)){
                    if(Lyrics.Key(Text(rec["name"]))!=Lyrics.Key(title))continue;
                    var credit=rec[hub?"byArtist":"composer"];
                    if(!Objects(credit).Any(x=>Lyrics.Key(Text(x["name"]))==Lyrics.Key(artist))&&Lyrics.Key(Text(credit))!=Lyrics.Key(artist))continue;
                    var lyr=rec["lyrics"];string raw=Text(lyr is JsonObject?lyr["text"]:lyr);
                    if(raw!="")return raw;
                    if(hub&&Regex.Match(page,@"href=[""'](/download/[^/""']+-\d+\.lrc)[""']") is {Success:true} down){
                        var lrc=await Client.GetStringAsync(host+down.Groups[1].Value,ct);
                        return string.Join('\n',Lyrics.Parse(lrc).Select(r=>r.Text));
                    }
                }
            }
        }
        return null;
    }
    static IEnumerable<JsonObject> Objects(JsonNode? n){
        if(n is JsonObject o){
            yield return o;
            foreach(var v in o.SelectMany(p=>Objects(p.Value)))yield return v;
        }
        if(n is JsonArray list)foreach(var v in list.SelectMany(Objects))yield return v;
    }
}
