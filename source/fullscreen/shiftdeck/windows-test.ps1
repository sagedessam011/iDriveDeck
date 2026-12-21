# Test the actual downloaded Windows artifact. All requests stay on loopback.
$ErrorActionPreference = "Stop"
$dest = Join-Path $env:RUNNER_TEMP "ShiftDeck"
Expand-Archive -LiteralPath "build/iDriveDeck-Windows-x64.zip" -DestinationPath $dest
$exe = Join-Path $dest "ID6AppsInstaller.exe"
$expected = ((Get-Content (Join-Path $dest "SHA256SUMS.txt") -Raw) -split '\s+')[0]
if ((Get-FileHash $exe -Algorithm SHA256).Hash -ne $expected) { throw "Invalid EXE digest" }
$log = Join-Path $dest "startup.txt"
$app = Start-Process $exe -ArgumentList "-no-browser" -RedirectStandardOutput $log -PassThru
try {
    for ($i=0; $i -lt 60; $i++) {
        if ($app.HasExited) { throw "Installer did not start" }
        Start-Sleep -Milliseconds 250
        $url = [string](Get-Content $log -Raw)
        if ($url.Trim() -match '^http://127\.0\.0\.1:\d+/[0-9a-f]{48}/$') { break }
    }
    $url = $url.Trim()
    if ($url -notmatch '^http://127\.0\.0\.1:\d+/[0-9a-f]{48}/$') { throw "No valid loopback URL" }
    $origin = ([uri]$url).GetLeftPart([System.UriPartial]::Authority)
    $page = (Invoke-WebRequest -Uri $url).Content
    $name = (Get-Content "packages/nameplate.txt" -Raw).Trim()
    if (-not $page.Contains("App installer") -or
        $page -notmatch 'id="shift-name"[^>]*value="([^"]*)"') { throw "Missing nameplate field" }
    if ([Net.WebUtility]::HtmlDecode($Matches[1]) -cne $name) { throw "Incorrect nameplate" }
    $params = @{ Method="Post"; Headers=@{Origin=$origin}; ContentType="application/json" }
    $invalid = Invoke-RestMethod @params -Uri ($url+"install") -Body '{"CheckOnly":true,"Fullscreen":true,"Apps":["ShiftDeck","BoostDeck"],"Nameplate":""}'
    if ($invalid.Message -notmatch "ASCII") { throw "Name validation failed" }
    foreach ($menu in @('ShiftDeck','BoostDeck','CarPlayDeck','LaunchDeck','WarmDeck','DeckAppearance','MhdMaps','ID6LibraryLab')) {
        if (-not $page.Contains($menu)) { throw "Missing $menu" }
    }
    Invoke-RestMethod @params -Uri ($url+"quit") -Body '{}' | Out-Null
    if (-not $app.WaitForExit(10000) -or $app.ExitCode -ne 0) { throw "Installer failed to close" }
} finally {
    if (-not $app.HasExited) { Stop-Process -Id $app.Id }
}
