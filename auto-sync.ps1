param(
    [string]$RepoPath = $PSScriptRoot,
    [string]$Branch = "main",
    [string]$Remote = "origin"
)

$ErrorActionPreference = "Stop"

if (-not $RepoPath) {
    $RepoPath = "e:\PM2.5-Estimator"
}

$GitDir = Join-Path $RepoPath ".git"
$LogFile = Join-Path $GitDir "auto-sync.log"
$LockFile = Join-Path $GitDir "auto-sync.lock"
$MaxLogBytes = 1MB

function Invoke-Git {
    param([string[]]$Arguments)
    $prevPref = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    try {
        $out = @(& git @Arguments 2>&1 | ForEach-Object { "$_" })
        $code = $LASTEXITCODE
    } finally {
        $ErrorActionPreference = $prevPref
    }
    return [PSCustomObject]@{
        ExitCode = $code
        Output   = $out
    }
}

function Write-SyncLog {
    param([string]$Message)
    $timestamp = Get-Date -Format "yyyy-MM-dd HH:mm:ss"
    $line = "[$timestamp] $Message"
    try {
        if ((Test-Path $LogFile) -and ((Get-Item $LogFile).Length -gt $MaxLogBytes)) {
            $tail = Get-Content $LogFile -Tail 200
            $tail | Set-Content $LogFile -Encoding UTF8
        }
        Add-Content -Path $LogFile -Value $line -Encoding UTF8
    } catch {
        # Ignore logging errors so sync is not blocked
    }
}

# Validate repo directory
if (-not (Test-Path $GitDir)) {
    exit 0
}

# Prevent overlapping runs using a lock file (stale after 10 minutes)
if (Test-Path $LockFile) {
    $lockAge = (Get-Date) - (Get-Item $LockFile).LastWriteTime
    if ($lockAge.TotalMinutes -lt 10) {
        Write-SyncLog "SKIP: Another auto-sync instance is running."
        exit 0
    } else {
        Remove-Item $LockFile -Force -ErrorAction SilentlyContinue
    }
}

$lockStream = $null
try {
    Set-Content -Path $LockFile -Value $PID -Encoding ASCII
    $env:GIT_TERMINAL_PROMPT = "0"
    $env:AUTO_SYNC_RUNNING = "1"

    Push-Location $RepoPath
    try {
        # Skip if a merge, rebase, or cherry-pick is in progress
        $rebaseMerge = Test-Path (Join-Path $GitDir "rebase-merge")
        $rebaseApply = Test-Path (Join-Path $GitDir "rebase-apply")
        $mergeHead = Test-Path (Join-Path $GitDir "MERGE_HEAD")
        $cherryPickHead = Test-Path (Join-Path $GitDir "CHERRY_PICK_HEAD")
        if ($rebaseMerge -or $rebaseApply -or $mergeHead -or $cherryPickHead) {
            Write-SyncLog "SKIP: Git operation (merge/rebase/cherry-pick) is in progress."
            exit 0
        }

        # Ensure we are on the expected branch
        $branchRes = Invoke-Git @("rev-parse", "--abbrev-ref", "HEAD")
        $currentBranch = ($branchRes.Output | Select-Object -First 1).Trim()
        if ($branchRes.ExitCode -ne 0 -or $currentBranch -ne $Branch) {
            Write-SyncLog "SKIP: Current branch is '$currentBranch' (expected '$Branch')."
            exit 0
        }

        # 1. Stage and commit any local changes
        $statusRes = Invoke-Git @("status", "--porcelain")
        if ($statusRes.ExitCode -ne 0) {
            throw "git status failed: $($statusRes.Output -join '; ')"
        }

        if ($statusRes.Output.Count -gt 0) {
            $addRes = Invoke-Git @("add", "-A")
            if ($addRes.ExitCode -ne 0) {
                throw "git add failed: $($addRes.Output -join '; ')"
            }

            $stagedRes = Invoke-Git @("diff", "--cached", "--name-only")
            $stagedFiles = @($stagedRes.Output | Where-Object { $_ -ne "" })
            $stagedCount = $stagedFiles.Count
            if ($stagedCount -gt 0) {
                $changedNames = @($stagedFiles | Select-Object -First 3)
                $summary = ($changedNames -join ", ")
                if ($stagedCount -gt 3) {
                    $summary = "$summary (+$($stagedCount - 3) more)"
                }
                $commitMsg = "Auto-sync: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss') - $summary"
                $commitRes = Invoke-Git @("commit", "-m", $commitMsg)
                if ($commitRes.ExitCode -ne 0) {
                    throw "git commit failed: $($commitRes.Output -join '; ')"
                }
                Write-SyncLog "COMMIT: $commitMsg"
            }
        }

        # 2. Fetch and rebase remote changes
        $fetchRes = Invoke-Git @("fetch", $Remote, $Branch)
        if ($fetchRes.ExitCode -ne 0) {
            Write-SyncLog "WARN: git fetch failed (offline or network issue): $($fetchRes.Output -join '; ')"
            exit 1
        }

        $countRes = Invoke-Git @("rev-list", "--left-right", "--count", "HEAD...$Remote/$Branch")
        if ($countRes.ExitCode -ne 0) {
            throw "git rev-list failed: $($countRes.Output -join '; ')"
        }
        $parts = ($countRes.Output | Select-Object -First 1).Trim() -split '\s+'
        $ahead = [int]$parts[0]
        $behind = [int]$parts[1]

        if ($behind -gt 0) {
            $pullRes = Invoke-Git @("pull", "--rebase", $Remote, $Branch)
            if ($pullRes.ExitCode -ne 0) {
                Invoke-Git @("rebase", "--abort") | Out-Null
                throw "git pull --rebase failed (aborted cleanly): $($pullRes.Output -join '; ')"
            }
            Write-SyncLog "PULL: Rebased onto $Remote/$Branch ($behind commit(s) pulled)."
            # Recalculate ahead count after rebase
            $countRes = Invoke-Git @("rev-list", "--left-right", "--count", "HEAD...$Remote/$Branch")
            $ahead = [int]((($countRes.Output | Select-Object -First 1).Trim() -split '\s+')[0])
        }

        # 3. Push local commits to GitHub
        if ($ahead -gt 0) {
            $pushRes = Invoke-Git @("push", $Remote, $Branch)
            if ($pushRes.ExitCode -ne 0) {
                throw "git push failed: $($pushRes.Output -join '; ')"
            }
            Write-SyncLog "PUSH: Pushed $ahead commit(s) to $Remote/$Branch."
        }
    } finally {
        Pop-Location
    }
} catch {
    Write-SyncLog "ERROR: $($_.Exception.Message)"
    exit 1
} finally {
    Remove-Item $LockFile -Force -ErrorAction SilentlyContinue
}
