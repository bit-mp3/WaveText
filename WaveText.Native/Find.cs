namespace WaveText;
public partial class Shell
{
    FrameworkElement findPage=null!;
    TextBox query=null!;
    ComboBox site=null!;
    TextBlock webMessage=null!,resultsHint=null!;
    ListBox results=null!;
    Button go=null!,visit=null!,sourceInfo=null!,external=null!;
    CancellationTokenSource web=new();
    bool searching,manualPick;
    readonly ObservableCollection<Result> hits=[];
    void MakeSearch(){
        searching=false;hits.Clear();
        site=Combo(T("Источник","Source","Fuente"),[T("Оба сайта","Both sites","Ambos sitios"),"Internet Archive","Deezer",T("Моя библиотека","My library","Mi biblioteca")]);
        var top=Row("* 198",Label(T("Поиск FLAC","Find FLAC","Buscar FLAC"),21,"Ink",true),site);
        query=Entry(T("Исполнитель или название","Artist or title","Artista o canción"));query.FontSize=16;
        go=Btn(T("Найти","Search","Buscar"),async()=>await SearchOnline(),"a");
        go.MinWidth=116;
        query.KeyDown+=async(_,e)=>{if(e.Key==Key.Enter){e.Handled=true;await SearchOnline();}};
        var line=Row("* a",query,go);
        webMessage=Label("",13,"Muted");webMessage.TextWrapping=TextWrapping.Wrap;
        var hint=Label(T("Internet Archive даёт ссылки на FLAC. В Deezer открывается страница трека.","Internet Archive links to FLAC files. Deezer opens song pages.","Internet Archive ofrece FLAC. Deezer abre páginas de canciones."),13,"Muted");
        hint.TextWrapping=TextWrapping.Wrap;
        results=List("ResultRow",T("Результаты","Results","Resultados"));results.ItemsSource=hits;
        results.PreviewMouseDown+=(_,_)=>manualPick=true;results.PreviewKeyDown+=(_,_)=>manualPick=true;
        results.SelectionChanged+=(_,_)=>ResultActions();
        results.MouseDoubleClick+=async(_,_)=>await OpenResult();
        results.KeyDown+=async(_,e)=>{if(e.Key==Key.Enter)await OpenResult();};
        resultsHint=Label(SearchTip,17,"Muted");
        resultsHint.TextWrapping=TextWrapping.Wrap;resultsHint.TextAlignment=TextAlignment.Center;
        resultsHint.HorizontalAlignment=HorizontalAlignment.Center;resultsHint.IsHitTestVisible=false;
        var list=new Grid();list.Add(results);list.Add(resultsHint);
        visit=Btn("",async()=>await OpenResult(),"a");
        sourceInfo=Btn(T("Страница записи","Item details","Página del archivo"),()=>{if(results.SelectedItem is Result r)Visit(r.Details);});
        external=Btn(T("Искать в Monochrome","Search Monochrome","Buscar en Monochrome"),()=>{
            string q=results.SelectedItem is Result item?item.Artist+" "+item.Title:query.Text.Trim();
            if(q!="")Visit("https://monochrome.st/search/"+Uri.EscapeDataString(q));
        },"t");
        query.TextChanged+=(_,_)=>ClearHits();site.SelectionChanged+=(_,_)=>ClearHits();
        var foot=Wrap(visit,sourceInfo,external);
        findPage=Card(Col("a a a * a a",top,line,hint,list,webMessage,foot),20);
        ResultActions();
    }
    string SearchTip=>T("Введите исполнителя и название песни","Enter the artist and song title","Escribe el artista y el título");
    void ClearHits(){
        if(searching)return;
        hits.Clear();webMessage.Text="";resultsHint.Text=SearchTip;resultsHint.Visibility=Shown;
        go.Content=T("Найти","Search","Buscar");ResultActions();
    }
    void ResultActions(){
        var r=results.SelectedItem as Result;
        visit.Content=site.SelectedIndex==3?T("Открыть трек","Open track","Abrir pista"):r?.Source=="Deezer"||site.SelectedIndex==2?
            T("Открыть в Deezer","Open in Deezer","Abrir en Deezer"):T("Открыть FLAC","Open FLAC","Abrir FLAC");
        visit.IsEnabled=r!=null;sourceInfo.Visibility=site.SelectedIndex>=2?Gone:Shown;
        sourceInfo.IsEnabled=r?.File==true;external.IsEnabled=query.Text.Trim().Length!=0;
    }
    static void Visit(string url){
        if(!Uri.TryCreate(url,UriKind.Absolute,out var uri)||uri.Scheme!="https"||uri.Host is not ("archive.org" or "www.deezer.com" or "monochrome.st"))return;
        Process.Start(new ProcessStartInfo(uri.AbsoluteUri){UseShellExecute=true});
    }
    async Task OpenResult(){
        if(results.SelectedItem is not Result r)return;
        if(site.SelectedIndex==3){web.Cancel();await OpenAudio(r.Link);}
        else Visit(r.Link);
    }
    void SetSearch(bool value){
        searching=value;query.IsReadOnly=value;site.IsEnabled=!value;
        go.Content=value?T("Остановить","Stop","Detener"):T("Найти","Search","Buscar");
    }
#if NATIVE_CHECKS
    bool simulateOutage;
#endif
    async Task SearchOnline(){
        if(searching){web.Cancel();SetSearch(false);webMessage.Text=T("Остановлено","Stopped","Detenido");return;}
        string q=Regex.Replace(query.Text.Trim(),@"(?i)^\d{1,3}[.)_-]\s+|\.(flac|mp3|wav|m4a|ogg)$","");
        int provider=site.SelectedIndex;
        if(provider!=3&&Lyrics.Key(q).Length==0){query.Focus();return;}
        web.Cancel();web=new();var ct=web.Token;manualPick=false;
        var previous=provider==3?Array.Empty<Result>():hits.ToArray();
        hits.Clear();SetSearch(true);webMessage.Text=T("Ищу треки…","Searching…","Buscando…");resultsHint.Visibility=Gone;
        var paths=session.Folders.Keys.Where(Directory.Exists).ToList();
        var errors=new System.Collections.Concurrent.ConcurrentBag<string>();
        var seen=new HashSet<string>();
        void AddHit(Result item){
            Dispatcher.InvokeAsync(()=>{
                if(ct.IsCancellationRequested||!seen.Add(item.Link))return;
                int insert=item.File&&provider!=3?hits.TakeWhile(h=>h.File).Count():hits.Count;
                hits.Insert(insert,item);
                if(hits.Count==1||insert==0&&!manualPick){results.SelectedItem=item;results.ScrollIntoView(item);}
            });
        }
        async Task Local(){
            var visited=new HashSet<string>(StringComparer.OrdinalIgnoreCase);
            foreach(string path in paths)
                foreach(var f in Library.Walk(path)){
                    ct.ThrowIfCancellationRequested();
                    if(!f.EndsWith(".flac",StringComparison.OrdinalIgnoreCase)||!visited.Add(f))continue;
                    try{
                        var t=await Engine.Metadata(f,ct);
                        if(t.Codec=="flac"&&Online.Match(t.Name+" "+Path.GetFileNameWithoutExtension(f),q))
                            AddHit(new(t.Artist,t.Title,t.Album,"FLAC",f,"",true));
                    }catch(Exception) when(!ct.IsCancellationRequested){}
                }
        }
        async Task Attempt(string source,Func<Task> run){
            try{
#if NATIVE_CHECKS
                if(simulateOutage)throw new HttpRequestException();
#endif
                await Task.Run(run,ct);
            }
            catch(Exception) when(!ct.IsCancellationRequested){errors.Add(source);}
        }
        try{
            var jobs=new List<Task>();
            if(provider is 0 or 1)jobs.Add(Attempt("Internet Archive",()=>Online.Archive(q,AddHit,ct)));
            if(provider is 0 or 2)jobs.Add(Attempt("Deezer",()=>Online.Catalog(q,AddHit,ct)));
            if(provider==3)jobs.Add(Attempt(site.Text,Local));
            await Task.WhenAll(jobs);await System.Windows.Threading.Dispatcher.Yield();
            if(ct.IsCancellationRequested)return;
            bool restored=false;
            if(!errors.IsEmpty){
                foreach(var item in previous){
                    if(!errors.Contains(item.File?"Internet Archive":"Deezer")||!seen.Add(item.Link))continue;
                    hits.Insert(item.File?hits.TakeWhile(h=>h.File).Count():hits.Count,item);
                    if(hits.Count==1||item.File&&!manualPick&&results.SelectedItem is Result {File:false})results.SelectedItem=item;
                    restored=true;
                }
            }
            int files=hits.Count(h=>h.File);
            webMessage.Text=$"FLAC   {files}    ·    Deezer   {hits.Count-files}"+
                (errors.IsEmpty?"":"     "+T("Нет ответа от ","No response from ","Sin respuesta de ")+string.Join(", ",errors));
            if(restored)webMessage.Text+="   ·   "+T("Показаны и прошлые результаты","Includes previous results","Incluye resultados anteriores");
            if(hits.Count==0){
                resultsHint.Visibility=Shown;
                resultsHint.Text=errors.IsEmpty?T("Совпадений нет. Попробуйте сократить запрос.","No matches. Try fewer words.","Sin coincidencias. Usa menos palabras."):
                    T("Не удалось получить ответ. Повторите поиск.","No response. Try the search again.","Sin respuesta. Vuelve a buscar.");
            }
        }catch(OperationCanceledException){}
        finally{if(!ct.IsCancellationRequested){
            SetSearch(false);
            if(!errors.IsEmpty)go.Content=T("Повторить","Retry","Reintentar");
            ResultActions();
        }}
    }
}
