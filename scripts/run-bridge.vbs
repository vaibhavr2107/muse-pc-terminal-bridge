' Muse PC Terminal Bridge launcher - no console window, no focus flash.
' Usage: wscript run-bridge.vbs [--background|--quit]
Option Explicit
Dim shell, fso, scriptDir, bridge, args, i, cmd
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
bridge = fso.BuildPath(fso.GetParentFolderName(scriptDir), "src\bridge.py")
args = ""
For i = 0 To WScript.Arguments.Count - 1
  args = args & " " & WScript.Arguments(i)
Next
cmd = "pyw -3 """ & bridge & """" & args
On Error Resume Next
shell.Run cmd, 0, False
If Err.Number <> 0 Then
  Err.Clear
  shell.Run "pythonw """ & bridge & """" & args, 0, False
End If
