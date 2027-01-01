# Assemble the four fictional looks as a silent video. No customer inputs.
$ErrorActionPreference = 'Stop'
$dir = Join-Path $PSScriptRoot '../output/imagegen/part4-01'
$source = Join-Path $dir 'outfits.png'
$target = Join-Path $dir 'outfits.mp4'
if (!(Test-Path -LiteralPath $source -PathType Leaf)) {throw 'Missing fictional outfit fixture'}
if (Test-Path -LiteralPath $target) {throw 'Video exists. Keep the original.'}
$graph = @(
    "crop=w=384:h=1024:x='384*floor(n/60)':y=0",
    "pad=w=1024:h=1024:x=0:y=0:color=0x10232E",
    "drawbox=x=448:y=147:w=508:h=2:color=0x43606D:t=fill",
    "drawbox=x=448:y=820:w=508:h=2:color=0x43606D:t=fill"
)
function New-LookCaption([string]$copy, [int]$x, [int]$y, [int]$size, [string]$font, [string]$ink) {
    "drawtext=fontfile='C\:/Windows/Fonts/$font.ttf':text='$copy':fontsize=$size" +
    ":x=$x" + ":y=$y" + ":fontcolor=0x$ink"
}
$graph += New-LookCaption 'FASHION VISION   /   AI' 448 79 25 'segoeuib' '78E1C3'
$graph += New-LookCaption '04.01    /    OUTFIT COMPARISON' 448 873 22 'segoeuib' 'E6EEF2'
$graph += New-LookCaption 'Synthetic catalogue    /    Offline test' 448 922 22 'segoeui' 'A9C0CC'
$names = @('Navy','Teal','Navy','Teal')
$pants = @('Grey','Sand','Sand','Grey')
for ($i=0; $i -lt 4; $i++) {
    $from = 60*$i
    $to = $from+59
    $when = ":enable='between(n,$from,$to)'"
    $graph += (New-LookCaption ("LOOK   0"+($i+1)+"    /    04") 448 273 26 'segoeuib' '78E1C3')+$when
    $graph += (New-LookCaption ($names[$i]+' shirt') 445 369 67 'segoeuib' 'F8FAFA')+$when
    $graph += (New-LookCaption ($pants[$i]+' trousers') 445 471 67 'segoeuil' 'F8FAFA')+$when
    for ($j=0; $j -lt 4; $j++) {
        $x = 448+130*$j
        $ink = if ($j -le $i) {'78E1C3'} else {'43606D'}
        $graph += "drawbox=x=$x"+":y=676:w=116:h=7:color=0x$ink"+":t=fill"+$when
    }
}
& ffmpeg -v error -n -loop 1 -framerate 24 -i $source -vf ($graph -join ',') -frames:v 240 -an -c:v libx264 -crf 23 -pix_fmt yuv420p -movflags +faststart $target
if ($LASTEXITCODE -ne 0) {throw 'Video assembly failed'}
& ffprobe -v error -show_entries stream=codec_name,width,height,nb_frames,duration $target
