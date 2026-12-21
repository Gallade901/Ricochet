$ErrorActionPreference = 'Stop'
Add-Type @'
using System;
using System.Runtime.InteropServices;
public static class ChamberRestartKeyboard {
    [DllImport("user32.dll", SetLastError = true)]
    public static extern bool PostMessage(IntPtr window, uint message, UIntPtr key, IntPtr data);
}
'@
$project = Split-Path -Parent $PSScriptRoot
$editor = 'C:\Program Files\Epic Games\UE_5.8\Engine\Binaries\Win64\UnrealEditor.exe'
$chamber = '/Game/RicochetArena/Chamber'
$map = "$chamber/Lvl_BallisticsChamber?game=$chamber/BP_RA_ChamberTestMode.BP_RA_ChamberTestMode_C"
$log = Join-Path $project 'Saved/Logs/ChamberVictoryRestart.log'
$arguments = @(
    ('"{0}/Rikoshet.uproject"' -f $project), $map, '-ChamberRestartCheck', '-game',
    '-windowed', '-resx=640', '-resy=480', '-nosound', '-unattended', '-nop4', '-ddc=InstalledNoZenLocalFallback',
    ('-abslog="{0}"' -f $log)
)
$startedAt = [DateTime]::UtcNow
$game = Start-Process -FilePath $editor -ArgumentList $arguments -WindowStyle Hidden -PassThru
$sent = $false
try {
    for ($i = 0; $i -lt 150; $i++) {
        $game.WaitForExit(1000) | Out-Null
        $logFile = Get-Item -LiteralPath $log -ErrorAction SilentlyContinue
        if ($logFile -and $logFile.LastWriteTimeUtc -ge $startedAt) {
            $output = Get-Content -Raw -LiteralPath $log
            if ($output -match 'CHAMBER_FAIL|CHAMBER_RUNTIME_FAILED|Accessed None|Blueprint Runtime Error') {
                throw "Victory checks failed. See $log"
            }
            if ($sent -and $output -match "(?s)CHAMBER_VICTORY_AWAITING_R.*Game class is 'BP_RA_ChamberGameMode_C'.*Load map complete /Game/RicochetArena/Chamber/Lvl_BallisticsChamber") {
                Write-Host "R after victory loaded a new run with the normal chamber game mode."
                return
            }
            if (-not $sent -and $output -match 'CHAMBER_VICTORY_AWAITING_R') {
                $game.Refresh()
                $window = $game.MainWindowHandle
                if ($window -eq [IntPtr]::Zero) { throw 'The test game has no input window.' }
                $r = [UIntPtr]::new(0x52)
                if (-not [ChamberRestartKeyboard]::PostMessage($window, 0x0100, $r, [IntPtr]0x00130001)) {
                    throw 'Could not deliver R key down to the test game.'
                }
                Start-Sleep -Milliseconds 200
                [ChamberRestartKeyboard]::PostMessage($window, 0x0101, $r, [IntPtr](-1072496639)) | Out-Null
                $sent = $true
                Write-Host "Sent R to the chamber game window."
            }
        }
        if ($game.HasExited) { throw "Game exited before completing the restart. See $log" }
    }
    throw "Victory restart timed out. See $log"
}
finally {
    if (-not $game.HasExited) { Stop-Process -Id $game.Id }
}
