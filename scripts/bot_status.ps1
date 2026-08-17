# 공지봇 실행 여부와 최근 로그를 보여준다.
$root = Split-Path -Parent $PSScriptRoot
$log = Join-Path $root 'logs\bot.log'

$procs = Get-CimInstance Win32_Process |
    Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*notice_bot\main.py*' }

if ($procs) {
    foreach ($p in $procs) { Write-Host "실행 중 (PID $($p.ProcessId))" }
} else {
    Write-Host '실행 중이 아닙니다.'
}

Write-Host ''
Write-Host '--- logs\bot.log (마지막 20줄) ---'
if (Test-Path $log) {
    Get-Content $log -Tail 20 -Encoding UTF8
} else {
    Write-Host '로그 파일이 아직 없습니다.'
}
