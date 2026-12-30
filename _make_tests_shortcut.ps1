$ErrorActionPreference = 'Stop'
$ws = New-Object -ComObject WScript.Shell
$lnk = $ws.CreateShortcut('C:\Users\Admin\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup\CosmicChessTests.lnk')
$lnk.TargetPath = 'C:\Users\Admin\AppData\Local\Temp\koda-desktop-IlRAAa\start_tests.vbs'
$lnk.WorkingDirectory = 'C:\Users\Admin\AppData\Local\Temp\koda-desktop-IlRAAa'
$lnk.WindowStyle = 7
$lnk.Description = 'Test server for Cosmic Chess _test_*.html pages (port 8799)'
$lnk.Save()
Write-Output 'shortcut created'
Get-Item 'C:\Users\Admin\AppData\Roaming\Microsoft\Windows\Start Menu\Programs\Startup\CosmicChessTests.lnk' | Select-Object Name, Length