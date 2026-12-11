Set-Location "$PSScriptRoot\frontend"
if (Test-Path ".next\BUILD_ID") {
    Remove-Item -Recurse -Force ".next"
}
npm run dev
