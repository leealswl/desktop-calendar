' 바탕화면 캘린더 - 콘솔 창 없이 실행
Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
' Python이 PATH에 등록돼 있으면 어느 PC에서나 동작
pyw = "pythonw.exe"
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = scriptDir
sh.Run """" & pyw & """ """ & scriptDir & "\calendar_app.py""", 0, False
