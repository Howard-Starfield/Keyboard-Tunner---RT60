# Run only against the unsigned output we just built from the checked-out source.
$ErrorActionPreference = 'Stop'
$exe = Get-Item -LiteralPath (Join-Path $PSScriptRoot '..\dist\RT60 Tuner 2.2.exe')
$expected = @{
    ProductName = 'RT60 Tuner'
    CompanyName = 'Howard-Starfield'
    ProductVersion = '2.2.0.0'
    FileVersion = '2.2.0.0'
    OriginalFilename = 'RT60-Tuner-2.2-Windows-x64.exe'
    FileDescription = 'RT60 Tuner for the Lenovo GK10 RT60 keyboard'
    InternalName = 'RT60Tuner'
    LegalCopyright = 'Copyright (c) 2026 Howard-Starfield'
}
$info = $exe.VersionInfo
foreach ($field in $expected.Keys) {
    if ($info.$field -cne $expected[$field]) { throw "Unexpected $field in Windows version resource" }
}
if ("$($info.FileMajorPart).$($info.FileMinorPart).$($info.FileBuildPart).$($info.FilePrivatePart)" -ne $expected.FileVersion -or
    "$($info.ProductMajorPart).$($info.ProductMinorPart).$($info.ProductBuildPart).$($info.ProductPrivatePart)" -ne $expected.ProductVersion) {
    throw 'Numeric and text versions disagree'
}
if ($env:GITHUB_REF_TYPE -eq 'tag' -and $env:GITHUB_REF_NAME -cne "v$(([version]$info.ProductVersion).ToString(3))") {
    throw 'The release tag must match the executable version'
}
if ((Get-AuthenticodeSignature -LiteralPath $exe.FullName).Status -ne 'NotSigned') {
    throw 'Unexpected signature on the pre-signing build'
}
$stage = Join-Path $exe.DirectoryName $info.OriginalFilename
Copy-Item -LiteralPath $exe.FullName -Destination $stage -Force
$test = Start-Process -FilePath $stage -ArgumentList '--self-test' -PassThru -WindowStyle Hidden
if (-not $test.WaitForExit(120000)) { throw 'Packaged self-test exceeded 120 seconds' }
if ($test.ExitCode -ne 0) { throw "Packaged self-test failed with status $($test.ExitCode)" }
$hash = (Get-FileHash -LiteralPath $stage -Algorithm SHA256).Hash.ToLowerInvariant()
"$hash  $($info.OriginalFilename)" | Set-Content -LiteralPath (Join-Path $exe.DirectoryName 'SHA256SUMS.txt') -Encoding ascii
Write-Output "$($info.ProductName) $($info.ProductVersion) verified. Unsigned SHA-256 $hash"
