' Автозапуск постоянного туннеля Космических Шахмат (Tailscale Funnel)
' Запускает start_tunnel.bat скрыто при входе в Windows
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = "C:\Users\Admin\AppData\Local\Temp\koda-desktop-IlRAAa"
sh.Run """C:\Users\Admin\AppData\Local\Temp\koda-desktop-IlRAAa\start_tunnel.bat""", 0, False