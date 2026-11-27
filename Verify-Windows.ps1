$ErrorActionPreference = 'Stop'
Push-Location $PSScriptRoot
try {
    py -3 -I .\Benchslip.pyz plan .\fixtures\python
    if ($LASTEXITCODE -ne 0) { throw 'Plan failed' }
    py -3 -I .\Benchslip.pyz scan .\fixtures\python
    if ($LASTEXITCODE -ne 0) { throw 'Expected eligible quick check' }
    py -3 -I .\Benchslip.pyz scan .\fixtures\python --profile release
    if ($LASTEXITCODE -ne 2) { throw 'Expected incomplete release' }
    py -3 -m unittest discover -s tests -v
    if ($LASTEXITCODE -ne 0) { throw 'Regression failure' }
    Write-Output 'CLI smoke completed. Check optional skips above. Launch the GUI separately for a visual check.'
} finally {
    Pop-Location
}
