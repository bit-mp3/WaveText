namespace WaveText;
public partial class Shell
{
    FrameworkElement filePage=null!;
    ListBox files=null!;
    TextBlock fileCount=null!,address=null!;
    List<Song> fileRows=[];
    CancellationTokenSource readBrowser=new(),operations=new();
    bool fileBusy;
    void MakeFiles(){
        address=Label(T("Выберите папку","Choose a folder","Elige una carpeta"),14,"Muted");
        var up=Tool("up",T("Вверх","Up","Subir"),async()=>{if(browserFolder!=""&&Directory.GetParent(browserFolder) is DirectoryInfo p)await Browse(p.FullName);});
        var open=Btn(T("Открыть папку","Open folder","Abrir carpeta"),async()=>{var d=PickDir(this,browserFolder);if(d!=null)await Browse(d);},"t");
        var newDir=Tool("newFolder",T("Новая папка","New folder","Nueva carpeta"),async()=>{
            if(!Directory.Exists(browserFolder))return;
            string? n=Prompt(T("Название папки","Folder name","Nombre de carpeta"),"");
            if(string.IsNullOrWhiteSpace(n)||n is "." or ".."||n.IndexOfAny(Path.GetInvalidFileNameChars())>=0)return;
            try{Directory.CreateDirectory(Path.Combine(browserFolder,n));await Browse(browserFolder);}catch(Exception e){Post(e.Message,true);}
        });
        var refresh=Tool("refresh",T("Обновить","Refresh","Actualizar"),async()=>await Browse(browserFolder));
        var line=Row("a * a a a",up,address,open,newDir,refresh);
        fileCount=Label("",13,"Muted");fileCount.TextAlignment=TextAlignment.Right;
        files=List("SongRow",T("Файлы","Files","Archivos"),true);
        files.SelectionChanged+=(_,_)=>UpdateFiles();
        files.MouseDoubleClick+=async(_,_)=>await OpenFileItem();
        files.KeyDown+=async(_,e)=>{if(e.Key==Key.Enter)await OpenFileItem();};
        var all=Btn(T("Выделить все","Select all","Elegir todo"),()=>files.SelectAll());
        var clear=Btn(T("Снять","Clear","Quitar"),()=>files.UnselectAll(),"n");
        var top=Row("a a *",all,clear,fileCount);
        var move=Btn(T("Переместить","Move","Mover"),async()=>await TransferFiles(false,true));
        var copy=Btn(T("Копировать","Copy","Copiar"),async()=>await TransferFiles(false,false));
        var card=Btn(T("На карту","To card","A tarjeta"),()=>CopySongs(FileSelection(true)),"a");
        var recycle=Btn(T("В корзину","Recycle","Papelera"),async()=>await TransferFiles(true,false),"d");
        var show=Btn(T("В медиатеку","Open library","Abrir biblioteca"),async()=>{if(Directory.Exists(browserFolder)){SelectTab(0);await OpenFolder(browserFolder);}},"t");
        var foot=Wrap(card,copy,move,recycle,show);
        filePage=Card(Col("a a * a",line,top,files,foot));
    }
    void UpdateFiles()=>fileCount.Text=T("Треков","Tracks","Pistas")+" "+fileRows.Count(s=>!s.IsFolder)+"    ·    "+T("Выбрано","Selected","Selección")+" "+FileSelection(false).Count;
    List<Song> FileSelection(bool fallback)=>(files.SelectedItems.Count==0&&fallback?fileRows:files.SelectedItems.Cast<Song>()).Where(s=>!s.IsFolder).ToList();
    async Task OpenFileItem(){
        if(files.SelectedItem is not Song s)return;
        if(s.IsFolder)await Browse(s.FilePath);else await OpenAudio(s.FilePath);
    }
    async Task Browse(string dir){
        if(!Directory.Exists(dir))return;
        readBrowser.Cancel();readBrowser=new();var ct=readBrowser.Token;
        try{
            var input=await Task.Run(()=>Directory.EnumerateDirectories(dir,"*",new EnumerationOptions{AttributesToSkip=FileAttributes.System|FileAttributes.ReparsePoint|FileAttributes.Hidden})
                .Order().Select(d=>Song.Make(d,true)).Concat(Library.Scan(dir,false,ct)).ToList(),ct);
            if(ct.IsCancellationRequested)return;
            fileRows=input;files.ItemsSource=fileRows;browserFolder=dir;address.Text=dir;address.ToolTip=dir;UpdateFiles();
        }catch(OperationCanceledException){}catch(Exception e){Post(e.Message,true);}
    }
    bool CanManage()=>!fileBusy&&queue==null;
    void CopySongs(List<Song> items){
        if(!CanManage()||items.Count==0){Post(T("Нет доступных треков","No available tracks","Sin pistas disponibles"));return;}
        var w=Dialog(this,T("Копирование на карту","Copy to card","Copiar a tarjeta"),600,320);
        var dir=Entry(w.Title,session.Card??"");
        var select=Btn(T("Выбрать","Choose","Elegir"),()=>{var p=PickDir(w,dir.Text);if(p!=null)dir.Text=p;});
        bool withLrc=false;
        var check=Check(T("Только с LRC","Only with LRC","Solo con LRC"),false,b=>withLrc=b);
        var label=Label(T("Треков","Tracks","Pistas")+$" {items.Count}     ·     LRC   {items.Count(i=>File.Exists(i.Lrc))}",19,"Ink",true);
        var warning=Label(T("Существующие файлы останутся без изменений.","Existing files are kept.","Se conservan los archivos existentes.")+
            (session.WordDelayMs>0?$"   ·   LRC  +{session.WordDelayMs} "+T("мс","ms","ms"):""),13,"Muted");
        warning.TextWrapping=TextWrapping.Wrap;
        var start=Btn(T("Копировать","Copy","Copiar"),()=>{if(Directory.Exists(dir.Text))w.DialogResult=true;else dir.Focus();},"a");
        w.Content=Card(Col("a a a * a",label,Row("* a",dir,select),check,warning,start),20);
        if(w.ShowDialog()!=true)return;
        session.Card=dir.Text;ScheduleSave();
        _=Manage(items.Where(i=>!withLrc||File.Exists(i.Lrc)).ToList(),dir.Text,false,false,session.WordDelayMs);
    }
    async Task TransferFiles(bool recycle,bool move){
        if(!CanManage())return;
        var chosen=FileSelection(false);
        if(chosen.Count==0){Post(T("Выберите треки","Select tracks","Elige pistas"));return;}
        string? dest=recycle?"":PickDir(this,browserFolder);
        if(dest==null)return;
        if(recycle||move){
            string act=recycle?T("Отправить в корзину","Recycle","Enviar a la papelera"):T("Переместить","Move","Mover");
            if(!Confirm(this,act+" "+chosen.Count+" "+T("треков вместе с их LRC и TXT?","tracks with their LRC and TXT files?","pistas con LRC y TXT?")+"\n"+dest))return;
        }
        await Manage(chosen,dest,move,recycle);
    }
    async Task Manage(List<Song> chosen,string dest,bool move,bool recycle,int delayMs=0){
        if(!CanManage())return;
        Remember();fileBusy=true;BusyUi(true,false);operations=new();var ct=operations.Token;
        int ok=0;
        try{
            foreach(var s in chosen){
                if(ct.IsCancellationRequested)break;
                queueInfo.Text=$"{ok+notes.Count+1}/{chosen.Count}   {s.Name}";
                try{
                    await Task.Run(()=>{if(recycle)Library.Recycle(s);else Library.Transfer(s,dest,move,delayMs);});
                    if(recycle){
                        session.Drafts.Remove(s.FilePath);
                        if(current?.FilePath==s.FilePath)dirty=false;
                    }
                    if(move||recycle)foreach(var state in session.Folders.Values)state.Results.Remove(s.FilePath);
                    if(move&&session.Drafts.Remove(s.FilePath,out var draft)){
                        session.Drafts[Path.Combine(dest,Path.GetFileName(s.FilePath))]=draft;
                        if(current?.FilePath==s.FilePath)dirty=false;
                    }
                    ok++;
                }catch(Exception e){notes.Add(s.Name+" · "+e.Message);}
            }
            if(!closed){
                string previous=browserFolder;
                if((move||recycle)&&Directory.Exists(folder))await OpenFolder(folder);
                if(tab==2)await Browse(previous);
                Post(T("Обработано","Processed","Procesadas")+$" {ok} / {chosen.Count}");
            }
        }finally{fileBusy=false;if(!closed)BusyUi(false,false);}
    }
    async Task AdjustPlayerFiles(){
        if(!CanManage())return;
        int delay=session.WordDelayMs;
        var dialog=new Microsoft.Win32.OpenFileDialog{
            Title=T("Выберите готовые LRC","Select existing LRC files","Selecciona archivos LRC existentes"),
            Filter="LRC|*.lrc",Multiselect=true,CheckFileExists=true,
            InitialDirectory=Directory.Exists(session.Card)?session.Card:""
        };
        if(dialog.ShowDialog(this)!=true||!CanManage())return;
        var files=dialog.FileNames;
        var backup=Path.Combine(Session.Home,"LRC backups",Guid.NewGuid().ToString("N")[..12]);
        if(!Confirm(this,T($"Применить задержку {delay} мс к выбранным LRC ({files.Length})?\nОригиналы будут сохранены в папке",
            $"Apply a {delay} ms delay to the selected LRC files ({files.Length})?\nOriginals will be saved in",
            $"¿Aplicar un retardo de {delay} ms a los LRC seleccionados ({files.Length})?\nLos originales se guardarán en")+"\n"+backup))return;
        fileBusy=true;BusyUi(true,false);operations=new();
        int changed=0;
        try{
            for(int i=0;i<files.Length&&!operations.IsCancellationRequested;i++){
                var path=files[i];
                queueInfo.Text=$"{i+1}/{files.Length}   {Path.GetFileName(path)}";
                try{if(await Task.Run(()=>Lyrics.UpdatePlayerFile(path,delay,backup)))changed++;}
                catch(Exception e){notes.Add(Path.GetFileName(path)+" · "+e.Message);}
            }
            Post(T("Обновлено LRC","Updated LRC files","LRC actualizados")+$" {changed} / {files.Length}"+
                (changed>0?"   ·   "+T("Копии","Backups","Copias")+"  "+backup:""));
        }finally{fileBusy=false;if(!closed)BusyUi(false,false);}
    }
    async Task Audit(){
        if(!CanManage())return;
        var dest=PickDir(this,session.Card);
        if(dest==null)return;
        fileBusy=true;BusyUi(true,false);operations=new();var ct=operations.Token;
        try{
            var scanned=await Task.Run(()=>Library.Scan(dest,true,ct),ct);
            var expected=scanned.Select(s=>s.Lrc).ToHashSet(StringComparer.OrdinalIgnoreCase);
            foreach(string extra in Library.Walk(dest).Where(p=>p.EndsWith(".lrc",StringComparison.OrdinalIgnoreCase)&&!expected.Contains(p)))notes.Add(T("Без аудио","Missing audio","Sin audio")+" · "+extra);
            int i=0;
            foreach(var s in scanned){
                ct.ThrowIfCancellationRequested();queueInfo.Text=$"{++i}/{scanned.Count}   {s.Name}";
                if(!File.Exists(s.Lrc))notes.Add(T("Без LRC","No LRC","Sin LRC")+" · "+s.FilePath);
                else try{if(Lyrics.Parse(Lyrics.Read(s.Lrc)).Count==0)throw new InvalidDataException();}catch(Exception){notes.Add(T("Ошибка LRC","Invalid LRC","LRC no válido")+" · "+s.Lrc);}
                try{await Engine.Check(s.FilePath,ct);}catch(Exception) when(!ct.IsCancellationRequested){notes.Add(T("Ошибка аудио","Audio error","Error de audio")+" · "+s.FilePath);}
            }
            Post(T("Проверено","Checked","Revisadas")+$" {i}    ·    "+T("Замечаний","Issues","Problemas")+" "+notes.Count);
        }catch(OperationCanceledException){Post(T("Остановлено","Stopped","Detenido"));}
        catch(Exception ex){Post(ex.Message,true);}
        finally{fileBusy=false;if(!closed)BusyUi(false,false);}
    }
}
