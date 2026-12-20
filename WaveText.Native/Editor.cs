using System.Windows.Documents;
using System.Windows.Threading;
namespace WaveText;
public partial class Shell
{
    TextBlock pageTitle=null!,previewHint=null!;
    FrameworkElement textTools=null!,timeTools=null!;
    Grid playerRow=null!;
    ContentControl currentDisc=null!;
    TextBlock artistLine=null!;
    bool? playState;
    Button selectAll=null!,unselect=null!,copyCard=null!;
    FrameworkElement selectRow=null!,quick=null!,quickModel=null!;
    string[] filterLabels=[];

    void MakeEditor(){
        langAtBuild=Code;
        wave=new(){Height=52,VerticalAlignment=VerticalAlignment.Center,Jump=Seek};
        currentLine=Label("",27,"Ink",true);currentLine.TextAlignment=TextAlignment.Center;
        currentLine.TextWrapping=TextWrapping.Wrap;currentLine.Margin=new(0,0,0,6);
        playState=null;
        play=Tool("play",T("Воспроизведение или пауза","Play or pause","Reproducir o pausar"),TogglePlay,"a");
        play.Width=44;play.Height=44;play.IsEnabled=player.Audio!=null;
        play.Style=(Style)FindResource("Round");
        currentDisc=new ContentControl{ContentTemplate=(DataTemplate)FindResource("Record"),Focusable=false,
            HorizontalContentAlignment=HorizontalAlignment.Stretch,VerticalContentAlignment=VerticalAlignment.Stretch};
        trackTitle=Label("",17,"Ink",true);artistLine=Label("",13,"Muted");clock=Label("",12,"Muted");clock.FontFamily=new("Consolas");
        var track=Col("a a a",trackTitle,artistLine,clock);track.VerticalAlignment=VerticalAlignment.Center;
        artistLine.Margin=new(0,0,0,0);clock.Margin=new(0,4,0,0);
        var strip=GridOf("a a",true);strip.Add(currentLine);strip.Add(wave,0,1);strip.VerticalAlignment=VerticalAlignment.Center;
        playerRow=Row("a a 220 *",currentDisc,play,track,strip);track.Margin=new(14,0,0,0);
        play.Margin=new(12,0,0,0);strip.Margin=new(14,0,0,0);
        transport=Card(playerRow);transport.CornerRadius=new(20);transport.Background=deck;
        playerSpace=new Border{Height=14};
        pick=Btn(T("Медиатека","Library","Biblioteca"),()=>{showEditor=false;Fit();});
        pickEditor=Btn(T("Текст и время","Lyrics & timing","Letra y tiempos"),()=>{showEditor=true;Fit();});
        slim=H(pick,pickEditor);slim.Margin=new(0,0,0,9);
        pageTitle=Label(T("Медиатека","Library","Biblioteca"),19,"Ink",true);
        count=Label("",13,"Muted");count.Margin=new(10,0,0,0);
        folders=Combo(T("Сохранённые папки","Saved folders","Carpetas guardadas"),[]);
        folders.SelectionChanged+=async(_,_)=>{if(!changing&&folders.SelectedIndex>=0){
            string? path=session.Folders.Keys.ElementAtOrDefault(folders.SelectedIndex);if(path!=null&&path!=folder)await OpenFolder(path);
        }};
        var reload=Tool("refresh",T("Обновить","Refresh","Actualizar"),async()=>{if(folder!="")await OpenFolder(folder);});
        var top=Row("a * a",H(pageTitle,count),folders,reload);
        filterLabels=filters.Select(x=>x switch{
            "all"=>T("Все статусы","Any status","Todos"),"new"=>T("Без LRC","Without LRC","Sin LRC"),
            "duplicates"=>T("Дубликаты","Duplicates","Duplicados"),_=>State(x)}).ToArray();
        states=Combo(T("Статус","Status","Estado"),filterLabels,Math.Max(0,Array.IndexOf(filters,filter)));
        states.SelectionChanged+=(_,_)=>{if(!changing&&states.SelectedIndex>=0){filter=filters[states.SelectedIndex];RefreshList();}};
        search=Entry(T("Поиск по названию или исполнителю","Search by title or artist","Busca artista o título"));
        search.TextChanged+=(_,_)=>RefreshList();
        var searchGrid=new Grid();searchGrid.Add(search);
        var placeholder=Label(T("Поиск по трекам","Search tracks","Buscar pistas"),13,"Muted");placeholder.IsHitTestVisible=false;placeholder.Margin=new(11,0,0,0);
        searchGrid.Add(placeholder);search.TextChanged+=(_,_)=>placeholder.Visibility=search.Text==""?Shown:Gone;
        quick=Tool("choose",T("Выделение треков","Select tracks","Elegir pistas"),QuickSelect);
        var searchRow=Row("* 154 a",searchGrid,states,quick);
        library=List("SongRow",T("Музыка","Music","Música"),true);
        library.SelectionChanged+=(_,_)=>{
            if(changing||building)return;
            UpdateSelection();
            if(library.SelectedItems.Count==1 && library.SelectedItem is Song item&&item!=current)_=Choose(item);
        };
        library.MouseDoubleClick+=(_,_)=>{if(library.SelectedItem is Song item){
            if(item!=current)_=Choose(item);showEditor=true;SelectTab(0);}};
        library.KeyDown+=(_,e)=>{if(e.Key==Key.Enter&&library.SelectedItem!=null){showEditor=true;SelectTab(0);}};
        empty=Label("",14,"Muted");empty.TextWrapping=TextWrapping.Wrap;empty.TextAlignment=TextAlignment.Center;
        empty.Margin=new(12);empty.IsHitTestVisible=false;
        var listBox=new Grid();listBox.Add(library);listBox.Add(empty);
        detail=Label("",12,"Muted");
        selectAll=Btn(T("Выделить все","Select all","Elegir todo"),()=>library.SelectAll(),"n");
        unselect=Btn(T("Снять","Clear","Quitar"),()=>library.UnselectAll(),"n");
        selected=Label("",12,"Muted");
        var conditions=Tool("filter",T("Выбрать по условию","Select by condition","Elegir por condición"),SelectCondition,"n",T("По условию","Condition","Condición"));
        selectRow=Row("a a a *",selectAll,unselect,conditions,selected);
        selected.TextAlignment=TextAlignment.Right;
        sync=Btn(T("Создать LRC","Create LRC","Crear LRC"),()=>StartQueue(),"a");
        copyCard=Btn(T("На карту","Copy to card","A tarjeta"),()=>CopySongs(Chosen(true)));
        var processFolder=NameOf(Btn(T("Вся папка","All tracks","Toda la carpeta"),()=>StartQueue(true)),
            T("Обработать всю папку без замены LRC","Process entire folder, keep LRC","Procesar carpeta sin sustituir LRC"));
        quickModel=Tool("tune",T("Параметры синхронизации","Sync options","Opciones de sincronización"),SyncOptions,"n",T("Параметры","Options","Opciones"));
        sync.MinHeight=40;
        var buttons=Row("* a a a",sync,copyCard,quickModel,processFolder);
        speech=Combo(T("Язык песни","Song language","Idioma de la letra"),
            ["Русский","English","Español",T("Авто","Auto","Auto"),"Deutsch","Français","Italiano","日本語","한국어","中文","Português","Українська"],session.Speech);
        speech.SelectionChanged+=(_,_)=>{if(speech.SelectedIndex>=0)session.Speech=speech.SelectedIndex;};
        model=Combo(T("Модель","Model","Modelo"),[T("Быстрая","Fast","Rápido"),T("Точнее","Accurate","Preciso")],session.Accurate?1:0);
        model.SelectionChanged+=(_,_)=>session.Accurate=model.SelectedIndex==1;
        internet=Check(T("Текст из сети","Online lyrics","Letra en línea"),session.Online,b=>session.Online=b);
        var section=Col("a a * a a a",top,searchRow,listBox,detail,selectRow,buttons);
        left=new Border{Child=section};
        var editorTop=Row("a a *",lyricsTab=Btn(T("Текст","Lyrics","Letra"),()=>ShowTiming(false),"n"),
            timingTab=Btn(T("Таймкоды","Timing","Tiempos"),()=>ShowTiming(true),"n"),
            editTitle=Label("",13,"Muted"));editTitle.TextAlignment=TextAlignment.Right;
        lyricsTab.Style=timingTab.Style=(Style)FindResource("Section");
        text=Entry(T("Текст песни","Lyrics","Letra"),lastText);
        text.VerticalScrollBarVisibility=ScrollBarVisibility.Auto;text.AcceptsReturn=true;text.TextWrapping=TextWrapping.Wrap;
        text.VerticalContentAlignment=VerticalAlignment.Top;text.FontSize=16;text.Padding=new(14,12,14,12);text.UndoLimit=100;
        previewHint=Label(T("Вставьте текст или найдите его в сети","Paste lyrics or search online","Pega la letra o búscala en línea"),14,"Muted");
        previewHint.VerticalAlignment=VerticalAlignment.Top;previewHint.Margin=new(14,13,14,0);previewHint.IsHitTestVisible=false;
        text.TextChanged+=(_,_)=>{
            previewHint.Visibility=text.Text.Length==0?Shown:Gone;
            if(editing||building)return;
            lastText=text.Text;dirty=true;revision++;cues=[];RefreshTimeline();UpdatePlay(true);ScheduleSave();
        };
        timeline=List("CueRow",T("Таймкоды","Timing","Tiempos"));
        timeline.SelectionChanged+=(_,_)=>{if(!watching)SelectCue();};
        timeline.PreviewMouseLeftButtonUp+=(_,_)=>{if(timeline.SelectedItem is Cue c&&player.Position!=c.Start)Seek(c.Start);};
        timeline.MouseDoubleClick+=(_,_)=>EditLine();
        editorContent=new Grid();((Grid)editorContent).Add(text);((Grid)editorContent).Add(previewHint);((Grid)editorContent).Add(timeline);
        var find=Btn(T("Найти текст","Find lyrics","Buscar letra"),async()=>await FindText(),"t");
        var load=Btn(T("Открыть TXT","Open TXT","Abrir TXT"),()=>{var path=PickFile(this,"TXT / LRC|*.txt;*.lrc");if(path!=null)ImportText(path);});
        var run=Btn(T("Синхронизировать","Synchronize","Sincronizar"),async()=>await SingleSync(),"a");
        var configure=Tool("tune",T("Параметры синхронизации","Sync options","Opciones de sincronización"),SyncOptions);
        textTools=Wrap(find,load,run,configure);
        stamp=Entry(T("Время","Time","Tiempo"));stamp.FontFamily=new("Consolas");stamp.Width=98;
        stamp.KeyDown+=(_,e)=>{if(e.Key==Key.Enter)ChangeTime(false);};
        words=Combo(T("Строка или слово","Line or word","Línea o palabra"),[]);words.Width=112;
        words.SelectionChanged+=(_,_)=>{if(!watching&&timeline.SelectedItem is Cue c&&words.SelectedIndex>=0){
            int pos=c.Times[Math.Max(0,words.SelectedIndex-1)];stamp.Text=Lyrics.Stamp(pos);Seek(pos);
        }};
        var apply=Tool("check",T("Применить время","Apply time","Aplicar tiempo"),()=>ChangeTime(false),"t");
        var from=Tool("time",T("Взять время с дорожки","Use playback time","Usar tiempo actual"),()=>ChangeTime(true),"n",T("Сейчас","Now","Ahora"));
        var pencil=Tool("edit",T("Исправить строку","Edit line","Editar línea"),EditLine);
        timeTools=Wrap(words,stamp,apply,from,pencil);
        mode=Combo(T("Формат LRC","LRC format","Formato LRC"),[T("По строкам","By line","Por línea"),T("По словам","By word","Por palabra")],session.Enhanced?1:0);
        mode.SelectionChanged+=(_,_)=>session.Enhanced=mode.SelectedIndex==1;
        countdown=Check(T("Отсчёт","Countdown","Cuenta atrás"),session.Countdown,b=>{session.Countdown=b;UpdatePlay(true);});
        save=Btn(T("Сохранить LRC","Save LRC","Guardar LRC"),SaveLrc,"t");
        var export=Row("* a a",mode,countdown,save);
        tools=new Grid();tools.Add(textTools);tools.Add(timeTools);
        right=new Border{Child=Col("a * a a",editorTop,editorContent,tools,export)};
        panes=GridOf("53* 12 47*");panes.Add(left);panes.Add(right,2);
        panes.Add(new Border{Background=B("Edge"),MaxWidth=1,HorizontalAlignment=HorizontalAlignment.Stretch},1);
        var g=GridOf("a a a *",true);g.Add(transport);g.Add(playerSpace,0,1);g.Add(slim,0,2);g.Add(panes,0,3);
        editorPage=g;
    }
    void ShowSubpage(){
        pageTitle.Text=tab==1?T("Треки","Tracks","Pistas"):T("Медиатека","Library","Biblioteca");
        if((timeline.Visibility==Shown)!=watchingTab)ShowTiming(watchingTab);
    }
    bool watchingTab;
    void ShowTiming(bool value){
        watchingTab=value;
        SectionState(lyricsTab,!value);
        SectionState(timingTab,value);
        timeline.Visibility=timeTools.Visibility=value?Shown:Gone;
        text.Visibility=textTools.Visibility=value?Gone:Shown;
        previewHint.Visibility=!value&&text.Text==""?Shown:Gone;
        if(value)UpdatePlay(true);
    }
    void SyncOptions(){
        var w=Dialog(this,T("Параметры синхронизации","Sync options","Opciones de sincronización"),480,342);
        var lang=Combo((string)speech.ToolTip,speech.Items.Cast<string>(),session.Speech);
        var size=Combo((string)model.ToolTip,model.Items.Cast<string>(),session.Accurate?1:0);
        var fmt=Combo((string)mode.ToolTip,mode.Items.Cast<string>(),session.Enhanced?1:0);
        bool auto=session.Online,down=session.Countdown;
        var controls=Wrap(Check(T("Текст из сети","Online lyrics","Letra en línea"),auto,b=>auto=b),
            Check(T("Отсчёт","Countdown","Cuenta atrás"),down,b=>down=b));
        w.Content=Card(Col("a a a a * a",Label(w.Title,18,"Ink",true),Row("* *",lang,size),fmt,controls,Label(),Btn("OK",()=>w.DialogResult=true,"a")));
        if(w.ShowDialog()!=true)return;
        speech.SelectedIndex=lang.SelectedIndex;model.SelectedIndex=size.SelectedIndex;mode.SelectedIndex=fmt.SelectedIndex;
        session.Online=auto;session.Countdown=down;internet.IsChecked=auto;countdown.IsChecked=down;UpdatePlay(true);ScheduleSave();
    }
    CheckBox internet=null!,countdown=null!;
    void QuickSelect(){
        var w=Dialog(this,T("Выбор треков","Choose tracks","Elegir pistas"),445,260);
        bool conditions=false;
        w.Content=Card(Col("a a a a",Label(selected.Text,16,"Ink",true),Btn((string)selectAll.Content,()=>{library.SelectAll();w.Close();}),
            Btn((string)unselect.Content,()=>{library.UnselectAll();w.Close();}),Btn(T("Выбрать по условию","Select by condition","Elegir por condición"),()=>{conditions=true;w.Close();},"t")));
        w.ShowDialog();if(conditions)SelectCondition();
    }
    void SelectCondition(){
        var w=Dialog(this,T("Выбор треков","Select tracks","Elegir pistas"),440,260);
        var opts=Combo(w.Title,filterLabels.Skip(1),0);
        w.Content=Card(Col("a a * a",Label(w.Title,19,"Ink",true),opts,Label(T("Только в текущем списке","Current list only","Solo lista actual"),13,"Muted"),
            Btn(T("Выбрать","Select","Elegir"),()=>w.DialogResult=true,"a")));
        if(w.ShowDialog()!=true)return;
        var matches=Filter(visible,filters[opts.SelectedIndex+1]).ToList();changing=true;
        library.UnselectAll();foreach(var song in matches)library.SelectedItems.Add(song);
        changing=false;UpdateSelection();
    }
    void TogglePlay(){
        try{
            if(player.Playing)player.Pause();else player.Play();
            UpdatePlay(true);
        }catch(Exception ex){Post(ex.Message,true);}
    }
    void Seek(int ms){player.Seek(ms);UpdatePlay(true);}
    int previousWord=-2;
    string lastDisplay="";
    void UpdatePlay(bool force=false){
        if(building)return;
        int ms=player.Position,duration=player.Audio?.Duration??0;
        if(playState!=player.Playing){playState=player.Playing;play.Content=Artwork.Symbol(player.Playing?"pause":"play",22);}
        play.IsEnabled=duration>0;
        clock.Text=Lyrics.Stamp(ms)+" / "+Lyrics.Stamp(duration);
        wave.Duration=duration;wave.Position=ms;wave.Peaks=player.Audio?.Peaks??[];wave.InvalidateVisual();
        int n=cues.FindLastIndex(c=>c.Start<=ms);
        string display=n<0?"":cues[n].Text;
        int wordIndex=n>=0&&cues[n].Times.Count>1?cues[n].Times.FindLastIndex(t=>t<=ms):-1;
        if(session.Countdown&&n+1<cues.Count&&cues[n+1].Start-(n<0?0:cues[n].End)>=10000&&cues[n+1].Start-ms<=3000){
            display=((cues[n+1].Start-ms+999)/1000).ToString();wordIndex=-1;
        }
        if(!force&&index==n&&wordIndex==previousWord&&lastDisplay==display)return;
        bool changed=index!=n;index=n;lastDisplay=display;previousWord=wordIndex;
        currentLine.Visibility=cues.Count>0?Shown:Gone;
        currentLine.Inlines.Clear();var tokens=Lyrics.Words(display);
        if(wordIndex>=0&&wordIndex<tokens.Length){
            var w=tokens[wordIndex];
            currentLine.Inlines.Add(display[..w.Index]);
            currentLine.Inlines.Add(new Run(w.Value){Foreground=B("Accent"),TextDecorations=TextDecorations.Underline});
            currentLine.Inlines.Add(display[(w.Index+w.Length)..]);
        }else currentLine.Inlines.Add(new Run(display==""?"♪":display){Foreground=B("Accent")});
        if(n>=0&&(changed||force)&&!stamp.IsKeyboardFocusWithin&&timeline.SelectedIndex!=n){
            watching=true;timeline.SelectedIndex=n;timeline.ScrollIntoView(cues[n]);watching=false;SelectCue(false);
        }
    }
    void SelectCue(bool jump=true){
        if(timeline.SelectedItem is not Cue c)return;
        watching=true;
        var options=new List<string>{T("Строка","Line","Línea")};
        if(c.Times.Count>1)options.AddRange(Lyrics.Words(c.Text).Take(c.Times.Count).Select((w,i)=>c.ReviewWords.Contains(i)?"!  "+w.Value:w.Value));
        words.ItemsSource=options;words.SelectedIndex=0;stamp.Text=c.Stamp;watching=false;
        if(jump)Seek(c.Start);
    }
    void RefreshTimeline(){
        watching=true;timeline.ItemsSource=null;timeline.ItemsSource=cues;words.ItemsSource=null;stamp.Text="";watching=false;
        save.IsEnabled=cues.Count>0;index=-1;
        editTitle.Text=cues.Count==0?current?.Title??"":$"{cues.Count} "+T("строк","lines","líneas")+(cues.Any(x=>x.Weak)?$"   ·   {cues.Count(x=>x.Weak)} "+T("проверить","to review","a revisar"):"");
    }
    void ChangeTime(bool usePlayer){
        if(timeline.SelectedItem is not Cue c)return;
        try{
            int pos=usePlayer?player.Position:Lyrics.Time(stamp.Text);
            int i=timeline.SelectedIndex,j=words.SelectedIndex-1;
            var copy=c.Copy();
            if(j<0){
                int delta=pos-copy.Start;copy.Times=copy.Times.Select(t=>t+delta).ToList();copy.End+=delta;
            }else{copy.Times[j]=pos;copy.End=Math.Max(copy.End,pos);}
            if((player.Audio!=null&&copy.Times[^1]>player.Audio.Duration)||(i>0&&copy.Start<cues[i-1].Times[^1])||
                (i+1<cues.Count&&copy.Times[^1]>cues[i+1].Start)||!copy.Times.SequenceEqual(copy.Times.Order()))
                throw new FormatException(T("Метка выходит за соседние таймкоды","Time outside neighboring marks","Tiempo fuera de los límites"));
            if(j>=0||copy.Times.Count==1)copy.ReviewWords.Remove(Math.Max(j,0));
            copy.Weak=copy.ReviewWords.Count>0;cues[i]=copy;dirty=true;revision++;RefreshTimeline();Seek(pos);ScheduleSave();
        }catch(Exception ex){Post(ex.Message,true);}
    }
    void EditLine(){
        if(timeline.SelectedItem is not Cue c)return;
        string? value=Prompt(T("Исправить строку","Edit line","Editar línea"),c.Text);
        if(string.IsNullOrWhiteSpace(value))return;
        if(Lyrics.Words(value).Length!=c.Times.Count){c.Times=[c.Start];c.ReviewWords.Clear();c.Weak=true;}
        c.Text=value;lastText=string.Join('\n',cues.Select(r=>r.Text));dirty=true;revision++;
        ShowSong();ScheduleSave();
    }
    string? Prompt(string label,string start){
        var w=Dialog(this,label,540,248);var entry=Entry(label,start);
        var ok=Btn("OK",()=>w.DialogResult=true,"a");ok.IsDefault=true;
        w.Content=Card(Col("a a * a",Label(label,16,"Ink",true),entry,Label(),ok));entry.SelectAll();w.Loaded+=(_,_)=>entry.Focus();
        return w.ShowDialog()==true?entry.Text.Trim():null;
    }
}
