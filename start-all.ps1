$ErrorActionPreference = 'Stop'
$Workspace = $PSScriptRoot

function Test-LocalPort {
    param([int]$Port)

    foreach ($Line in & netstat.exe -ano -p TCP) {
        if ($Line -match "^\s*TCP\s+127\.0\.0\.1:$Port\s+\S+\s+LISTENING\s+\d+\s*$") {
            return $true
        }
    }
    return $false
}

function Get-ListeningProcessId {
    param([int]$Port)

    foreach ($Line in & netstat.exe -ano -p TCP) {
        if ($Line -match "^\s*TCP\s+127\.0\.0\.1:$Port\s+\S+\s+LISTENING\s+(\d+)\s*$") {
            return [int]$Matches[1]
        }
    }
    return $null
}

$Instances = @(
    @{
        Name = 'Odoo 17'
        Root = Join-Path $Workspace 'odoo17'
        Port = 8069
    },
    @{
        Name = 'Odoo 18'
        Root = Join-Path $Workspace 'odoo18'
        Port = 8070
    },
    @{
        Name = 'Odoo 19'
        Root = Join-Path $Workspace 'odoo19'
        Port = 8071
    }
)

foreach ($Instance in $Instances) {
    if (Test-LocalPort -Port $Instance.Port) {
        Write-Host "$($Instance.Name) is already listening on port $($Instance.Port)."
        continue
    }

    $Python = Join-Path $Instance.Root '.venv\Scripts\python.exe'
    $OdooBin = Join-Path $Instance.Root 'server\odoo-bin'
    $Config = Join-Path $Instance.Root 'config\odoo.conf'
    $PidFile = Join-Path $Instance.Root 'odoo.pid'
    $Process = Start-Process -FilePath $Python `
        -ArgumentList @($OdooBin, '--config', $Config) `
        -WorkingDirectory $Instance.Root `
        -WindowStyle Hidden `
        -PassThru
    Write-Host "Started $($Instance.Name) as PID $($Process.Id); waiting for port $($Instance.Port)."
}

$Deadline = (Get-Date).AddSeconds(45)
do {
    $Pending = @($Instances | Where-Object {
        -not (Test-LocalPort -Port $_.Port)
    })
    if ($Pending.Count -eq 0) {
        break
    }
    Start-Sleep -Milliseconds 500
} while ((Get-Date) -lt $Deadline)

foreach ($Instance in $Instances) {
    if (-not (Test-LocalPort -Port $Instance.Port)) {
        throw "$($Instance.Name) did not begin listening on port $($Instance.Port). Check its log."
    }

    $PidFile = Join-Path $Instance.Root 'odoo.pid'
    $ListeningPid = Get-ListeningProcessId -Port $Instance.Port
    if ($ListeningPid) {
        Set-Content -LiteralPath $PidFile -Value $ListeningPid
    }
    Write-Host "$($Instance.Name): http://localhost:$($Instance.Port)"
}
