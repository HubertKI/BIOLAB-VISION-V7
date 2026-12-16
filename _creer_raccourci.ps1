param([string]$DestDir)
$ErrorActionPreference = "SilentlyContinue"

# Debloquer tous les binaires extraits depuis un ZIP telecharge (Mark-of-the-Web Windows 10/11)
Get-ChildItem -Path $DestDir -Recurse -ErrorAction SilentlyContinue | Unblock-File -ErrorAction SilentlyContinue

$ws = New-Object -ComObject WScript.Shell
$desk = [Environment]::GetFolderPath("Desktop")
$lnkPath = Join-Path $desk "BIOLAB_VISION 7.0 - CEG de Diabo.lnk"

$pyw = Join-Path $DestDir "runtime_python_win64\pythonw.exe"
$srv = Join-Path $DestDir "server.py"
$ico = Join-Path $DestDir "static\assets\biolab_nebula.ico"

$s = $ws.CreateShortcut($lnkPath)
if (Test-Path $pyw) {
    $s.TargetPath = $pyw
    $s.Arguments  = '"' + $srv + '"'
} else {
    $s.TargetPath = Join-Path $DestDir "LANCER_BIOLAB_VISION.bat"
    $s.Arguments  = ""
}
$s.WorkingDirectory = $DestDir
if (Test-Path $ico) {
    $s.IconLocation = $ico + ",0"
} else {
    $s.IconLocation = "shell32.dll,21"
}
$s.Description = "BIOLAB_VISION 7.0 NEBULA - CEG de Diabo (Fenetre Windows native - fermer la fenetre pour quitter)"
$s.Save()
Write-Host "   [OK] Raccourci Bureau cree : $lnkPath"
