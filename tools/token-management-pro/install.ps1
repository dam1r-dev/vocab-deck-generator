# Installs the token-management-pro skill and adds the rule block to ~/.claude/CLAUDE.md.
# ASCII-only on purpose (Windows PowerShell 5.1). Changes only ~/.claude/skills and ~/.claude/CLAUDE.md.
# Existing skill is NOT overwritten. CLAUDE.md is backed up and the block is added once.
$ErrorActionPreference = 'Stop'
$Here   = Split-Path -Parent $MyInvocation.MyCommand.Path
$Skills = Join-Path $HOME '.claude\skills'
$Target = Join-Path $Skills 'token-management-pro'
$Md     = Join-Path $HOME '.claude\CLAUDE.md'
New-Item -ItemType Directory -Force -Path $Skills | Out-Null

if (Test-Path $Target) { Write-Host "[skip] $Target already exists (not overwritten)" }
else { Copy-Item -Recurse (Join-Path $Here 'token-management-pro') $Target; Write-Host "[ok] skill installed" }

$snippet = Get-Content -Raw -Encoding UTF8 (Join-Path $Here 'claude-md-snippet.md')
$current = if (Test-Path $Md) { Get-Content -Raw -Encoding UTF8 $Md } else { '' }
if ($current -match 'token-management-pro:start') { Write-Host "[skip] CLAUDE.md already has the block" }
else {
    if (Test-Path $Md) { Copy-Item $Md "$Md.bak" -Force; Write-Host "[ok] backup: $Md.bak" }
    $new = if ($current) { $current.TrimEnd() + "`r`n`r`n" + $snippet } else { $snippet }
    [System.IO.File]::WriteAllText($Md, $new, (New-Object System.Text.UTF8Encoding($false)))
    Write-Host "[ok] block added to $Md"
}
Write-Host "Next steps (run from the INSTALLED copy):"
Write-Host "  python `"$Target\scripts\pace.py`" init --reset-weekday N --reset-hour H"
Write-Host "  python `"$Target\scripts\pace.py`" install-hooks"
Write-Host "Then restart Claude Code."
