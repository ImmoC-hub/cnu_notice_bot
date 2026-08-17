' Launch the notice bot with no console window (background mode).
' stdout/stderr are appended to logs\bot.log.
' Double-click this file, or put a shortcut to it in shell:startup for auto-start.

Option Explicit

Const MAX_LOG_BYTES = 5242880  ' 5MB, rotated to bot.log.1

Dim Q, shell, fso, root, logDir, logPath, cmd
Q = Chr(34)

Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")

root = fso.GetParentFolderName(WScript.ScriptFullName)
logDir = root & "\logs"
logPath = logDir & "\bot.log"

' Already running? Do nothing (prevents duplicate bot logins).
If IsAlreadyRunning() Then
    WScript.Quit 0
End If

If Not fso.FolderExists(logDir) Then
    fso.CreateFolder logDir
End If

' Rotate the log when it gets large.
If fso.FileExists(logPath) Then
    If fso.GetFile(logPath).Size > MAX_LOG_BYTES Then
        If fso.FileExists(logPath & ".1") Then fso.DeleteFile logPath & ".1", True
        fso.MoveFile logPath, logPath & ".1"
    End If
End If

' cwd must be the project root: config.py resolves client_secret.json relative to it.
shell.CurrentDirectory = root

' -u keeps output unbuffered so the log stays current.
cmd = "cmd /c " & Q & Q & root & "\.venv\Scripts\python.exe" & Q & " -u " & _
      Q & "notice_bot\main.py" & Q & " >> " & Q & logPath & Q & " 2>&1" & Q

' 0 = hidden window, False = do not wait.
shell.Run cmd, 0, False


Function IsAlreadyRunning()
    Dim wmi, procs, proc
    IsAlreadyRunning = False
    On Error Resume Next
    Set wmi = GetObject("winmgmts:\\.\root\cimv2")
    Set procs = wmi.ExecQuery( _
        "SELECT CommandLine FROM Win32_Process WHERE Name = 'python.exe'")
    If Err.Number <> 0 Then
        Err.Clear
        Exit Function
    End If
    For Each proc In procs
        If Not IsNull(proc.CommandLine) Then
            If InStr(LCase(proc.CommandLine), "notice_bot\main.py") > 0 Then
                IsAlreadyRunning = True
            End If
        End If
    Next
    On Error GoTo 0
End Function
