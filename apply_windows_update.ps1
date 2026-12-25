$ErrorActionPreference = 'Stop'
$target = $env:KABEE_UPDATE_TARGET
$staged = $env:KABEE_UPDATE_STAGED
$expectedHash = $env:KABEE_UPDATE_SHA256
$appId = [int]$env:KABEE_UPDATE_PID
$log = [IO.Path]::ChangeExtension($staged, '.log')
$new = "$target.$([Guid]::NewGuid().ToString('N')).new"
$backup = "$new.bak"
$replaced = $false

try {
    $app = $null
    try {
        $app = [Diagnostics.Process]::GetProcessById($appId)
    } catch [ArgumentException] {
        # The app may have exited before the updater started.
    }
    if ($app -and !$app.WaitForExit(60000)) {
        throw 'KaBee did not close in time.'
    }

    [IO.File]::Copy($staged, $new)
    $stream = [IO.File]::OpenRead($new)
    $sha256 = [Security.Cryptography.SHA256]::Create()
    try {
        $actualHash = [BitConverter]::ToString($sha256.ComputeHash($stream)).Replace('-', '')
    } finally {
        $sha256.Dispose()
        $stream.Dispose()
    }
    if ($actualHash -ne $expectedHash) {
        throw 'The update file did not pass its SHA-256 check.'
    }

    # The PyInstaller parent process may still hold the old EXE briefly.
    $deadline = [DateTime]::UtcNow.AddSeconds(20)
    while (!$replaced) {
        try {
            [IO.File]::Replace($new, $target, $backup)
            $replaced = $true
        } catch [IO.IOException] {
            if ([DateTime]::UtcNow -ge $deadline) { throw }
            Start-Sleep -Milliseconds 250
        }
    }

    $start = [Diagnostics.ProcessStartInfo]::new($target)
    $start.WorkingDirectory = [IO.Path]::GetDirectoryName($target)
    $start.UseShellExecute = $false
    $start.EnvironmentVariables['PYINSTALLER_RESET_ENVIRONMENT'] = '1'
    foreach ($name in 'KABEE_UPDATE_TARGET', 'KABEE_UPDATE_STAGED', 'KABEE_UPDATE_SHA256', 'KABEE_UPDATE_PID') {
        $start.EnvironmentVariables.Remove($name)
    }
    $process = [Diagnostics.Process]::Start($start)
    $process.Dispose()
} catch {
    $failure = $_
    if ($replaced) {
        try {
            [IO.File]::Replace($backup, $target, $new)
        } catch {
            $failure = "$failure`nRollback failed: $_`nBackup: $backup"
        }
    }
    Set-Content -LiteralPath $log -Value $failure -Encoding UTF8
    exit 1
} finally {
    Remove-Item -LiteralPath $new -ErrorAction SilentlyContinue
}

Remove-Item -LiteralPath $backup, $staged -ErrorAction SilentlyContinue
