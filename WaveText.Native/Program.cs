using System.Windows.Threading;
namespace WaveText;
public static class Program
{
    [STAThread] public static void Main(string[] args)
    {
        Encoding.RegisterProvider(CodePagesEncodingProvider.Instance);
        bool testing=false;
#if NATIVE_CHECKS
        testing=args.Length is 2 or 3 && args[0]=="--check" && Path.GetFileName(args[1]).StartsWith("native-");
        if(testing&&args.Length==3)AppContext.SetData("WaveText.CheckEngines",Path.GetFullPath(args[2]));
#endif
        if(testing){Session.Home=Path.Combine(Path.GetFullPath(args[1]),"profile");Directory.CreateDirectory(Session.Home);}
        using var instance=new Mutex(true,testing?null:@"Local\WaveText.Native.Player",out bool primary);
        if(!primary){
            MessageBox.Show("WaveText уже запущен. Переключитесь на открытое окно.","WaveText");
            return;
        }
        try{
            var app=new Application();
            app.Resources=new ResourceDictionary{Source=new Uri("/WaveText;component/Theme.xaml",UriKind.Relative)};
            var session=testing?new Session():Session.Load();
            Lang.Code=session.Language;
            var shell=new Shell(session);
            app.DispatcherUnhandledException+=(_,e)=>{
                e.Handled=true;
                if(testing){File.AppendAllText(Path.Combine(Session.Home,"error.log"),e.Exception+"\n");app.Shutdown(1);}
                else shell.Post(e.Exception.Message,true);
            };
            shell.Loaded+=async(_,_)=>{
#if NATIVE_CHECKS
                if(testing){await shell.VerifyNative(Path.GetFullPath(args[1]));return;}
#endif
                await shell.Start();
            };
            app.Run(shell);
        }catch(Exception e){
            if(testing)File.AppendAllText(Path.Combine(Session.Home,"error.log"),e+"\n");
            else MessageBox.Show(e.Message,"WaveText",MessageBoxButton.OK,MessageBoxImage.Error);
        }
    }
}

