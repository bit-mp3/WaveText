using System.Windows.Data;
using System.Windows.Shapes;
using ShapePath=System.Windows.Shapes.Path;
namespace WaveText;

static class Artwork
{
    // All toolbar symbols use the same 24-unit drawing grid, independent of installed fonts.
    static readonly Dictionary<string,string> paths=new(){
        ["play"]="M7 4.5 Q7 3 8.5 3.8 L20 10.8 Q21.5 12 20 13.2 L8.5 20.2 Q7 21 7 19.5Z",
        ["pause"]="M6.5 5H10V19H6.5Z M14 5H17.5V19H14Z",
        ["folder"]="M2 7V5Q2 3.5 4 3.5H9L11.5 6H20Q22 6 22 8V18Q22 20 20 20H4Q2 20 2 18Z M2 9H22",
        ["newFolder"]="M2 7V5Q2 4 4 4H9L12 7H20Q22 7 22 9V18Q22 20 20 20H4Q2 20 2 18Z M12 11V17 M9 14H15",
        ["audio"]="M9 17V6L20 3.5V14 M9 9L20 6.5 M9 17A3.5 3 0 1 1 2 17A3.5 3 0 1 1 9 17 M20 14A3.5 3 0 1 1 13 14A3.5 3 0 1 1 20 14",
        ["card"]="M5 20V4Q5 2 7 2H15L20 7V20Q20 22 18 22H7Q5 22 5 20 M9 5V8 M12 5V8 M15 6V8 M9 15L11 17L16 12",
        ["settings"]="M9.5 3L10 1.8H14L14.8 4.6L17 5.8L20 5.2L22 8.7L20 11V13L22 15.3L20 18.8L17 18.2L14.8 19.4L14 22H10L9.2 19.4L7 18.2L4 18.8L2 15.3L4 13V11L2 8.7L4 5.2L7 5.8L9.2 4.6Z M16 12A4 4 0 1 1 8 12A4 4 0 1 1 16 12",
        ["tune"]="M3 7H8 M12 7H21 M3 17H13 M17 17H21 M12 7A2.5 2.5 0 1 0 7 7A2.5 2.5 0 1 0 12 7 M17 17A2.5 2.5 0 1 0 12 17A2.5 2.5 0 1 0 17 17",
        ["refresh"]="M20 5V10H15 M20 10A8.5 8.5 0 1 0 19.7 16",
        ["choose"]="M3 6L4.5 7.5L7 4 M3 13L4.5 14.5L7 11 M3 20L4.5 21.5L7 18 M11 6H21 M11 13H21 M11 20H21",
        ["filter"]="M2 4H22L14 13V19L10 21V13Z",
        ["check"]="M4 12L9 17L20 6",
        ["edit"]="M4 16L16.5 3.5Q18 2 19.5 3.5L21 5Q22 6 20.5 7.5L8 20L3 21Z M14.5 5.5L18.5 9.5",
        ["time"]="M20 14A8 8 0 1 1 4 14A8 8 0 1 1 20 14 M12 9V14L15 15 M9 2H15 M12 2V5 M18 8L20 6",
        ["up"]="M12 21V4 M4 12L12 4L20 12",
        ["search"]="M17 10A7 7 0 1 1 3 10A7 7 0 1 1 17 10 M15 15L21 21"
    };
    public static FrameworkElement Symbol(string name,double size=18){
        var icon=new ShapePath{Data=Geometry.Parse(paths[name]),StrokeThickness=1.95,
            StrokeStartLineCap=PenLineCap.Round,StrokeEndLineCap=PenLineCap.Round,StrokeLineJoin=PenLineJoin.Round};
        icon.SetBinding(name is "play" or "pause"?Shape.FillProperty:Shape.StrokeProperty,
            new Binding("Foreground"){RelativeSource=new RelativeSource(RelativeSourceMode.FindAncestor,typeof(Control),1)});
        var canvas=new Canvas{Width=24,Height=24};
        canvas.Children.Add(icon);
        return new Viewbox{Width=size,Height=size,Child=canvas,Focusable=false};
    }
    public static BitmapSource Mark(Brush accent,int size,bool tile){
        var visual=new DrawingVisual();
        using(var dc=visual.RenderOpen()){
            dc.PushTransform(new ScaleTransform(size/48d,size/48d));
            if(tile)dc.DrawRoundedRectangle(Hex("#151619"),null,new(0,0,48,48),13,13);
            else {dc.PushTransform(new ScaleTransform(1.11,1.11,24,24));}
            var pen=new Pen(accent,5.6){StartLineCap=PenLineCap.Round,EndLineCap=PenLineCap.Round,LineJoin=PenLineJoin.Round};
            dc.DrawGeometry(null,pen,Geometry.Parse("M5.5 18 C10 18 8 34 14 34 C20 34 19 10 24 10 C29 10 27.5 34 33 34 C38.5 34 37 15 42.5 15"));
            if(!tile)dc.Pop();
            dc.Pop();
        }
        var bitmap=new RenderTargetBitmap(size,size,96,96,PixelFormats.Pbgra32);
        bitmap.Render(visual);bitmap.Freeze();return bitmap;
    }
    public static Brush Deck(Color accent){
        var tint=Color.FromRgb((byte)(27+accent.R*.12),(byte)(28+accent.G*.12),(byte)(31+accent.B*.12));
        return new LinearGradientBrush(tint,Color.FromRgb(30,31,35),12);
    }
}
