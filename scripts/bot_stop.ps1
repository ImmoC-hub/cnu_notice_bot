# 백그라운드로 돌고 있는 공지봇 프로세스를 종료한다.
$procs = Get-CimInstance Win32_Process |
    Where-Object { $_.Name -eq 'python.exe' -and $_.CommandLine -like '*notice_bot\main.py*' }

if (-not $procs) {
    Write-Host '실행 중인 공지봇이 없습니다.'
    return
}

foreach ($p in $procs) {
    Stop-Process -Id $p.ProcessId -Force
    Write-Host "공지봇 종료됨 (PID $($p.ProcessId))"
}
