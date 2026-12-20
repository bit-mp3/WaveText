namespace WaveText;
public partial class Shell
{
    CancellationTokenSource? queue;
    readonly ManualResetEventSlim gate=new(true);
    readonly List<string> notes=[];
    string SongLanguage=>speechCodes[Math.Clamp(session.Speech,0,speechCodes.Length-1)];
    void PauseQueue(){
        if(queue==null)return;
        if(gate.IsSet){gate.Reset();pause.Content=T("Продолжить","Resume","Continuar");queueInfo.Text=T("Пауза после текущего этапа","Pausing after this step","Pausa tras este paso");}
        else{gate.Set();pause.Content=T("Пауза","Pause","Pausa");}
    }
    void BusyUi(bool busy,bool allowPause){
        queuePanel.Visibility=busy?Shown:Gone;pause.Visibility=allowPause?Shown:Gone;
        pause.Content=T("Пауза","Pause","Pausa");
        if(busy){notes.Clear();report.Visibility=Gone;}
        else{report.Visibility=notes.Count>0?Shown:Gone;ScheduleSave();}
        UpdateSelection();Fit();
        if(!busy && closeAfterWork){closeAfterWork=false;Dispatcher.InvokeAsync(Close);}
    }
    async Task SingleSync(){
        if(queue!=null||fileBusy){Post(T("Дождитесь окончания очереди","Wait for queue","Espera a que termine la cola"));return;}
        if(current==null||Lyrics.Lines(lastText).Length==0){Post(T("Выберите песню и добавьте текст","Select a song and add lyrics","Elige una canción y añade la letra"));return;}
        Remember();var track=current;var original=session.Drafts.GetValueOrDefault(track.FilePath);var lyrics=lastText;long rev=revision;var lang=SongLanguage;bool accurate=session.Accurate;
        queue=new();var ct=queue.Token;BusyUi(true,false);queueInfo.Text=State("work")+"   ·   "+track.Name;
        try{
            var output=await Task.Run(()=>Engine.Sync(track.FilePath,lyrics,lang,accurate,ct),ct);
            if(ct.IsCancellationRequested)return;
            if(current==track&&revision==rev)SetDraft(lyrics,output);
            else if(current!=track&&Draft.Same(original,session.Drafts.GetValueOrDefault(track.FilePath))){
                session.Drafts[track.FilePath]=new(lyrics,output);track.Status="ready";
            }else{Post(T("Текст изменился. Повторите синхронизацию.","Lyrics changed. Sync again.","La letra cambió. Vuelve a sincronizar."));return;}
            Post(T("Синхронизация завершена. Проверьте и сохраните LRC.","Synced. Review and save the LRC.","Sincronizado. Revisa y guarda el LRC."));
        }catch(OperationCanceledException){Post(T("Остановлено","Stopped","Detenido"));}
        catch(Exception ex){if(!closed)Post(ex.Message,true);}
        finally{queue=null;if(!closed)BusyUi(false,false);}
    }
    void StartQueue(bool whole=false){
        if(queue!=null||fileBusy||songs.Count==0)return;
        Remember();
        var rows=whole?songs.ToList():Chosen(true);
        bool redo=false;
        if(!whole&&library.SelectedItems.Count>0&&rows.Any(s=>File.Exists(s.Lrc))){
            var r=MessageBox.Show(this,T("Пересчитать и заменить уже готовые LRC у выбранных треков? Нажмите «Нет», чтобы заполнить только пропуски.",
                "Recalculate and replace existing LRC files in the selection? Choose No to fill missing files only.",
                "¿Volver a calcular y reemplazar los LRC existentes? Elige No para crear solo los que faltan."),"WaveText",MessageBoxButton.YesNoCancel,MessageBoxImage.Question,MessageBoxResult.No);
            if(r==MessageBoxResult.Cancel)return;redo=r==MessageBoxResult.Yes;
        }
        if(!redo)rows.RemoveAll(s=>File.Exists(s.Lrc));
        if(rows.Count==0){Post(T("У всех треков уже есть LRC","All tracks have an LRC","Todas las pistas tienen LRC"));return;}
        _=ProcessQueue(rows,redo);
    }
    async Task ProcessQueue(List<Song> input,bool redo){
        queue=new();var ct=queue.Token;gate.Set();BusyUi(true,true);
        string lang=SongLanguage;bool accurate=session.Accurate,enhanced=session.Enhanced,online=session.Online,down=session.Countdown;
        int ok=0,skip=0,delayMs=session.WordDelayMs;
        (Song song, DateTime? old, Draft? draft, string state)[] jobs=[];

        async Task<string> Fetch(Song s,Draft? draft){
            if(!gate.IsSet)await Task.Run(()=>gate.Wait(ct),ct);
            ct.ThrowIfCancellationRequested();
            string value=draft?.Text??LoadDraft(s).Text;
            if(value.Length>0||!online)return value;
            s.Status="search";
            var tag=s.Tags??await Engine.Metadata(s.FilePath,ct);
            return (await Task.Run(()=>Online.Versions(tag,false,ct),ct)).FirstOrDefault()?.Text??"";
        }
        var pending=new Dictionary<int,Task<string>>();
        void Enqueue(int i){if(i<jobs.Length)pending[i]=Fetch(jobs[i].song,jobs[i].draft);}
        bool canceled=false;
        try{
            jobs=input.Select(s=>(song:s,old:File.Exists(s.Lrc)?(DateTime?)File.GetLastWriteTimeUtc(s.Lrc):null,
                draft:session.Drafts.GetValueOrDefault(s.FilePath),state:s.Status)).ToArray();
            foreach(var job in jobs)job.song.Status="queued";
            Enqueue(0);Enqueue(1);
            for(int i=0;i<jobs.Length;i++){
                var (song,old,draft,_)=jobs[i];queueInfo.Text=$"{i+1} / {jobs.Length}     {song.Name}";
                try{
                    string lyrics=await pending[i];
                    ct.ThrowIfCancellationRequested();
                    if(lyrics.Length==0){song.Status="missing";notes.Add(song.Name+" · "+song.Label);continue;}
                    if(File.Exists(song.Lrc)&&(!redo||old==null)){song.Status="existing";skip++;continue;}
                    if(Library.SharedStem(song))throw new IOException(T("Два трека с одинаковым именем","Shared output name","Nombre compartido"));
                    if(!gate.IsSet)await Task.Run(()=>gate.Wait(ct),ct);
                    song.Status="work";
                    var output=await Task.Run(()=>Engine.Sync(song.FilePath,lyrics,lang,accurate,ct),ct);
                    ct.ThrowIfCancellationRequested();
                    if(current==song)Remember();
                    if(!Draft.Same(draft,session.Drafts.GetValueOrDefault(song.FilePath)))
                        throw new IOException(T("Текст изменён во время обработки","Edited during sync","Editado al sincronizar"));
                    if(old!=null&&File.GetLastWriteTimeUtc(song.Lrc)!=old)throw new IOException(T("LRC изменился","LRC changed","El LRC ha cambiado"));
                    Lyrics.Atomic(song.Lrc,Lyrics.Render(output,enhanced,down,delayMs),redo&&old!=null);
                    ok++;song.Status="saved";song.Detail="";session.Drafts.Remove(song.FilePath);
                    if(output.Any(c=>c.Weak))notes.Add(song.Name+" · "+State("check"));
                    if(current==song){
                        lastText=lyrics;dirty=false;cues=output;watchingTab=true;revision++;ShowSong();
                    }
                }catch(OperationCanceledException) when(ct.IsCancellationRequested){throw;}
                catch(Exception ex){song.Status="error";song.Detail=ex.Message;notes.Add(song.Name+" · "+ex.Message);}
                finally{pending.Remove(i);if(!ct.IsCancellationRequested)Enqueue(i+2);}
            }
        }catch(OperationCanceledException){canceled=true;}
        catch(Exception ex){notes.Add(ex.Message);}
        finally{
            try{await Task.WhenAll(pending.Values);}catch(Exception){}
            foreach(var job in jobs)if(job.song.Status is "work" or "queued" or "search")job.song.Status=job.state;
            queue=null;gate.Set();
            if(!closed){
                BusyUi(false,true);RefreshList();Persist();
                Post((canceled?T("Остановлено. ","Stopped. ","Detenido. "):"")+T("Сохранено","Saved","Guardados")+$" {ok} / {input.Count}   ·   "+T("Пропущено","Skipped","Omitidos")+$" {skip}   ·   "+T("Замечаний","Notes","Avisos")+" "+notes.Count);
            }
        }
    }
}
