using System.Windows.Interop;
using System.Runtime.InteropServices;
using System.Windows.Automation;
using System.Windows.Threading;
namespace WaveText;
public static class Ui
{
    public static Brush B(string key)=>(Brush)Application.Current.FindResource(key);
    public static Brush Hex(string s)=>new SolidColorBrush((Color)ColorConverter.ConvertFromString(s));
    public static readonly Visibility Gone=Visibility.Collapsed,Shown=Visibility.Visible;
    public static TElement NameOf<TElement>(TElement e,string name) where TElement:FrameworkElement {
        AutomationProperties.SetName(e,name);e.ToolTip=name;return e;
    }
    public static TextBlock Label(string text="",double size=13,string color="Ink",bool bold=false){
        var b=new TextBlock{Text=text,FontSize=size,FontWeight=bold?FontWeights.SemiBold:FontWeights.Normal};
        b.SetResourceReference(TextBlock.ForegroundProperty,color);return b;
    }
    public static void Tone(Button b,string bg="Control",string fg="Ink"){
        b.SetResourceReference(Control.BackgroundProperty,bg);b.SetResourceReference(Control.ForegroundProperty,fg);
    }
    public static void SectionState(Button b,bool active){
        b.SetResourceReference(Control.ForegroundProperty,active?"Ink":"Muted");
        b.SetResourceReference(Control.BorderBrushProperty,active?"Accent":"Clear");
        AutomationProperties.SetItemStatus(b,active?T("Открыто","Active","Activo"):"");
    }
    public static Button Btn(string label,Action act,string tone=""){
        var b=new Button{Content=label};
        if(tone=="a")Tone(b,"Accent","Ground");if(tone=="t")Tone(b,"Tint","Accent");
        if(tone=="n")Tone(b,"Clear","Muted");if(tone=="d")Tone(b,"Control","Red");
        b.Click+=(_,_)=>act();return b;
    }
    public static Button Tool(string glyph,string label,Action act,string tone="n",string? caption=null){
        var b=Btn("",act,tone);
        var icon=Artwork.Symbol(glyph);
        b.Content=caption==null?icon:H(icon,new TextBlock{Text=caption});
        b.Padding=new(8,6,8,6);return NameOf(b,label);
    }
    public static Grid GridOf(string sizes,bool vertical=false){
        var g=new Grid();
        foreach(string value in sizes.Split(' ',StringSplitOptions.RemoveEmptyEntries)){
            var length=value=="a"?GridLength.Auto:value.Contains('*')?new GridLength(value=="*"?1:double.Parse(value.TrimEnd('*'),CultureInfo.InvariantCulture),GridUnitType.Star):new GridLength(int.Parse(value));
            if(vertical)g.RowDefinitions.Add(new(){Height=length});else g.ColumnDefinitions.Add(new(){Width=length});
        }
        return g;
    }
    public static void Add(this Grid grid,UIElement element,int col=0,int row=0,int colSpan=1){
        Grid.SetColumn(element,col);Grid.SetRow(element,row);Grid.SetColumnSpan(element,colSpan);grid.Children.Add(element);
    }
    public static Grid Row(string sizes,params FrameworkElement[] parts){
        var grid=GridOf(sizes);for(int i=0;i<parts.Length;i++){if(i>0)parts[i].Margin=new(8,0,0,0);grid.Add(parts[i],i);}return grid;
    }
    public static Grid Col(string sizes,params FrameworkElement[] parts){
        var grid=GridOf(sizes,true);for(int i=0;i<parts.Length;i++){if(i>0)parts[i].Margin=new(0,10,0,0);grid.Add(parts[i],0,i);}return grid;
    }
    public static StackPanel H(params FrameworkElement[] elements){
        var p=new StackPanel{Orientation=Orientation.Horizontal,VerticalAlignment=VerticalAlignment.Center};
        foreach(var e in elements){if(p.Children.Count!=0)e.Margin=new(6,0,0,0);p.Children.Add(e);}return p;
    }
    public static WrapPanel Wrap(params FrameworkElement[] elements){
        var p=new WrapPanel();
        foreach(var e in elements){e.Margin=new(0,2,6,2);p.Children.Add(e);}return p;
    }
    public static Border Card(UIElement content,int pad=15)=>new(){Child=content,Padding=new(pad),CornerRadius=new(15),Background=B("Surface"),ClipToBounds=true};
    public static ComboBox Combo(string name,IEnumerable<string> options,int selected=0){
        var c=NameOf(new ComboBox{ItemsSource=options.ToArray(),VerticalAlignment=VerticalAlignment.Center},name);
        c.SelectedIndex=selected;return c;
    }
    public static TextBox Entry(string label,string text="")=>NameOf(new TextBox{Text=text},label);
    public static ListBox List(string template,string description,bool multi=false)=>NameOf(new ListBox{
        ItemTemplate=(DataTemplate)Application.Current.FindResource(template),SelectionMode=multi?SelectionMode.Extended:SelectionMode.Single},description);
    public static CheckBox Check(string text,bool value,Action<bool> changed){
        var c=new CheckBox{Content=text,IsChecked=value};c.Click+=(_,_)=>changed(c.IsChecked==true);return c;
    }
    public static string? PickDir(Window owner,string? start=null){
        var d=new Microsoft.Win32.OpenFolderDialog{InitialDirectory=Directory.Exists(start)?start:""};
        return d.ShowDialog(owner)==true?d.FolderName:null;
    }
    public static string? PickFile(Window owner,string ext){
        var d=new Microsoft.Win32.OpenFileDialog{Filter=ext};return d.ShowDialog(owner)==true?d.FileName:null;
    }
    public static bool Confirm(Window owner,string question)=>MessageBox.Show(owner,question,"WaveText",MessageBoxButton.YesNo,MessageBoxImage.Question,MessageBoxResult.No)==MessageBoxResult.Yes;
    [DllImport("dwmapi.dll")] static extern int DwmSetWindowAttribute(IntPtr h,int id,ref int value,int size);
    public static void Frame(Window w){
        if(!OperatingSystem.IsWindowsVersionAtLeast(10,0,22000)||SystemParameters.HighContrast)return;
        var h=new WindowInteropHelper(w).Handle;
        if(h==IntPtr.Zero)return;
        var c=((SolidColorBrush)B("Accent")).Color;
        int color=c.R|(c.G<<8)|(c.B<<16);
        foreach(var (id,n) in new[]{(20,1),(33,2),(34,0x363333),(35,0x171514),(36,color)}){
            int val=n;DwmSetWindowAttribute(h,id,ref val,4);
        }
    }
    public static Window Dialog(Window owner,string title,int w,int h){
        var win=new Window{Owner=owner,Title=title,Width=w,Height=h,MinWidth=420,MinHeight=240,WindowStartupLocation=WindowStartupLocation.CenterOwner,
            Background=B("Ground"),Foreground=B("Ink"),FontFamily=owner.FontFamily,FontSize=14,Icon=owner.Icon,ShowInTaskbar=false};
        win.SourceInitialized+=(_,_)=>Frame(win);
        win.PreviewKeyDown+=(_,e)=>{if(e.Key==Key.Escape)win.Close();};return win;
    }
}

