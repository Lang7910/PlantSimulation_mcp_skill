#Requires -Version 5.1
# Opt-in integration test. Only a disposable, isolated 2404 process is controlled.
param(
    [Parameter(Mandatory=$true)][string]$ReleaseDirectory,
    [string]$Python = 'python'
)
$ErrorActionPreference = 'Stop'
$repo = Split-Path -Parent (Split-Path -Parent $PSScriptRoot)
$component = Join-Path $repo 'components\AgentSocket.psobj'
$setup = Join-Path $repo 'setup_project.py'
$meta = Get-Content -LiteralPath (Join-Path $repo 'components\AgentSocket.json') -Raw | ConvertFrom-Json
$demo = Join-Path $ReleaseDirectory 'demo-AgentSocket.spp'
$original = (Get-FileHash -LiteralPath $demo).Hash
$released = Join-Path $ReleaseDirectory 'AgentSocket.psobj'
if ((Get-FileHash -LiteralPath $component).Hash -ne $meta.sha256 -or
    (Get-FileHash -LiteralPath $released).Hash -ne $meta.sha256) {
    throw 'Use the trusted matching release directory and component.'
}
$root = [IO.Path]::GetFullPath([IO.Path]::GetTempPath())
$dir = Join-Path $root ('PlantRepoCheck-' + [Guid]::NewGuid().ToString('N'))
$null = New-Item -ItemType Directory -Path $dir
# Include Unicode and spaces in the identity check without relying on the Windows console code page.
$model = Join-Path $dir ([string][char]0x9879 + [char]0x76ee + ' A.spp')
$other = Join-Path $dir 'other.spp'
$owned = $false
try {
    Copy-Item -LiteralPath $demo -Destination $model
    Copy-Item -LiteralPath $demo -Destination $other
    foreach ($expected in 'created','existing') {
        $result = & $Python -B -X utf8 $setup $model | ConvertFrom-Json
        if ($LASTEXITCODE -ne 0 -or $result.key -ne $expected) {throw 'Key setup failed'}
    }
    $existing = @(Get-Process -Name PlantSimulation2404 -ErrorAction SilentlyContinue | Select-Object -ExpandProperty Id)
    $plant = New-Object -ComObject 'Tecnomatix.PlantSimulation.RemoteControl.24.4'
    $serverPid = $plant.GetCurrentProcessId()
    if (!$serverPid -or $serverPid -in $existing) {throw 'No private Plant Simulation process'}
    $owned = $true
    $plant.SetNoMessageBox(1)
    $plant.LoadModel($model)
    # Leave the release sample's pre-installed instance off. Exercise the new folder from this repo.
    $null = $plant.ExecuteSimTalk('.loadObjectAs("' + $component + '","FromRepo",true,false)')
    $null = $plant.ExecuteSimTalk('.FromRepo.AgentSocket.derive(.Models.Model,"ProjectBridge")')
    $bridge = '.Models.Model.ProjectBridge'
    if (!$plant.ExecuteSimTalk('-> boolean;return .Models.Model.ProjectBridge.Origin=.FromRepo.AgentSocket and not .Models.Model.AgentSocket.Socket.On and not .Models.Model.ProjectBridge.Socket.On and .Models.Model.ProjectBridge.DropDownList.Value=1')) {
        throw 'Class import or initial state check failed'
    }
    $listener = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback,0)
    $listener.Start()
    try { $port = $listener.LocalEndpoint.Port } finally { $listener.Stop() }
    if ($port -eq 30012) {throw 'Refusing to use the default working port'}
    $plant.SetValue("$bridge.Socket.Port", $port)
    $plant.SetValue("$bridge.Socket.On", $true)
    $check = & $Python -B -X utf8 $setup $model --port $port --check | ConvertFrom-Json
    if ($LASTEXITCODE -ne 0 -or !$check.ok -or $check.version -ne $meta.version -or
        $check.bridge -ne $bridge -or $check.canEdit) {throw 'Initial online identity check failed'}
    $otherCheck = & $Python -B -X utf8 $setup $other --port $port --check | ConvertFrom-Json
    if ($LASTEXITCODE -ne 1 -or $otherCheck.error -ne 'model_mismatch') {throw 'Wrong copy allowed'}
    foreach ($phase in 'readonly','edit') {
        if ($phase -eq 'edit') { $plant.SetValue("$bridge.DropDownList.Value", 2) }
        & $Python -B -X utf8 "$PSScriptRoot\check_live.py" $model $port $phase
        if ($LASTEXITCODE -ne 0) {throw "MCP $phase failed"}
    }
    $plant.SetValue("$bridge.Socket.On", $false)
    if ($plant.HasSimulationError()) {throw 'Simulation failure observed'}
    if ((Get-FileHash -LiteralPath $model).Hash -ne $original -or
        (Get-FileHash -LiteralPath $demo).Hash -ne $original) {throw 'On-disk model changed'}
} finally {
    if ($owned) {
        $plant.Quit()
        $null = [Runtime.InteropServices.Marshal]::FinalReleaseComObject($plant)
        Wait-Process -Id $serverPid -Timeout 10 -ErrorAction SilentlyContinue
    }
    $actual = (Resolve-Path -LiteralPath $dir).ProviderPath
    if ((Split-Path -Parent $actual) -eq $root.TrimEnd('\') -and
        (Split-Path -Leaf $actual) -match '^PlantRepoCheck-[0-9a-f]{32}$') {
        # Newly closed files can briefly remain busy in Windows. Only retry this exact fixture.
        for ($attempt = 0; $attempt -lt 10; $attempt++) {
            try {
                if (Test-Path -LiteralPath $actual) {
                    Remove-Item -LiteralPath $actual -Recurse -Force -ErrorAction Stop
                }
                break
            } catch [System.IO.IOException] {
                if ($attempt -eq 9) {throw}
                Start-Sleep -Milliseconds 200
            }
        }
    }
}
