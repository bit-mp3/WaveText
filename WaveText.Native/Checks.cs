using System.Windows.Threading;
namespace WaveText;
public partial class Shell
{
    static void WriteIcon(string dir){
        int[] sizes=[16,24,32,48,64,128,256];
        var frames=new List<byte[]>();
        foreach(int size in sizes){
            var png=new PngBitmapEncoder();png.Frames.Add(BitmapFrame.Create(Artwork.Mark(Hex("#FFB37E"),size,true)));
            using var stream=new MemoryStream();png.Save(stream);frames.Add(stream.ToArray());
        }
        using var ico=new BinaryWriter(File.Create(Path.Combine(dir,"WaveText.ico")));
        ico.Write((ushort)0);ico.Write((ushort)1);ico.Write((ushort)sizes.Length);
        int offset=6+sizes.Length*16;
        for(int i=0;i<sizes.Length;i++){
            ico.Write((byte)sizes[i]);ico.Write((byte)sizes[i]);ico.Write((ushort)0);
            ico.Write((ushort)1);ico.Write((ushort)32);ico.Write(frames[i].Length);ico.Write(offset);offset+=frames[i].Length;
        }
        foreach(var frame in frames)ico.Write(frame);
    }
    internal async Task VerifyNative(string dir){
        string log=Path.Combine(dir,"check.log");
        void Capture(string name, Window? dialog=null){
            (dialog??this).UpdateLayout();
            var view=(FrameworkElement)(dialog??this).Content;
            int x=dialog==null?16:0,y=dialog==null?12:0;
            var bitmap=new RenderTargetBitmap((int)Math.Ceiling(view.ActualWidth+2*x),(int)Math.Ceiling(view.ActualHeight+(dialog==null?22:0)),96,96,PixelFormats.Pbgra32);
            var visual=new DrawingVisual();
            using(var drawing=visual.RenderOpen()){
                drawing.DrawRectangle(Background,null,new(0,0,bitmap.PixelWidth,bitmap.PixelHeight));
                drawing.DrawRectangle(new VisualBrush(view){Stretch=Stretch.None,AlignmentX=AlignmentX.Left,AlignmentY=AlignmentY.Top},null,new(x,y,view.ActualWidth,view.ActualHeight));
            }
            bitmap.Render(visual);
            var png=new PngBitmapEncoder();png.Frames.Add(BitmapFrame.Create(bitmap));
            using var f=File.Create(Path.Combine(dir,name+".png"));png.Save(f);
        }
        void Log(string message)=>File.AppendAllText(log,message+Environment.NewLine);
        void Assert(bool ok,string key){if(!ok)throw new InvalidOperationException(key);Log("OK "+key);}
        static IEnumerable<FrameworkElement> Controls(FrameworkElement node){
            foreach(var child in LogicalTreeHelper.GetChildren(node).OfType<FrameworkElement>()){
                yield return child;
                foreach(var nested in Controls(child))yield return nested;
            }
        }
        void CheckSettings(bool accept){
            var step=Dispatcher.InvokeAsync(()=>{
                var dialog=OwnedWindows.Cast<Window>().Single();
                try{
                    var fields=Controls(dialog).ToArray();
                    var slider=fields.OfType<Slider>().Single();
                    void Press(string title)=>fields.OfType<Button>().Single(b=>b.Content as string==title)
                        .RaiseEvent(new RoutedEventArgs(Button.ClickEvent));
                    Assert(slider.IsVisible&&slider.ActualWidth>160&&slider.IsSnapToTickEnabled&&slider.TickFrequency==10,"delay slider");
                    if(accept){
                        slider.Value=150;
                        Assert(fields.OfType<TextBlock>().Any(x=>x.Text.EndsWith("00:02.95"))&&previousWord==1,"player preview only");
                        Capture("delay-"+Code,dialog);
                        Press(T("Применить","Apply","Aplicar"));
                    }else{
                        Press(T("Сбросить","Reset","Restablecer"));
                        Assert(slider.Value==0&&previousWord==1&&fields.OfType<TextBlock>().Any(x=>x.Text.EndsWith("00:02.80")),"reset preview");
                        Press(T("Отмена","Cancel","Cancelar"));
                    }
                }finally{if(dialog.IsVisible)dialog.Close();}
            },DispatcherPriority.ApplicationIdle);
            Settings();
            step.Task.GetAwaiter().GetResult();
        }
        try{
            Log($"ready {Environment.ProcessId} {new System.Windows.Interop.WindowInteropHelper(this).Handle}");
            WriteIcon(dir);Accent("peach");((Image)((StackPanel)brand).Children[0]).Source=logo;
            var marks=new List<Cue>{new(){Times=[1040,1740],Text="Свет,  вода!",End=3000},new(){Times=[13000,13800],Text="Una canción",End=14600}};
            string lrc=Lyrics.Render(marks,true,true);
            var parsed=Lyrics.Parse(lrc);
            Assert(parsed.Count==2&&parsed[0].Text==marks[0].Text&&parsed[0].Times[1]==1740&&lrc.Contains("[00:10.00]<00:10.00>3")&&Lyrics.Stamp(59995)=="01:00.00","LRC word timing, countdown and rounding");
            var uncertain=Lyrics.Align("one two three",[new("one",100,500),new("three",900,1300)],1600);
            Assert(uncertain[0].Weak&&uncertain[0].Times[1]==500&&uncertain[0].ReviewWords.SequenceEqual(new[]{1})&&uncertain[0].ReviewHint!.Contains("two"),"uncertain word");
            string? docsLocale=File.Exists(Path.Combine(dir,"docs-images"))
                ?File.ReadAllText(Path.Combine(dir,"docs-images")).Trim():null;
            var demo=Path.Combine(dir,docsLocale switch{"es"=>"Música","ru"=>"Музыка",_=>"Music"});
            await OpenFolder(demo);
            for(int i=0;loading&&i<200;i++)await Task.Delay(60);
            Assert(current!=null&&songs.Count>=3&&player.Audio!=null,"scan and decode");
            Seek(3100);Assert(player.Position==3100&&index==1,"seek and active line");
            var originalCues=cues;
            cues=Lyrics.Parse("[00:00.15]Вступление\n[00:02.30]<00:02.30>Под <00:02.80>тихий <00:03.70>плеск <00:04.25>воды\n[00:05.41]И ветер над заливом\n[00:18.00]Финал");
            ShowSong();
            string originalText=Lyrics.Render(cues,true,true);
            Seek(2800);Assert(previousWord==1,"zero delay matches LRC");
            session.WordDelayMs=150;
            string shifted=Lyrics.Render(cues,true,true,session.WordDelayMs);
            Assert(shifted.Contains("[00:02.45]<00:02.45>Под <00:02.95>тихий <00:03.85>плеск <00:04.40>воды"),"physical line and word tags");
            Assert(shifted.Contains("[00:15.15]<00:15.15>3")&&shifted.Contains("[00:18.15]<00:18.15>Финал"),"countdown timing");
            Assert(Lyrics.ForPlayer(shifted,150)==shifted&&Lyrics.ForPlayer(shifted,0)==originalText,"replace or reset previous shift");
            Assert(Lyrics.ForPlayer(shifted,250).Contains("[00:02.55]"),"no cumulative delay");
            Assert(Lyrics.ForPlayer("[offset:100]\n[00:59.95][01:00.10]One",150).Contains("[01:00.00][01:00.15]One"),"offset and minute rollover");
            Assert(Lyrics.Render(cues,false,true,150).Contains("[00:02.45]Под тихий плеск воды"),"plain LRC");
            Seek(2800);Assert(previousWord==1&&wave.Position==2800&&player.Position==2800,"editor timing unaffected");
            var card=Directory.CreateDirectory(Path.Combine(dir,"card")).FullName;
            var backup=Path.Combine(dir,"backup");
            var source=songs[0].Lrc;
            var target=Path.Combine(card,Path.GetFileName(source));
            var sourceBytes=File.ReadAllBytes(source);
            Library.Transfer(songs[0],card,false,150);
            Assert(Lyrics.Read(target)==Lyrics.ForPlayer(Lyrics.Read(source),150)&&File.ReadAllBytes(source).SequenceEqual(sourceBytes),"copy shifted LRC, preserve original");
            Assert(!Lyrics.UpdatePlayerFile(target,150,backup),"reapplying does nothing");
            var bytes=File.ReadAllBytes(target);
            Assert(Lyrics.UpdatePlayerFile(target,250,backup)&&File.ReadAllBytes(Path.Combine(backup,Path.GetFileName(target))).SequenceEqual(bytes),"back up before retiming card");
            Assert(Lyrics.UpdatePlayerFile(target,0,backup+"2")&&Lyrics.Read(target).TrimEnd()==Lyrics.Read(source).TrimEnd(),"restore original timing on card");
            Assert(Persist()&&Session.Load().WordDelayMs==150,"persist word delay");
            foreach(string language in new[]{"ru","en","es"}){
                Code=session.Language=language;
                session.WordDelayMs=0;UpdatePlay(true);
                CheckSettings(true);
                Assert(previousWord==1&&session.WordDelayMs==150&&Session.Load().WordDelayMs==150,"apply delay "+language);
                CheckSettings(false);
                Assert(previousWord==1&&session.WordDelayMs==150,"cancel restores delay "+language);
            }
            Code=session.Language="ru";
            session.WordDelayMs=0;
            cues=originalCues;Build();SelectSong(songs[0]);ShowSong();Seek(3100);
            Assert(Controls(this).OfType<Button>().Where(b=>b.IsVisible).All(b=>
                b.Content is string title&&title.Length>0||!string.IsNullOrEmpty(System.Windows.Automation.AutomationProperties.GetName(b))),"names for action buttons");
            if(File.Exists(Path.Combine(dir,"only-delay"))){Log("PASS");return;}
            var silence=Engine.Scratch(".wav");
            try{
                var buffer=File.ReadAllBytes(player.Audio!.Path);
                Array.Clear(buffer,44,buffer.Length-44);
                await File.WriteAllBytesAsync(silence,buffer);
                using var sound=new AudioPlayer();
                sound.Open(await Engine.Prepare(silence,default));
                sound.Play();await Task.Delay(420);
                var elapsed=sound.Poll();
                sound.Seek(1800);await Task.Delay(250);
                var after=sound.Poll();sound.Pause();
                Assert(elapsed>0&&after>=1800&&after<5000&&!sound.Playing,"silent playback seek and pause");
            }finally{Engine.Drop(silence);}
            string before=File.ReadAllText(songs[0].Lrc);
            try{Lyrics.Atomic(songs[0].Lrc,"invalid",false);throw new Exception("overwrite");}catch(IOException){}
            Assert(File.ReadAllText(songs[0].Lrc)==before,"protect existing LRC");
            var savedMarks=new Draft("v",[new(){Text="v",Times=[100]}]);
            Assert(!Draft.Same(savedMarks,new("v",[new(){Text="v",Times=[300]}])),"manual edit preserved");
            var tmp=Directory.CreateTempSubdirectory("wavetext-check-");
            try{
                Library.Transfer(songs[0],tmp.FullName,false);
                Assert(File.Exists(Path.Combine(tmp.FullName,Path.GetFileName(songs[0].Lrc))),"copy to card");
                try{Library.Transfer(songs[0],tmp.FullName,false);throw new Exception("overwrite");}catch(IOException){}
                foreach(var f in Library.Sidecars(songs[0]))File.Delete(Path.Combine(tmp.FullName,Path.GetFileName(f)));
            }finally{if(!tmp.EnumerateFileSystemInfos().Any())tmp.Delete();}
            var startingTrack=current;var startingText=lastText;var startPosition=player.Position;
            var sw=Stopwatch.StartNew();
            for(int i=0;i<48;i++){
                Width=640+(i*137)%906;Height=590+(i*47)%315;
                await Dispatcher.Yield(DispatcherPriority.Loaded);
                UpdateLayout();
                if(left.ActualWidth<380 || library.ActualHeight<45 || (ActualWidth<995)!=narrow ||
                    (narrow && right.IsVisible) || (!narrow && (!right.IsVisible || right.ActualWidth<390)) ||
                    (narrow!=slim.IsVisible) || navButtons.Any(x=>x.ActualWidth<35))
                    throw new Exception($"layout during resize {ActualWidth} {ActualHeight} {library.ActualHeight}");
            }
            Assert(current==startingTrack&&startPosition==player.Position&&lastText==startingText,"48 resizes retain track position and text "+sw.ElapsedMilliseconds+"ms");
            foreach(int width in new[]{650,805,970,1000,1280,1620,1190}){
                Width=width;Height=width<990?640:798;await Task.Delay(120);Capture("w"+width);
                Log($"layout window {ActualWidth} nav {nav.ActualWidth} editor {right.ActualWidth} lib {left.ActualWidth} narrow {narrow}");
                Assert((width<995)==narrow && (narrow||right.ActualWidth>395) && navButtons.All(b=>b.ActualWidth>=b.DesiredSize.Width-b.Margin.Left-b.Margin.Right-1&&b.ActualWidth>35),"layout "+width);
            }
            var root=(FrameworkElement)Content;
            var costs=new List<double>();
            for(int i=0;i<60;i++){
                var size=new Size(650+i*13,590+i*4);
                sw.Restart();root.Measure(size);root.Arrange(new Rect(size));
                costs.Add(sw.Elapsed.TotalMilliseconds);
            }
            Log($"WPF layout median {costs.Order().ElementAt(30):F2}ms p90 {costs.Order().ElementAt(54):F2}ms");
            InvalidateMeasure();UpdateLayout();
            SelectTab(1);Assert(transport.Visibility==Gone,"tracks");Capture("tracks");
            SelectTab(2);await Task.Delay(200);Assert(transport.Visibility==Gone&&fileRows.Count>0,"file browser");
            SelectTab(0);ShowTiming(true);Seek(3100);
            await Task.Delay(280);Capture("editor");Log("editor");
            Width=670;Height=640;showEditor=true;SelectTab(0);await Task.Delay(300);Capture("narrow");
            Assert(right.IsVisible&&timeline.ActualHeight>=90&&save.IsVisible,"compact timing");
            if(docsLocale is "en" or "es" or "ru"){
                Width=1280;Height=816;showEditor=true;
                Code=session.Language=docsLocale;
                Build();SelectTab(0);SelectSong(songs[0]);ShowSong();ShowTiming(true);Seek(3100);
                await Task.Delay(320);
                Capture("native-"+docsLocale);
            }
            Width=1190;Height=798;showEditor=false;SelectTab(0);await Task.Delay(200);
            SelectTab(3);
            query.Text="QA";
            simulateOutage=true;
            await SearchOnline();
            Assert(hits.Count==0&&resultsHint.IsVisible&&go.IsEnabled,"empty search on timeout");
            hits.Add(new Result("QA","QA","","FLAC · Archive","https://archive.org/download/example/sample.flac","https://archive.org/details/example",true));
            hits.Add(new Result("QA","QA","","Deezer","https://www.deezer.com/track/1","https://www.deezer.com/track/1"));
            await SearchOnline();
            Assert(hits.Count==2&&results.SelectedItem is Result{File:true},"restore search results on connection failure");
            query.Text="Different";
            await SearchOnline();
            Assert(hits.Count==0,"never restore a different query");
            simulateOutage=false;query.Text="";SelectTab(0);
            if(File.Exists(Path.Combine(dir,"steps.txt"))){
                for(int i=0;i<600;i++){
                    await Task.Delay(250);
                    string cmd=File.ReadAllText(Path.Combine(dir,"steps.txt")).Trim();
                    if(cmd.Length==0)continue;
                    File.WriteAllText(Path.Combine(dir,"steps.txt"),"");
                    if(cmd=="exit")break;
                    if(cmd=="narrow"){Width=710;Height=665;showEditor=true;SelectTab(0);}
                    if(cmd=="wide"){Width=1250;Height=815;showEditor=false;SelectTab(0);}
                    if(cmd=="library"){showEditor=false;SelectTab(0);}
                    if(cmd=="tracks")SelectTab(1);
                    if(cmd=="files")SelectTab(2);
                    if(cmd=="search"){SelectTab(3);query.Text="Кино - Группа крови";await SearchOnline();}
                    if(cmd=="max")WindowState=WindowState.Maximized;
                    if(cmd=="restore")WindowState=WindowState.Normal;
                    if(cmd=="color"){Accent("rose");((Image)((StackPanel)brand).Children[0]).Source=logo;UpdatePlay(true);}
                    if(cmd=="en"||cmd=="es"||cmd=="ru"){Code=session.Language=cmd;Build();}
                    if(cmd=="text")ShowTiming(false);
                    if(cmd=="timing")ShowTiming(true);
                    await Task.Delay(320);if(Regex.IsMatch(cmd,@"^[a-z]{2,20}$"))Capture(cmd);Log("step "+cmd+" "+ActualWidth+" "+webMessage.Text);
                }
            }
            if(File.Exists(Path.Combine(dir,"speech.wav"))){
                const string phrase="The morning sun is shining over the river.\nWe walk together through the city.\nI can hear the music in the distance.";
                foreach(bool accurate in new[]{false,true}){
                    var timed=await Engine.Sync(Path.Combine(dir,"speech.wav"),phrase,"en",accurate,default);
                    Assert(timed.Count==3&&timed[2].Start>timed[1].Start&&timed[1].Start>timed[0].Start,"native speech "+accurate+" "+timed[2].Stamp);
                }
                var item=songs.First(x=>x.FilePath.EndsWith(".wav"));
                session.Speech=1;
                session.WordDelayMs=150;
                await ProcessQueue([item],false);
                var written=Lyrics.Read(item.Lrc);
                Assert(item.Status=="saved"&&Lyrics.Parse(written).Count==3&&written.Contains("[re:WaveText delay=150ms]")&&
                    Lyrics.Parse(written)[0].Start==LoadDraft(item).Rows[0].Start+150,"batch with player delay");
            }
            Persist();Assert(Session.Load().Active==demo,"session restore");
            if(File.Exists(Path.Combine(dir,"real-check"))){
                {
                    var migrated=Session.FromLegacy(Environment.GetFolderPath(Environment.SpecialFolder.LocalApplicationData));
                    string path=migrated.Folders[migrated.Active!].Track!;
                    var saved=Lyrics.Parse(Lyrics.Read(Path.ChangeExtension(path,".lrc")));
                    Assert(saved.Count>0 && File.Exists(path),"read legacy LRC");
                    var tag=await Engine.Metadata(path,default);
                    var preview=await Engine.Prepare(path,default);
                    Engine.Drop(preview.Path);
                    Log($"real track {saved.Count} lines duration {tag.Duration/1000}s");
                    if(tag.Duration<400000){
                        var result=await Engine.Sync(path,string.Join('\n',saved.Select(x=>x.Text)),"ru",true,default);
                        var deviations=saved.Zip(result).Select(pair=>Math.Abs(pair.First.Start-pair.Second.Start)).Order().ToList();
                        Log($"real alignment {result.Count} weak {result.Count(x=>x.Weak)} words flagged {result.Sum(x=>x.ReviewWords.Count)}/{result.Sum(x=>x.Times.Count)} median {deviations[deviations.Count/2]}ms p90 {deviations[deviations.Count*9/10]}ms >1s {deviations.Count(x=>x>1000)}");
                        Assert(saved.Count==result.Count,"alignment on existing track");
                    }
                }
            }
            Log("PASS");
        }catch(Exception e){Log("ERROR "+e.ToString());}
        finally{Close();}
    }
}
