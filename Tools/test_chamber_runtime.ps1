$ErrorActionPreference = 'Stop'
$project = Split-Path -Parent $PSScriptRoot
$editor = 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$chamber = '/Game/RicochetArena/Chamber'
$reports = @()

foreach ($scenario in @('Victory', 'Defeat')) {
    $mode = if ($scenario -eq 'Victory') { 'BP_RA_ChamberTestMode' } else { 'BP_RA_ChamberDefeatTestMode' }
    $map = '{0}/Lvl_BallisticsChamber?game={0}/{1}.{1}_C' -f $chamber, $mode
    $log = Join-Path $project "Saved/Logs/ChamberRuntime$scenario.log"
    $arguments = @(
        ('"{0}/Rikoshet.uproject"' -f $project), $map, '-game', '-nullrhi', '-unattended',
        '-nosound', '-nop4', '-ddc=InstalledNoZenLocalFallback', ('-abslog="{0}"' -f $log)
    )
    $game = Start-Process -FilePath $editor -ArgumentList $arguments -WindowStyle Hidden -PassThru
    if (-not $game.WaitForExit(240000)) {
        Stop-Process -Id $game.Id -Force
        throw "Chamber $scenario test timed out. See $log"
    }
    $output = Get-Content -Raw -LiteralPath $log
    $checks = @([regex]::Matches($output, 'CHAMBER_PASS ([a-z0-9_]+)') | ForEach-Object { $_.Groups[1].Value })
    $required = if ($scenario -eq 'Victory') { 'victory_requires_all_five_waves' } else { 'defeat_stops_new_spawns' }
    $passed = ($game.ExitCode -eq 0 -and $checks.Contains($required) -and $output.Contains('CHAMBER_RUNTIME_VERIFIED') -and
        $output -notmatch 'CHAMBER_FAIL|CHAMBER_RUNTIME_FAILED|Accessed None|Blueprint Runtime Error|LogBlueprint: Error:|LogScript: Error:')
    Select-String -LiteralPath $log -Pattern 'CHAMBER_(PASS|FAIL|RUNTIME)|Blueprint Runtime Error' | ForEach-Object Line
    $reports += [ordered]@{ scenario = $scenario; passed = $passed; count = $checks.Count; checks = $checks; log = $log }
}

$outputDir = Join-Path $project 'Saved/Automation/Chamber'
New-Item -ItemType Directory -Force -Path $outputDir | Out-Null
$reports | ConvertTo-Json -Depth 4 | Set-Content -Encoding utf8 -LiteralPath (Join-Path $outputDir 'runtime_report.json')
if ($reports.passed -contains $false) { throw 'Chamber runtime checks failed. See Saved/Logs/ChamberRuntime*.log.' }
$count = ($reports | ForEach-Object { $_['count'] } | Measure-Object -Sum).Sum
Write-Host "Chamber verified in both scenarios. $count checks passed."
