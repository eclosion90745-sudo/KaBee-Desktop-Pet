$ErrorActionPreference = 'Stop'
$exe = Join-Path $PSScriptRoot 'KaBeeDesktopPet.exe'
if (-not (Test-Path $exe)) {
    Write-Host '找不到 KaBeeDesktopPet.exe，請先解壓完整的下載包。' -ForegroundColor Red
    exit 1
}
$desktop = [Environment]::GetFolderPath('Desktop')
$shortcutPath = Join-Path $desktop '卡be 桌面寵物.lnk'
$shell = New-Object -ComObject WScript.Shell
$shortcut = $shell.CreateShortcut($shortcutPath)
$shortcut.TargetPath = $exe
$shortcut.WorkingDirectory = $PSScriptRoot
$shortcut.IconLocation = (Join-Path $PSScriptRoot 'KaBee.ico')
$shortcut.Description = '卡be 桌面寵物'
$shortcut.Save()
Write-Host "已建立桌面捷徑：$shortcutPath" -ForegroundColor Green
