# Runs independently of the frozen application so Windows can release its files.
$ErrorActionPreference = 'Stop'
$taskStage = $PSScriptRoot
$taskLock = $null
$taskBackup = $null
$taskNew = $null
$taskExeMoved = $false
$taskInternalMoved = $false
$taskOriginal = $null
$taskNotice = $null
try {
    $taskUpdate = Get-Content -LiteralPath (Join-Path $taskStage 'update.json') -Raw | ConvertFrom-Json
    $taskOriginal = $taskUpdate.executable
    $taskDir = Split-Path -LiteralPath $taskOriginal
    $taskParent = Get-Process -Id $taskUpdate.pid -ErrorAction SilentlyContinue
    if ($taskParent -and -not $taskParent.WaitForExit(30000)) {
        throw 'Close PDF LoveR and check for updates again.'
    }
    $taskLock = [IO.FileStream]::new((Join-Path $taskDir '.pdf-lover-update.lock'),
        'OpenOrCreate', 'ReadWrite', 'None', 4096, 'DeleteOnClose')
    $taskReady = Join-Path $taskStage 'ready.txt'
    $taskLaunch = $taskOriginal
    if ($taskUpdate.kind -eq 'installer') {
        $taskSetup = Start-Process -FilePath $taskUpdate.payload -ArgumentList @(
            '/VERYSILENT', '/SUPPRESSMSGBOXES', '/NORESTART', '/SP-',
            ('/DIR="' + $taskDir + '"')
        ) -WorkingDirectory $taskStage -PassThru -Wait -WindowStyle Hidden
        if ($taskSetup.ExitCode -ne 0) { throw "Setup exited with code $($taskSetup.ExitCode)." }
        $taskLaunch = Join-Path $taskDir $taskUpdate.new_name
    } else {
        $taskBackup = Join-Path $taskDir ('.pdf-lover-update-' + [guid]::NewGuid().ToString('N'))
        New-Item -ItemType Directory -Path $taskBackup | Out-Null
        $taskReplacement = Join-Path $taskBackup 'replacement.exe'
        $taskInternal = Join-Path $taskDir '_internal'
        $taskSavedInternal = Join-Path $taskBackup 'original-internal'
        $taskSavedExe = Join-Path $taskBackup 'original.exe'
        if ($taskUpdate.kind -eq 'zip') {
            $taskPayloadExe = Join-Path $taskUpdate.payload $taskUpdate.new_name
            $taskReplacementInternal = Join-Path $taskBackup 'replacement-internal'
            Copy-Item -LiteralPath (Join-Path $taskUpdate.payload '_internal') -Destination $taskReplacementInternal -Recurse
        } else {
            $taskPayloadExe = $taskUpdate.payload
        }
        Copy-Item -LiteralPath $taskPayloadExe -Destination $taskReplacement
        # The one-file bootloader can still hold the executable after its UI child exits.
        for ($taskAttempt = 0; ; $taskAttempt++) {
            try {
                [IO.File]::Move($taskOriginal, $taskSavedExe)
                $taskExeMoved = $true
                break
            } catch {
                if ($taskAttempt -ge 60) { throw }
                Start-Sleep -Milliseconds 500
            }
        }
        if ($taskUpdate.kind -eq 'zip') {
            [IO.Directory]::Move($taskInternal, $taskSavedInternal)
            $taskInternalMoved = $true
            [IO.Directory]::Move($taskReplacementInternal, $taskInternal)
        }
        [IO.File]::Move($taskReplacement, $taskOriginal)
    }

    $taskNew = Start-Process -FilePath $taskLaunch -ArgumentList ('--update-ready "' + $taskReady + '"') -WorkingDirectory $taskDir -PassThru
    $taskDeadline = [DateTime]::UtcNow.AddSeconds(120)
    do {
        if ($taskNew.WaitForExit(300)) { throw 'The updated application exited during startup.' }
        if ((Test-Path -LiteralPath $taskReady) -and
            (Get-Content -LiteralPath $taskReady -Raw) -eq $taskUpdate.version) { break }
        if ([DateTime]::UtcNow -ge $taskDeadline) { throw 'The updated application did not finish starting.' }
    } while ($true)
    $taskExeMoved = $false
    $taskInternalMoved = $false
    if ($taskUpdate.kind -eq 'installer' -and $taskOriginal -ne $taskLaunch) {
        Remove-Item -LiteralPath $taskOriginal -Force -ErrorAction SilentlyContinue
    }
} catch {
    $taskNotice = $_.Exception.Message
    if ($taskLock -and $taskUpdate.kind -ne 'installer') {
        try {
            if ($taskNew -and -not $taskNew.HasExited) {
                & (Join-Path $env:SystemRoot 'System32\taskkill.exe') /PID $taskNew.Id /T /F | Out-Null
                if (-not $taskNew.WaitForExit(10000)) { throw 'Could not stop the updated application.' }
            }
            if ($taskExeMoved -and [IO.File]::Exists($taskOriginal)) {
                [IO.File]::Move($taskOriginal, (Join-Path $taskBackup 'failed.exe'))
            }
            if ($taskInternalMoved) {
                if ([IO.Directory]::Exists($taskInternal)) {
                    [IO.Directory]::Move($taskInternal, (Join-Path $taskBackup 'failed-internal'))
                }
                [IO.Directory]::Move($taskSavedInternal, $taskInternal)
                $taskInternalMoved = $false
            }
            if ($taskExeMoved) {
                [IO.File]::Move($taskSavedExe, $taskOriginal)
                $taskExeMoved = $false
            }
            Start-Process -FilePath $taskOriginal -WorkingDirectory $taskDir | Out-Null
            $taskNotice += "`nThe previous version was reopened."
        } catch {
            $taskNotice += "`nRecovery failed: $($_.Exception.Message)`nRecovery files: $taskBackup"
        }
    } elseif ($taskLock -and -not $taskNew -and (Test-Path -LiteralPath $taskOriginal)) {
        Start-Process -FilePath $taskOriginal -WorkingDirectory $taskDir -ErrorAction SilentlyContinue | Out-Null
    }
} finally {
    if ($taskBackup -and -not ($taskExeMoved -or $taskInternalMoved)) {
        # Only this transaction's newly created direct child may be removed.
        $taskBackup = [IO.Path]::GetFullPath($taskBackup)
        if ([IO.Path]::GetDirectoryName($taskBackup) -eq $taskDir -and
            [IO.Path]::GetFileName($taskBackup) -match '^\.pdf-lover-update-[a-f0-9]{32}$') {
            Remove-Item -LiteralPath $taskBackup -Recurse -Force -ErrorAction SilentlyContinue
        }
    }
    if ($taskLock) { $taskLock.Dispose() }
}
if ($taskNotice) {
    Add-Type -AssemblyName System.Windows.Forms
    [System.Windows.Forms.MessageBox]::Show($taskNotice, 'PDF LoveR update', 'OK', 'Error') | Out-Null
}
# Leave the script file itself to the OS if it cannot be removed while running.
Set-Location -LiteralPath ([IO.Path]::GetTempPath())
if ([IO.Path]::GetDirectoryName($taskStage).TrimEnd('\') -eq ([IO.Path]::GetTempPath()).TrimEnd('\') -and
    [IO.Path]::GetFileName($taskStage) -match '^pdf-lover-update-[a-z0-9_]+$') {
    Remove-Item -LiteralPath $taskStage -Recurse -Force -ErrorAction SilentlyContinue
}
