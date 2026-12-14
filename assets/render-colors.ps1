$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName PresentationCore,PresentationFramework,WindowsBase
$root = Split-Path -Parent $PSScriptRoot
$assets = Join-Path $root 'assets/marks'
$sizes = @(16,20,24,32,40,48,64)
function New-WaveBrush([string]$color) {
    return [Windows.Media.BrushConverter]::new().ConvertFromString($color)
}
function Write-WaveGeometry($dc,[xml]$svg,[double]$x,[double]$y,[double]$size) {
    $dc.PushTransform([Windows.Media.TranslateTransform]::new($x,$y))
    $dc.PushTransform([Windows.Media.ScaleTransform]::new(($size/64),($size/64)))
    foreach ($path in $svg.svg.path) {
        $dc.DrawGeometry((New-WaveBrush $path.fill),$null,[Windows.Media.Geometry]::Parse($path.d))
    }
    $dc.Pop()
    $dc.Pop()
}
function Export-WaveVector($visual,$width,$height) {
    $bitmap = [Windows.Media.Imaging.RenderTargetBitmap]::new($width,$height,96,96,[Windows.Media.PixelFormats]::Pbgra32)
    $bitmap.Render($visual)
    $encoder = [Windows.Media.Imaging.PngBitmapEncoder]::new()
    $encoder.Frames.Add([Windows.Media.Imaging.BitmapFrame]::Create($bitmap))
    $ms = [IO.MemoryStream]::new()
    try { $encoder.Save($ms); return ,$ms.ToArray() } finally { $ms.Dispose() }
}
$palettes = @{mint='#78e4d0';sky='#86caff';iris='#c4a8ff';rose='#ff9ebc';peach='#ffb37e'}
foreach ($key in $palettes.Keys) {
    $target = (New-Item -ItemType Directory -Force -Path (Join-Path $assets ("colors/"+$key))).FullName
    foreach ($file in (Get-ChildItem -LiteralPath $assets -Filter '*.svg' | Sort-Object Name)) {
        $name = $file.BaseName
        [xml]$svg = Get-Content -LiteralPath $file.FullName -Raw
        foreach ($shape in $svg.svg.path) { $shape.fill = $palettes[$key] }
        if ($name -eq '4-Sync') { $svg.svg.path[1].fill = '#F3F6FB' }
        $frames = @{}
        foreach ($n in $sizes) {
            $v=[Windows.Media.DrawingVisual]::new()
            $dc=$v.RenderOpen()
            Write-WaveGeometry $dc $svg 0 0 $n
            $dc.Close()
            $frames[$n]=Export-WaveVector $v $n $n
        }
        [IO.File]::WriteAllBytes((Join-Path $target ($name+'-40.png')),$frames[40])
        $writer = [IO.BinaryWriter]::new([IO.File]::Create((Join-Path $target ($name + ".ico"))))
        try {
            $writer.Write([UInt16]0)
            $writer.Write([UInt16]1)
            $writer.Write([UInt16]$sizes.Count)
            $offset = 6 + 16 * $sizes.Count
            foreach ($n in $sizes) {
                $writer.Write([byte]($n % 256))
                $writer.Write([byte]($n % 256))
                $writer.Write([UInt16]0)
                $writer.Write([UInt16]1)
                $writer.Write([UInt16]32)
                $writer.Write([int]$frames[$n].Length)
                $writer.Write([int]$offset)
                $offset += $frames[$n].Length
            }
            foreach ($n in $sizes) { $writer.Write([byte[]]$frames[$n]) }
        } finally { $writer.Dispose() }
    }
}
