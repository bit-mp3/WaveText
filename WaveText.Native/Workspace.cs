namespace WaveText;
public partial class Shell
{
    void UpdateFolders(){
        changing=true;
        folders.ItemsSource=session.Folders.Keys.Select(p=>Path.GetFileName(Path.TrimEndingDirectorySeparator(p)) is {Length:>0} name?name:p).ToList();
        folders.SelectedIndex=session.Folders.Keys.ToList().IndexOf(folder);folders.ToolTip=folder;
        changing=false;
    }
    void ScheduleSave(){if(!closed&&!building){saveTimer.Stop();saveTimer.Start();}}
    void Remember(){
        if(current==null&&dirty)session.Loose=new(lastText,cues.Select(c=>c.Copy()).ToList());
        if(current!=null&&dirty)session.Drafts[current.FilePath]=new(lastText,cues.Select(c=>c.Copy()).ToList());
        if(session.Folders.TryGetValue(folder,out var saved)){
            saved.Filter=filter;
            if(current!=null){saved.Track=current.FilePath;if(!loading)saved.Position=player.Position;}
            foreach(var s in songs){
                if(s.Status is "error" or "missing" or "saved")saved.Results[s.FilePath]=s.Status;
                else if(s.Status is "existing" or "ready" or "wait")saved.Results.Remove(s.FilePath);
            }
        }
    }
    bool Persist(){
        try{Remember();session.Save();return true;}catch(Exception ex){Post(ex.Message,true);return false;}
    }
    async Task ChooseFolder(){var path=PickDir(this,folder);if(path!=null){SelectTab(0);showEditor=false;Fit();await OpenFolder(path);}}
    async Task PickMusic(){
        var path=PickFile(this,T("Музыка","Music","Música")+"|"+Library.FileMask);
        if(path!=null)await OpenAudio(path);
    }
    async Task OpenAudio(string path){
        SelectTab(0);showEditor=true;Fit();
        var song=songs.FirstOrDefault(x=>x.FilePath.Equals(path,StringComparison.OrdinalIgnoreCase));
        if(song==null)await OpenFolder(Path.GetDirectoryName(path)!,path);
        else{SelectSong(song);await Choose(song);}
    }
    void SelectSong(Song s){
        changing=true;library.SelectedItem=s;if(visible.Contains(s))library.ScrollIntoView(s);changing=false;UpdateSelection();
    }
    async Task OpenFolder(string path,string? preferred=null){
        if(!Directory.Exists(path)){Post(T("Папка недоступна","Folder unavailable","Carpeta no disponible"),true);UpdateFolders();return;}
        if(queue!=null){Post(T("Сначала остановите очередь","Stop the queue first","Detén la cola primero"));UpdateFolders();return;}
        if(current==null&&dirty&&lastText.Length>0&&!Confirm(this,T("Текст не привязан к треку. Открыть папку и отложить его?","Set aside the unassigned lyrics and open this folder?","¿Guardar la letra sin pista y abrir la carpeta?"))){UpdateFolders();return;}
        Remember();scan.Cancel();scan=new();var ct=scan.Token;
        prepare.Cancel();lookup.Cancel();player.Dispose();current=null;dirty=false;cues=[];lastText="";revision++;
        folder=path;browserFolder=path;session.Active=folder;
        if(!session.Folders.TryGetValue(path,out var saved))session.Folders[path]=saved=new();
        UpdateFolders();changing=true;search.Clear();filter=preferred==null&&filters.Contains(saved.Filter)?saved.Filter:"all";states.SelectedIndex=Array.IndexOf(filters,filter);changing=false;
        songs.Clear();RefreshList();ShowSong();
        Post(T("Читаю папку…","Reading folder…","Leyendo carpeta…"));
        try{
            var input=await Task.Run(()=>Library.Scan(path,true,ct),ct);
            if(ct.IsCancellationRequested)return;
            foreach(var song in input){
                if(saved.Results.TryGetValue(song.FilePath,out var r)&&(song.Status=="wait"&&r is "error" or "missing"||song.Status=="existing"&&r=="saved"))song.Status=r;
                if(session.Drafts.ContainsKey(song.FilePath))song.Status="ready";
            }
            songs.AddRange(input);RefreshList();
            var first=input.FirstOrDefault(x=>StringComparer.OrdinalIgnoreCase.Equals(x.FilePath,preferred??saved.Track))??visible.FirstOrDefault()??input.FirstOrDefault();
            Post(T("Треков в папке","Tracks in folder","Pistas en carpeta")+"  "+songs.Count);
            if(first!=null){SelectSong(first);_=Choose(first,preferred==null&&first.FilePath==saved.Track?saved.Position:0);}
            _=Enrich(input,ct);
        }catch(OperationCanceledException){}catch(Exception ex){if(!ct.IsCancellationRequested)Post(ex.Message,true);}
    }
    async Task Enrich(List<Song> input,CancellationToken ct){
        try{
            await Parallel.ForEachAsync(input,new ParallelOptions{MaxDegreeOfParallelism=2,CancellationToken=ct},async(song,cancel)=>{
                try{
                    var info=await Engine.Metadata(song.FilePath,cancel);
                    var art=await Engine.Cover(song.FilePath,cancel);
                    if(!cancel.IsCancellationRequested)await Dispatcher.InvokeAsync(()=>{
                        song.Art=art;song.Update(info);
                        if(song==current)ShowTrackInfo();
                    });
                }catch(Exception) when(!cancel.IsCancellationRequested){}
            });
            if(!ct.IsCancellationRequested&&(filter=="duplicates"||search.Text!=""))RefreshList();
        }catch(OperationCanceledException){}catch(Exception ex){if(!ct.IsCancellationRequested)Post(ex.Message,true);}
    }
    IEnumerable<Song> Filter(IEnumerable<Song> input,string key)=>key switch{
        "all"=>input,
        "new"=>input.Where(s=>!File.Exists(s.Lrc)),
        "duplicates"=>input.GroupBy(s=>Lyrics.Key(s.Name)).Where(g=>g.Count()>1).SelectMany(g=>g),
        _=>input.Where(s=>s.Status==key)};
    void RefreshList(){
        if(changing||building||closed)return;
        var marked=library.SelectedItems.Cast<Song>().ToHashSet();
        string q=search.Text.Trim();
        visible=Filter(songs,filter).Where(s=>q==""||Online.Match(s.Name,q)).ToList();
        changing=true;
        library.ItemsSource=visible;
        foreach(var s in visible.Where(marked.Contains))library.SelectedItems.Add(s);
        changing=false;UpdateSelection();
        empty.Text=songs.Count==0?T("Откройте папку с музыкой или перетащите её сюда","Open or drop a music folder here","Abre o arrastra una carpeta de música"):T("Нет совпадений","No matches","Sin coincidencias");
        empty.Visibility=visible.Count==0?Shown:Gone;
        count.Text=visible.Count==songs.Count?$"{songs.Count}":$"{visible.Count}/{songs.Count}";
    }
    List<Song> Chosen(bool allowAll=false)=>library.SelectedItems.Count>0?library.SelectedItems.Cast<Song>().ToList():allowAll?[..visible]:[];
    void UpdateSelection(){
        int n=library.SelectedItems.Count;
        selected.Text=T("Выбрано","Selected","Selección")+"  "+n;
        sync.Content=T("Создать LRC","Create LRC","Crear LRC")+(n>0?$" ({n})":"");
        sync.IsEnabled=visible.Count>0&&queue==null&&!fileBusy;
        copyCard.IsEnabled=visible.Count>0&&!fileBusy&&queue==null;
        unselect.IsEnabled=n>0;selectAll.IsEnabled=visible.Count>0;
        detail.Text=current?.Detail??"";detail.ToolTip=detail.Text;
        detail.Visibility=detail.Text!=""&&selectRow.Visibility==Shown?Shown:Gone;
    }
    static Draft LoadDraft(Song s){
        if(File.Exists(s.Lrc)){
            var list=Lyrics.Parse(Lyrics.ForPlayer(Lyrics.Read(s.Lrc),0));
            if(list.Count>0)return new(string.Join('\n',list.Select(x=>x.Text)),list,false);
        }
        var txt=s.Txt??Path.ChangeExtension(s.FilePath,".txt");
        return new(File.Exists(txt)?Lyrics.Read(txt):"",[],false);
    }
    async Task Choose(Song song,int position=0){
        Remember();prepare.Cancel();lookup.Cancel();prepare=new();
        var token=prepare.Token;player.Dispose();current=song;loading=true;revision++;
        try{
            var d=session.Drafts.GetValueOrDefault(song.FilePath)??LoadDraft(song);
            lastText=d.Text;cues=d.Rows.Select(x=>x.Copy()).ToList();dirty=d.Dirty;
        }catch(Exception ex){lastText="";cues=[];dirty=false;Post(ex.Message,true);}
        watchingTab=cues.Count>0;ShowSong();
        try{
            var audio=await Task.Run(()=>Engine.Prepare(song.FilePath,token),token);
            if(token.IsCancellationRequested){Engine.Drop(audio.Path);return;}
            player.Open(audio);Seek(position);
        }catch(OperationCanceledException){}catch(Exception ex){if(!token.IsCancellationRequested)Post(ex.Message,true);}
        finally{if(!token.IsCancellationRequested){loading=false;UpdatePlay(true);ScheduleSave();}}
    }
    void ShowTrackInfo(){
        currentDisc.Content=current;
        trackTitle.Text=current?.Title??T("Выберите трек","Select a track","Elige una pista");
        trackTitle.ToolTip=current?.Name??trackTitle.Text;
        artistLine.Text=current?.Artist??"";artistLine.Visibility=artistLine.Text==""?Gone:Shown;
    }
    void ShowSong(){
        ShowTrackInfo();
        editing=true;text.Text=lastText;editing=false;RefreshTimeline();ShowTiming(watchingTab);
        UpdateSelection();UpdatePlay(true);
    }
    void SetDraft(string value,List<Cue> rows){
        lastText=value;cues=rows;dirty=true;revision++;watchingTab=cues.Count>0;
        if(current!=null)current.Status=rows.Any(s=>s.Weak)?"check":"ready";
        ShowSong();ScheduleSave();
    }
    void ImportText(string path){
        try{
            string body=Lyrics.Read(path);
            var parsed=Lyrics.Parse(Lyrics.ForPlayer(body,0));
            if(text.Text.Length>0 && !Confirm(this,T("Заменить текст в редакторе?","Replace editor text?","¿Sustituir la letra?")))return;
            SetDraft(parsed.Count>0?string.Join('\n',parsed.Select(x=>x.Text)):body,parsed);
        }catch(Exception ex){Post(ex.Message,true);}
    }
    async Task FindText(){
        if(current==null){Post(T("Сначала выберите трек","Select a track first","Elige una pista"));return;}
        var song=current;long start=revision;lookup.Cancel();lookup=new();var ct=lookup.Token;
        Post(T("Ищу текст в пяти источниках…","Searching five lyrics sources…","Buscando en cinco fuentes…"));
        try{
            var tag=song.Tags??await Engine.Metadata(song.FilePath,ct);
            var options=await Task.Run(()=>Online.Versions(tag,true,ct),ct);
            if(ct.IsCancellationRequested||start!=revision)return;
            if(options.Count==0){Post(T("Текст не найден","No lyrics found","Letra no encontrada"));return;}
            int which=0;
            if(options.Count>1||lastText.Length>0){
                var w=Dialog(this,T("Варианты текста","Lyrics versions","Versiones de la letra"),620,560);
                var choice=Combo(w.Title,options.Select((v,i)=>$"{i+1}   {v.Provider}"));
                var box=Entry(w.Title,options[0].Text);box.IsReadOnly=true;box.VerticalContentAlignment=VerticalAlignment.Top;
                box.AcceptsReturn=true;box.TextWrapping=TextWrapping.Wrap;box.VerticalScrollBarVisibility=ScrollBarVisibility.Auto;
                choice.SelectionChanged+=(_,_)=>box.Text=options[choice.SelectedIndex].Text;
                w.Content=Card(Col("a * a",choice,box,Btn(T("Использовать","Use lyrics","Usar letra"),()=>w.DialogResult=true,"a")));
                if(w.ShowDialog()!=true)return;which=choice.SelectedIndex;
            }
            if(start==revision){SetDraft(options[which].Text,[]);Post(options[which].Provider);}
        }catch(OperationCanceledException){}catch(Exception ex){if(!ct.IsCancellationRequested)Post(ex.Message,true);}
    }
    void SaveLrc(){
        if(current==null||cues.Count==0)return;
        try{
            var dialog=new Microsoft.Win32.SaveFileDialog{FileName=Path.GetFileName(current.Lrc),InitialDirectory=Path.GetDirectoryName(current.Lrc),Filter="LRC|*.lrc",DefaultExt=".lrc",OverwritePrompt=true};
            if(dialog.ShowDialog(this)!=true)return;
            if(!Path.GetExtension(dialog.FileName).Equals(".lrc",StringComparison.OrdinalIgnoreCase))throw new IOException(T("Выберите файл .lrc","Choose an .lrc file","Elige un archivo .lrc"));
            Lyrics.Atomic(dialog.FileName,Lyrics.Render(cues,session.Enhanced,session.Countdown,session.WordDelayMs),true);
            if(dialog.FileName.Equals(current.Lrc,StringComparison.OrdinalIgnoreCase)){
                session.Drafts.Remove(current.FilePath);dirty=false;current.Status="saved";current.Detail="";revision++;
            }
            Post(State("saved")+"   "+Path.GetFileName(dialog.FileName));UpdateSelection();Persist();
        }catch(Exception ex){Post(ex.Message,true);}
    }
}
