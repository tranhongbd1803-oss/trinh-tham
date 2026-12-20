param(
    [Parameter(Mandatory=$true)][string]$AssetsDir,
    [Parameter(Mandatory=$true)][string]$JsonSpecPath,
    [Parameter(Mandatory=$true)][string]$OutPng
)
$ErrorActionPreference = "Stop"
Add-Type -AssemblyName PresentationCore, PresentationFramework, WindowsBase

$spec = Get-Content -Raw -Encoding UTF8 $JsonSpecPath | ConvertFrom-Json
$d1 = [string]$spec.dong1
$d2 = [string]$spec.dong2
$mota = [string]$spec.mota
if ($spec.upper) {
    $d1 = $d1.ToUpper()
    $d2 = $d2.ToUpper()
}

$fontsPath = (Resolve-Path (Join-Path $AssetsDir "fonts")).Path.TrimEnd('\','/') + "\"
$fontsDirUri = ([System.Uri]$fontsPath).AbsoluteUri
$ffTitle = New-Object System.Windows.Media.FontFamily([System.Uri]$fontsDirUri, "./#Liberation Serif, Georgia, Times New Roman")
$ffBody  = New-Object System.Windows.Media.FontFamily([System.Uri]$fontsDirUri, "./#Inter, Segoe UI, Segoe UI Emoji")

$bc = New-Object System.Windows.Media.BrushConverter
$brushTitle = [System.Windows.Media.Brush]$bc.ConvertFromString("#0F3FB5")
$brushBody  = [System.Windows.Media.Brush]$bc.ConvertFromString("#1C5560")

$canvas = New-Object System.Windows.Controls.Canvas
$canvas.Width = 1080
$canvas.Height = 1920
$canvas.Background = [System.Windows.Media.Brushes]::Transparent

# Title block (x=270, y=1302, w=680)
$tbTitle = New-Object System.Windows.Controls.TextBlock
$tbTitle.Width = 680
$tbTitle.TextAlignment = [System.Windows.TextAlignment]::Center
$tbTitle.TextWrapping = [System.Windows.TextWrapping]::Wrap
$tbTitle.FontFamily = $ffTitle
$tbTitle.FontWeight = [System.Windows.FontWeights]::Bold
$tbTitle.FontStyle = [System.Windows.FontStyles]::Italic
$tbTitle.FontSize = 39
$tbTitle.LineHeight = 42
$tbTitle.LineStackingStrategy = [System.Windows.LineStackingStrategy]::BlockLineHeight
$tbTitle.Foreground = $brushTitle
$tbTitle.Text = "$d1`n$d2"
[System.Windows.Controls.Canvas]::SetLeft($tbTitle, 270)
[System.Windows.Controls.Canvas]::SetTop($tbTitle, 1302)
[void]$canvas.Children.Add($tbTitle)

# Body block (x=190, y=1402, w=740)
$tbBody = New-Object System.Windows.Controls.TextBlock
$tbBody.Width = 740
$tbBody.TextAlignment = [System.Windows.TextAlignment]::Center
$tbBody.TextWrapping = [System.Windows.TextWrapping]::Wrap
$tbBody.FontFamily = $ffBody
$tbBody.FontWeight = [System.Windows.FontWeights]::Light
$tbBody.FontStyle = [System.Windows.FontStyles]::Italic
$tbBody.FontSize = 35
$tbBody.LineHeight = 42
$tbBody.LineStackingStrategy = [System.Windows.LineStackingStrategy]::BlockLineHeight
$tbBody.Foreground = $brushBody
$tbBody.Text = $mota
[System.Windows.Controls.Canvas]::SetLeft($tbBody, 190)
[System.Windows.Controls.Canvas]::SetTop($tbBody, 1402)
[void]$canvas.Children.Add($tbBody)

# Measure & Arrange
$size = New-Object System.Windows.Size(1080, 1920)
$canvas.Measure($size)
$canvas.Arrange((New-Object System.Windows.Rect(0, 0, 1080, 1920)))
$canvas.UpdateLayout()

$tH = [math]::Round($tbTitle.ActualHeight)
$tBottom = 1302 + $tH
$dH = [math]::Round($tbBody.ActualHeight)
$dBottom = 1402 + $dH

if ($tH -gt 90) {
    $lines = [math]::Round($tH / 42.0)
    [Console]::Error.WriteLine("CANH BAO: Tieu de qua dai (dang chiem $lines dong, cao ${tH}px) -> rut moi dong <=28 ky tu!")
}
if ($tBottom -gt 1396) {
    [Console]::Error.WriteLine("CANH BAO: Tieu de (day ${tBottom}px) cham/de len mo ta (dinh 1402px)!")
}
if ($dBottom -gt 1765) {
    [Console]::Error.WriteLine("CANH BAO: Mo ta bi tran mep duoi khung xanh (day ${dBottom}px > 1765px) -> rut bot chu!")
}

$rtb = New-Object System.Windows.Media.Imaging.RenderTargetBitmap(1080, 1920, 96, 96, [System.Windows.Media.PixelFormats]::Pbgra32)
$rtb.Render($canvas)

$enc = New-Object System.Windows.Media.Imaging.PngBitmapEncoder
$enc.Frames.Add([System.Windows.Media.Imaging.BitmapFrame]::Create($rtb))

$outDir = Split-Path -Parent $OutPng
if ($outDir -and -not (Test-Path $outDir)) { New-Item -ItemType Directory -Force -Path $outDir | Out-Null }
$fs = [System.IO.File]::Open($OutPng, [System.IO.FileMode]::Create)
try {
    $enc.Save($fs)
} finally {
    $fs.Close()
}
Write-Output "Da ve the chu: $OutPng  (tieu de: ${tH}px, mo ta day: ${dBottom}px)"