public sealed class Wave:FrameworkElement
{
    public double[] Peaks=[];
    public int Position,Duration;
    public Action<int>? Jump;
    int lastN=-1;double[]? lastPeaks;
    double[] heights=[];
    public Wave(){
        Cursor=Cursors.Hand;Focusable=true;ClipToBounds=true;
        NameOf(this,T("Позиция в треке","Seek in track","Posición"));
        MouseLeftButtonDown+=(_,e)=>{Focus();CaptureMouse();Move(e.GetPosition(this).X);};
        MouseLeftButtonUp+=(_,e)=>{if(IsMouseCaptured){ReleaseMouseCapture();Move(e.GetPosition(this).X);}};
        MouseMove+=(_,e)=>{if(IsMouseCaptured&&e.LeftButton==MouseButtonState.Pressed)Move(e.GetPosition(this).X);};
        KeyDown+=(_,e)=>{if(e.Key==Key.Left||e.Key==Key.Right){Jump?.Invoke(Position+(e.Key==Key.Left?-5000:5000));e.Handled=true;}};
    }
    void Move(double x)=>Jump?.Invoke((int)(Duration*Math.Clamp(x/Math.Max(1,ActualWidth),0,1)));
    protected override void OnRender(DrawingContext dc){
        double w=ActualWidth,h=ActualHeight;
        if(w<2||h<2)return;
        dc.DrawRectangle(Brushes.Transparent,null,new(0,0,w,h));
        int n=Math.Max(1,Math.Min(Peaks.Length,(int)(w/3)));
        var accent=B("Accent");
        if(Peaks.Length==0){dc.DrawRoundedRectangle(B("Control"),null,new(0,h/2,w,2),1,1);return;}
        if(n!=lastN||Peaks!=lastPeaks){
            heights=new double[n];lastN=n;lastPeaks=Peaks;
            double max=Math.Max(.01,Peaks.Max());
            for(int i=0;i<n;i++){
                double peak=0;for(int k=i*Peaks.Length/n;k<(i+1)*Peaks.Length/n;k++)peak=Math.Max(peak,Peaks[k]);
                heights[i]=Math.Max(.04,Math.Pow(peak/max,1.3));
            }
        }
        var rest=Hex("#898A91");
        double x0=w*Position/Math.Max(Duration,1);
        for(int i=0;i<n;i++){
            double x=i*w/n,bar=heights[i]*(h-4);
            dc.DrawRoundedRectangle(x<=x0?accent:rest,null,new(x,(h-bar)/2,Math.Max(1,w/n*.62),bar),1,1);
        }
        dc.DrawRectangle(B("Ink"),null,new(Math.Max(0,x0-1),0,2,h));
    }
}
