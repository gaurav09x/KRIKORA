' KRIKORA auto deploy loop (Windows PC, hidden, started at logon).
' Runs auto_deploy.ps1 every 2 minutes. Stop it with Task Manager -> wscript.exe,
' or remove the KRIKORA Auto Deploy value from HKCU Run.
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
here = fso.GetParentFolderName(WScript.ScriptFullName)
ps = here & "\auto_deploy.ps1"
Do
  sh.Run "powershell.exe -NoProfile -WindowStyle Hidden -ExecutionPolicy Bypass -File """ & ps & """", 0, True
  WScript.Sleep 120000
Loop
