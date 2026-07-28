$ErrorActionPreference = 'Stop'
$Workspace = $PSScriptRoot

foreach ($Version in @('odoo17', 'odoo18', 'odoo19')) {
    $PidFile = Join-Path $Workspace "$Version\odoo.pid"
    if (-not (Test-Path -LiteralPath $PidFile)) {
        continue
    }

    $OdooPid = [int](Get-Content -LiteralPath $PidFile)
    $Process = Get-Process -Id $OdooPid -ErrorAction SilentlyContinue
    if ($Process) {
        Stop-Process -Id $OdooPid
        [void]$Process.WaitForExit(10000)
        Write-Host "Stopped $Version (PID $OdooPid)."
    }
    Remove-Item -LiteralPath $PidFile
}
