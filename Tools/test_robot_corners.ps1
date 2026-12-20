$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$editor = 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$chamber = '/Game/RicochetArena/Chamber'
$map = "$chamber/Lvl_BallisticsChamber?game=$chamber/BP_RA_RobotCornerTestMode.BP_RA_RobotCornerTestMode_C"
$log = Join-Path $project 'Saved/Logs/RobotCornerRuntime.log'
$arguments = @(
    ('"{0}/Rikoshet.uproject"' -f $project), $map, '-game', '-nullrhi', '-unattended',
    '-nosound', '-nop4', '-ddc=InstalledNoZenLocalFallback', ('-abslog="{0}"' -f $log)
)
$game = Start-Process -FilePath $editor -ArgumentList $arguments -WindowStyle Hidden -PassThru
if (-not $game.WaitForExit(90000)) {
    Stop-Process -Id $game.Id -Force
    throw "Robot corner test timed out. See $log"
}
$output = Get-Content -Raw -LiteralPath $log
Select-String -LiteralPath $log -Pattern 'CORNER_(PASS|FAIL|POSITION|RUNTIME)|Blueprint Runtime Error' | ForEach-Object Line
if ($game.ExitCode -ne 0 -or -not $output.Contains('CORNER_RUNTIME_VERIFIED') -or
    $output -match 'CORNER_FAIL|Accessed None|Blueprint Runtime Error|LogBlueprint: Error:|LogScript: Error:') {
    throw "Robot corner regression checks failed. See $log"
}
