#Requires -Version 7.0
param([string] $Target, [string] $Revision)

$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
. "$PSScriptRoot/../sessions/storage.ps1"
. "$PSScriptRoot/model.ps1"
. "$PSScriptRoot/live.ps1"

function Start-ViewerListener {
    # HttpListener requires an explicit port. Retry if another process takes
    # the ephemeral port between allocation and registration.
    for ($attempt = 0; $attempt -lt 4; $attempt++) {
        $socket = [Net.Sockets.TcpListener]::new([Net.IPAddress]::Loopback, 0)
        $socket.Start()
        try { $port = $socket.LocalEndpoint.Port } finally { $socket.Stop() }
        $listener = [Net.HttpListener]::new()
        $listener.Prefixes.Add("http://127.0.0.1:$port/$(New-SessionId)/")
        try {
            $listener.Start()
            return $listener
        } catch {
            $listener.Close()
            if ($attempt -eq 3) { throw }
        }
    }
}

function Get-ViewerResource($Path, $Model, $Live) {
    if ($Live) {
        Update-ViewerSession $Live
        if ($Path -ceq 'state.json') { return 'application/json', $Live.json }
        $Model = $Live.current
        if ($Path -cmatch '^revisions/([1-9][0-9]{0,18})/(model\.json|Model\.glb|Preview\.png)$') {
            if (!$Live.history.Contains($Matches[1])) { return }
            $Path = $Matches[2]
            $Model = Get-ViewerRevision $Live ([long]$Matches[1])
            if (!$Model) { return }
        }
    }
    switch -CaseSensitive ($Path) {
        'model.json' {
            $meta = $Model.metadata + @{ live = [bool]$Live }
            return 'application/json', [Text.Encoding]::UTF8.GetBytes((ConvertTo-Json -InputObject $meta -Compress -Depth 8))
        }
        'Model.glb' { return 'model/gltf-binary', $Model.glb }
        'Preview.png' { if ($Model.preview) { return 'image/png', $Model.preview } }
    }
}

function Send-ViewerResponse($Context, $Resources, $Prefix, $Model, $Live) {
    $request = $Context.Request
    $response = $Context.Response
    try {
        if ($request.HttpMethod -cnotin 'GET','HEAD') {
            $response.StatusCode = 405
            return
        }
        $response.Headers['Cache-Control'] = 'no-store'
        $resource = $Resources[$request.RawUrl]
        if (!$resource -and $request.RawUrl.StartsWith($Prefix, [StringComparison]::Ordinal)) {
            try {
                $resource = Get-ViewerResource $request.RawUrl.Substring($Prefix.Length) $Model $Live
            } catch {
                # A broken or temporarily unavailable workspace must not kill the
                # listener. The client keeps its last complete scene and retries.
                $response.StatusCode = 503
                return
            }
        }
        if (!$resource) {
            $response.StatusCode = 404
            return
        }
        $response.Headers['Referrer-Policy'] = 'no-referrer'
        $response.Headers['X-Content-Type-Options'] = 'nosniff'
        $response.Headers['Content-Security-Policy'] = "default-src 'none'; script-src 'self'; style-src 'self'; img-src 'self' data: blob:; connect-src 'self' blob: data:; frame-ancestors 'none'; base-uri 'none'"
        if ($resource[2]) { $response.Headers['Content-Encoding'] = $resource[2] }
        $response.ContentType = $resource[0]
        $response.ContentLength64 = $resource[1].Length
        if ($request.HttpMethod -ceq 'GET') { $response.OutputStream.Write($resource[1], 0, $resource[1].Length) }
    } catch [Net.HttpListenerException] {
        # The tab can close mid-transfer.
    } finally {
        $response.Close()
    }
}

$listener = $null
$started = $false
try {
    $live = $null
    $model = $null
    if (!$Revision -and [IO.Directory]::Exists($Target) -and [IO.File]::Exists((Join-Path $Target 'Session.json'))) {
        Assert-PlainItem $Target
        $state = Read-Session $Target
        if (!$state.current) { Stop-Session not_found 'Build a successful session revision first.' }
        $live = @{ path = $Target; id = $state.id; history = @{} }
        Update-ViewerSession $live
        $initial = $live.current.metadata
    } else {
        $model = Read-ViewerModel $Target $Revision
        $initial = $model.metadata
    }
    $root = [IO.Path]::GetFullPath("$PSScriptRoot/../../viewer")
    $listener = Start-ViewerListener
    $url = @($listener.Prefixes)[0]
    $prefix = ([uri]$url).AbsolutePath
    $resources = @{
        $prefix = 'text/html; charset=utf-8', [IO.File]::ReadAllBytes("$root/index.html")
        "${prefix}style.css" = 'text/css; charset=utf-8', [IO.File]::ReadAllBytes("$root/style.css")
        "${prefix}viewer.js" = 'text/javascript; charset=utf-8', [IO.File]::ReadAllBytes("$root/dist/viewer.js.gz"), 'gzip'
    }
    $idle = 600
    $result = [ordered]@{
        ok = $true; command = 'view'; url = $url; process_id = $PID; idle_seconds = $idle
        name = $initial.name; revision = $initial.revision; live = [bool]$live
    }
    [Console]::WriteLine((ConvertTo-Json -InputObject $result -Compress))
    $started = $true
    while ($listener.IsListening) {
        $pending = $listener.GetContextAsync()
        if (!$pending.Wait([timespan]::FromSeconds($idle))) { break }
        Send-ViewerResponse $pending.Result $resources $prefix $model $live
    }
} catch {
    if (!$started) {
        $code = $_.Exception.Data['code']
        if (!$code) { $code = 'viewer_unavailable' }
        $failure = [ordered]@{ ok = $false; command = 'view'; code = $code; error = $_.Exception.Message }
        [Console]::WriteLine((ConvertTo-Json -InputObject $failure -Compress))
    }
    exit 1
} finally {
    if ($listener) { $listener.Close() }
}