public partial class Shell:Window
{
    readonly Session session;
    readonly AudioPlayer player=new();
    readonly DispatcherTimer timer=new(){Interval=TimeSpan.FromMilliseconds(65)};
    readonly DispatcherTimer saveTimer=new(){Interval=TimeSpan.FromMilliseconds(650)};
    readonly List<Song> songs=[];
    List<Song> visible=[];
    Song? current;
    bool closed,building,changing,narrow,showEditor,watching,loading,editing,dirty;
    int tab,index=-1;
    string folder="",browserFolder="",filter="all",lastText="";
    long revision;
    CancellationTokenSource scan=new(),prepare=new(),lookup=new(),readFiles=new();
    List<Cue> cues=[];
    TextBlock status=null!,count=null!,detail=null!,trackTitle=null!,currentLine=null!,clock=null!,selected=null!,empty=null!,editTitle=null!;
    TextBox search=null!,text=null!,stamp=null!;
    Grid header=null!,pages=null!,panes=null!,tools=null!;
    Border transport=null!,left=null!,right=null!;
    FrameworkElement slim=null!,editorPage=null!,playerSpace=null!,headActions=null!,brand=null!,nav=null!,editorContent=null!;
    Button[] navButtons=[];
    Button pick=null!,pickEditor=null!,lyricsTab=null!,timingTab=null!,play=null!,sync=null!,save=null!,pause=null!,stop=null!,report=null!,smallBrand=null!;
    ListBox library=null!,timeline=null!;
    ComboBox folders=null!,states=null!,speech=null!,model=null!,mode=null!,words=null!;
    Wave wave=null!;
    Grid queuePanel=null!;TextBlock queueInfo=null!;
    BitmapSource logo=null!;
    Brush deck=null!;
    Button openFolder=null!,openSong=null!,auditCard=null!;
    readonly string[] filters=["all","new","existing","ready","missing","error","saved","wait","duplicates"];
    static readonly Dictionary<string,string> colors=new(){{"mint","#78E4D0"},{"sky","#86CAFF"},{"iris","#C4A8FF"},{"rose","#FF9EBC"},{"peach","#FFB37E"}};
    static readonly string[] speechCodes=["ru","en","es","auto","de","fr","it","ja","ko","zh","pt","uk"];
    public Shell(Session s)
    {
        session=s;Title="WaveText";Width=1250;Height=830;
        MinWidth=640;MinHeight=590;WindowStartupLocation=WindowStartupLocation.CenterScreen;
        Width=Math.Min(Width,SystemParameters.WorkArea.Width);Height=Math.Min(Height,SystemParameters.WorkArea.Height);
        Background=B("Ground");Foreground=B("Ink");FontFamily=new("Segoe UI Variable Text, Segoe UI");FontSize=14;
        UseLayoutRounding=true;SnapsToDevicePixels=true;
        TextOptions.SetTextFormattingMode(this,TextFormattingMode.Display);
        AllowDrop=true;
        Drop+=async(_,e)=>{if(e.Data.GetData(DataFormats.FileDrop) is string[] {Length:>0} paths){
            if(Directory.Exists(paths[0]))await OpenFolder(paths[0]);else if(Library.IsAudio(paths[0]))await OpenAudio(paths[0]);else if(File.Exists(paths[0]))ImportText(paths[0]);}};
        SourceInitialized+=(_,_)=>Frame(this);
        Accent(s.Palette);Build();
        SizeChanged+=(_,_)=>Fit();
        timer.Tick+=(_,_)=>{if(player.Playing){try{player.Poll();UpdatePlay();}catch(Exception ex){player.Dispose();Post(ex.Message,true);}}};
        timer.Start();
        saveTimer.Tick+=(_,_)=>{saveTimer.Stop();Persist();};
        PreviewKeyDown+=async(_,e)=>{
            if(Keyboard.Modifiers==(ModifierKeys.Control|ModifierKeys.Shift)&&e.Key==Key.F){SelectTab(3);e.Handled=true;}
            else if(Keyboard.Modifiers==ModifierKeys.Control&&e.Key==Key.S){SaveLrc();e.Handled=true;}
            else if(Keyboard.Modifiers==ModifierKeys.Control&&e.Key==Key.O){await PickMusic();e.Handled=true;}
            else if(e.Key==Key.Space && Keyboard.FocusedElement is not (TextBox or Button or CheckBox or ComboBox) && tab==0){TogglePlay();e.Handled=true;}
        };
        Closing+=ClosingApp;
    }
    bool closeAfterWork;
    void ClosingApp(object? sender,CancelEventArgs e){
        if(closed)return;
        if(queue!=null||fileBusy){
            e.Cancel=true;
            if(closeAfterWork||!Confirm(this,T("Остановить очередь и закрыть после текущей операции?","Stop the queue and close after the current operation?","¿Detener la cola y cerrar tras la operación?")))return;
            closeAfterWork=true;queue?.Cancel();operations.Cancel();gate.Set();return;
        }
        if(!Persist()&&!Confirm(this,T("Не удалось сохранить состояние. Выйти?","Cannot save session. Exit?","No se pudo guardar. ¿Salir?"))){e.Cancel=true;return;}
        closed=true;timer.Stop();saveTimer.Stop();queue?.Cancel();gate.Set();
        foreach(var c in new[]{scan,prepare,lookup,readFiles,web,operations,readBrowser})c.Cancel();
        player.Dispose();
    }
    void Accent(string key){
        session.Palette=colors.ContainsKey(key)?key:"mint";
        Color c=(Color)ColorConverter.ConvertFromString(colors[session.Palette]);
        Application.Current.Resources["Accent"]=new SolidColorBrush(c);
        Application.Current.Resources["Tint"]=new SolidColorBrush(Color.FromRgb((byte)(28+c.R*.14),(byte)(29+c.G*.14),(byte)(32+c.B*.14)));
        deck=Artwork.Deck(c);
        if(transport!=null)transport.Background=deck;
        logo=Artwork.Mark(B("Accent"),128,false);
        Icon=Artwork.Mark(B("Accent"),128,true);Frame(this);
    }
    public void Post(string message,bool error=false){
        if(closed)return;
        status.Text=message.ReplaceLineEndings(" ");status.ToolTip=message;status.Foreground=B(error?"Red":"Muted");
    }
    public async Task Start(){
        if(session.Active is string active&&Directory.Exists(active))await OpenFolder(active);
        else if(session.Folders.Keys.FirstOrDefault(Directory.Exists) is string other)await OpenFolder(other);
        else if(session.Loose!=null)SetDraft(session.Loose.Text,session.Loose.Rows);
    }
    void Build(){
        building=true;
        var topLogo=new Image{Source=logo,Width=40,Height=40,Stretch=Stretch.Uniform};
        RenderOptions.SetBitmapScalingMode(topLogo,BitmapScalingMode.HighQuality);
        var name=Label("WaveText",22,"Ink",true);
        brand=H(topLogo,name);
        string settingsTitle=T("Настройки","Settings","Ajustes");
        smallBrand=Tool("settings",settingsTitle,Settings,"n",settingsTitle);
        string folderTitle=T("Открыть папку","Open folder","Abrir carpeta");
        openFolder=Tool("folder",folderTitle,async()=>await ChooseFolder(),"",folderTitle);
        openSong=Tool("audio",T("Открыть аудио","Open audio","Abrir audio"),async()=>await PickMusic(),"n",T("Аудио","Audio","Audio"));
        auditCard=Tool("card",T("Проверить карту","Check card","Verificar tarjeta"),async()=>await Audit(),"n",T("Проверить карту","Check card","Verificar tarjeta"));
        headActions=H(openSong,auditCard,openFolder,smallBrand);
        string[] labels=[T("Редактор","Editor","Editor"),T("Треки","Tracks","Pistas"),T("Файлы","Files","Archivos"),T("Поиск FLAC","Find FLAC","Buscar FLAC")];
        navButtons=labels.Select((title,i)=>{
            var b=Btn(title,()=>SelectTab(i));b.Style=(Style)FindResource("Section");return b;
        }).ToArray();
        nav=H(navButtons);nav.HorizontalAlignment=HorizontalAlignment.Center;
        header=GridOf("a * a");header.RowDefinitions.Add(new(){Height=GridLength.Auto});header.RowDefinitions.Add(new(){Height=GridLength.Auto});
        header.Add(brand);header.Add(nav,1);header.Add(headActions,2);
        MakeEditor();MakeFiles();MakeSearch();
        pages=new Grid();pages.Add(editorPage);pages.Add(filePage);pages.Add(findPage);
        status=Label(songs.Count>0?T("Треков в папке","Tracks in folder","Pistas en carpeta")+"  "+songs.Count:
            T("Откройте папку или перетащите музыку в окно","Open a folder or drop audio here","Abre una carpeta o arrastra música"),12,"Muted");
        queueInfo=Label("",13,"Accent",true);
        pause=Btn(T("Пауза","Pause","Pausa"),PauseQueue);stop=Btn(T("Остановить","Stop","Detener"),()=>{queue?.Cancel();gate.Set();operations.Cancel();},"d");
        report=Btn(T("Замечания","Report","Informe"),()=>Notes(notes));report.Visibility=Gone;
        queuePanel=Row("* a a",queueInfo,pause,stop);queuePanel.Visibility=queue==null&&!fileBusy?Gone:Shown;
        var foot=Row("* a",status,report);foot.MinHeight=20;
        var shell=Col("a * a a",header,pages,queuePanel,foot);
        shell.Margin=new(16,12,16,10);Content=shell;
        lastLayout=null;building=false;UpdateFolders();SelectTab(tab);RefreshList();ShowSong();UpdatePlay(true);
    }
    // The WPF grids stretch on their own between layout breakpoints.
    (int tab, int widthGroup, bool showEditor, bool mini, bool compact)? lastLayout;
    void Fit(){
        if(building||header==null)return;
        double w=ActualWidth>0?ActualWidth:Width,h=ActualHeight>0?ActualHeight:Height;
        var mini=h<742;
        bool compact=tab==0 && (mini || queuePanel.Visibility==Shown && h<810);
        if(tab==0&&!narrow&&w<995){
            if(right.IsKeyboardFocusWithin)showEditor=true;
            else if(left.IsKeyboardFocusWithin)showEditor=false;
        }
        int widthGroup=w<780?0:w<805?1:w<950?2:w<995?3:w<1140?4:5;
        var nextLayout=(tab,widthGroup,showEditor,mini,compact);
        if(lastLayout==nextLayout)return;
        lastLayout=nextLayout;
        narrow=w<995;
        foreach(var b in navButtons)b.Padding=new(w<780?8:15,6,w<780?8:15,6);
        ((StackPanel)brand).Children[1].Visibility=w<805?Gone:Shown;
        ((StackPanel)openFolder.Content).Children[1].Visibility=w<950?Gone:Shown;
        ((StackPanel)smallBrand.Content).Children[1].Visibility=w<995?Gone:Shown;
        ((StackPanel)openSong.Content).Children[1].Visibility=w<1140?Gone:Shown;
        ((StackPanel)auditCard.Content).Children[1].Visibility=w<1140?Gone:Shown;
        selectRow.Visibility=compact?Gone:Shown;
        detail.Visibility=compact||detail.Text==""?Gone:Shown;
        quick.Visibility=compact?Shown:Gone;
        quickModel.Visibility=Shown;
        left.Padding=new(1,mini?0:4,0,0);right.Padding=new(0,mini?0:4,1,0);
        currentDisc.Width=currentDisc.Height=mini?48:w<950?62:86;
        currentDisc.Visibility=w<780?Gone:Shown;
        playerRow.ColumnDefinitions[2].Width=new GridLength(w<780?172:w<950?185:220);

        wave.Height=mini?33:48;currentLine.FontSize=mini?20:w<950?23:27;currentLine.MaxHeight=mini?55:76;
        transport.Padding=new(16,mini?7:15,16,mini?7:15);
        bool single=tab==1||narrow;
        bool onlyEditor=single&&showEditor&&tab==0;
        slim.Visibility=narrow&&tab==0?Shown:Gone;
        panes.ColumnDefinitions[0].Width=onlyEditor?new(0):new(53,GridUnitType.Star);
        panes.ColumnDefinitions[1].Width=single?new(0):new(33);
        panes.ColumnDefinitions[2].Width=single?new(onlyEditor?1:0,GridUnitType.Star):new(47,GridUnitType.Star);
        left.Visibility=onlyEditor?Gone:Shown;right.Visibility=single&&!onlyEditor?Gone:Shown;
        transport.Visibility=tab==0?Shown:Gone;
        playerSpace.Visibility=tab==0?Shown:Gone;
        Tone(pick,onlyEditor?"Surface":"Tint",onlyEditor?"Muted":"Accent");Tone(pickEditor,onlyEditor?"Tint":"Surface",onlyEditor?"Accent":"Muted");
        if(tab<2)ShowSubpage();
    }
    void SelectTab(int next){
        if(next==2 && browserFolder=="")browserFolder=folder;
        tab=next;
        for(int i=0;i<navButtons.Length;i++)SectionState(navButtons[i],i==tab);
        editorPage.Visibility=tab<2?Shown:Gone;filePage.Visibility=tab==2?Shown:Gone;findPage.Visibility=tab==3?Shown:Gone;
        if(tab==2 && Directory.Exists(browserFolder))_=Browse(browserFolder);
        if(tab==3){
            if(query.Text.Trim()=="" && current!=null)query.Text=current.Name;
            query.Focus();query.SelectAll();
        }
        Fit();
    }
    void Settings(){
        var w=Dialog(this,T("Настройки","Settings","Ajustes"),540,490);
        var langs=Combo(T("Язык интерфейса","Language","Idioma"),["Русский","English","Español"],Math.Max(0,Array.IndexOf(new[]{"ru","en","es"},Lang.Code)));
        var dots=new WrapPanel();
        string color=session.Palette;
        var palette=colors.Select(k=>{
            var b=Btn("",()=>{});b.Width=38;b.Height=38;b.Margin=new(0,0,13,0);b.Background=Hex(k.Value);b.Foreground=B("Ground");
            b.Style=(Style)FindResource("Round");
            if(color==k.Key)b.Content=Artwork.Symbol("check",21);
            string title=k.Key switch{
                "sky"=>T("Небо","Sky","Cielo"),"rose"=>T("Роза","Rose","Rosa"),"iris"=>T("Сирень","Lilac","Lila"),
                "peach"=>T("Персик","Peach","Melocotón"),_=>T("Мята","Mint","Menta")};
            NameOf(b,title);b.Click+=(_,_)=>{color=k.Key;foreach(Button x in dots.Children)x.Content=x==b?Artwork.Symbol("check",21):null;};return b;
        }).ToArray();
        foreach(var b in palette)dots.Children.Add(b);
        var delayTitle=T("Задержка текста на плеере","Player lyrics delay","Retardo de la letra en el reproductor");
        var value=Label("",16,"Accent",true);
        string DelayText(int ms)=>$"{ms} "+T("мс","ms","ms");
        value.Text=DelayText(session.WordDelayMs);
        var delay=NameOf(new Slider{
            Minimum=0,Maximum=Session.MaxWordDelay,Value=session.WordDelayMs,
            TickFrequency=10,SmallChange=10,LargeChange=100,IsSnapToTickEnabled=true,
            IsMoveToPointEnabled=true,VerticalAlignment=VerticalAlignment.Center
        },delayTitle);
        var hint=Label(T("Сдвигает строки и слова в LRC при сохранении и копировании на карту. В редакторе время остаётся прежним.",
            "Shifts lines and words in LRC files on save and copy to card. Timing in the editor stays the same.",
            "Retrasa líneas y palabras al guardar LRC y copiar a la tarjeta. El editor conserva los tiempos originales."),13,"Muted");
        hint.TextWrapping=TextWrapping.Wrap;
        System.Windows.Automation.AutomationProperties.SetHelpText(delay,hint.Text);
        var example=Label("",13,"Muted");
        example.FontFamily=new("Consolas");
        void Describe(){
            int ms=(int)Math.Round(delay.Value);
            value.Text=DelayText(ms);
            example.Text="00:02.80  →  "+Lyrics.Stamp(2800+ms);
        }
        delay.ValueChanged+=(_,_)=>Describe();
        Describe();
        bool adjustFiles=false;
        var existing=Btn(T("Применить к готовым LRC…","Apply to existing LRC files…","Aplicar a archivos LRC existentes…"),
            ()=>{adjustFiles=true;w.DialogResult=true;},"t");
        existing.IsEnabled=CanManage();
        existing.VerticalAlignment=VerticalAlignment.Center;
        var reset=Btn(T("Сбросить","Reset","Restablecer"),()=>delay.Value=0);
        var cancel=Btn(T("Отмена","Cancel","Cancelar"),()=>w.DialogResult=false,"n");
        var apply=Btn(T("Применить","Apply","Aplicar"),()=>w.DialogResult=true,"a");
        apply.IsDefault=true;
        w.Content=Card(Col("a a a a a a a * a",Label(T("Язык интерфейса","Interface language","Idioma"),16,"Ink",true),langs,
            Label(T("Цвет интерфейса","Accent color","Color de la interfaz"),16,"Ink",true),dots,
            Row("* a",Label(delayTitle,16,"Ink",true),value),Row("* a",delay,reset),hint,
            Row("* a",example,existing),
            Row("* a a",Label(),cancel,apply)),22);
        if(w.ShowDialog()!=true)return;
        var newCode=new[]{"ru","en","es"}[langs.SelectedIndex];
        if(newCode!=Code&&(queue!=null||fileBusy)){Post(T("Смените язык после обработки","Change language after processing","Cambia el idioma al terminar"));return;}
        session.WordDelayMs=(int)Math.Round(delay.Value);
        Remember();session.Language=Code=newCode;Accent(color);
        if(langAtBuild!=Code){
            web.Cancel();readFiles.Cancel();lookup.Cancel();readBrowser.Cancel();
            string keep=search.Text;var marked=Chosen();Build();search.Text=keep;Post(T("Язык интерфейса изменён","Interface language changed","Idioma actualizado"));changing=true;foreach(var s in marked.Where(visible.Contains))library.SelectedItems.Add(s);changing=false;UpdateSelection();
        }else{((Image)((StackPanel)brand).Children[0]).Source=logo;wave.InvalidateVisual();UpdatePlay(true);}
        Persist();
        if(adjustFiles)_=AdjustPlayerFiles();
    }
    string langAtBuild=Lang.Code;
    void Notes(IEnumerable<string> lines){
        var w=Dialog(this,T("Отчёт","Report","Informe"),700,450);
        var box=Entry(w.Title,string.Join(Environment.NewLine,lines));box.TextWrapping=TextWrapping.Wrap;box.AcceptsReturn=true;
        box.IsReadOnly=true;box.VerticalContentAlignment=VerticalAlignment.Top;box.VerticalScrollBarVisibility=ScrollBarVisibility.Auto;
        w.Content=Card(box);w.ShowDialog();
    }
}
