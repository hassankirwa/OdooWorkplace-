$ErrorActionPreference = 'Stop'
$VersionRoot = $PSScriptRoot
$Python = Join-Path $VersionRoot '.venv\Scripts\python.exe'
$OdooBin = Join-Path $VersionRoot 'server\odoo-bin'
$Config = Join-Path $VersionRoot 'config\odoo.conf'

& $Python $OdooBin --config $Config

