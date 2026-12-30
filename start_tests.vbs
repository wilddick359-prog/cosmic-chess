' Автозапуск тест-сервера Космических Шахмат (порт 8799).
' Запускает serve_tests.py скрыто (pythonw) при входе в Windows.
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = "C:\Users\Admin\AppData\Local\Temp\koda-desktop-IlRAAa"
sh.Run "pythonw serve_tests.py 8799", 0, False