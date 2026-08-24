# 라즈베리파이로 옮길 DB를 뽑는다.
#
#   powershell -ExecutionPolicy Bypass -File scripts\dump_for_pi.ps1 -DbUser <유저>
#
# notices(중복 발송 방지 기록)와 sites(크롤링 셀렉터)만 옮긴다.
# teams/subscriptions는 디스코드 시절 ID라 슬랙에서 의미가 없어 새로 만든다.
param(
    [Parameter(Mandatory = $true)][string]$DbUser,
    [string]$DbName = "notice_bot",
    [string]$DbHost = "127.0.0.1",
    [string]$PgBin  = "C:\Program Files\PostgreSQL\18\bin",
    [string]$Out    = "notices_sites.sql"
)

$pgDump = Join-Path $PgBin "pg_dump.exe"
if (-not (Test-Path $pgDump)) {
    Write-Error "pg_dump를 찾지 못했습니다: $pgDump  (-PgBin 으로 경로를 지정하세요)"
    exit 1
}

& $pgDump -U $DbUser -h $DbHost -d $DbName -t notices -t sites --no-owner --no-acl -f $Out
if ($LASTEXITCODE -ne 0) {
    Write-Error "pg_dump 실패 (exit $LASTEXITCODE)"
    exit $LASTEXITCODE
}

Write-Host "덤프 완료: $Out"
Write-Host "파이에서: psql -U <유저> -h 127.0.0.1 -d $DbName -f $Out"
