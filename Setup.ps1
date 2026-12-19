# Optional bootstrap for a fresh Windows x64 checkout. Does not initialize any key.
$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
New-Item -ItemType Directory -Force tools,work | Out-Null
function Install-PortableDependency($name,$url,$hash,$inner) {
    if (Test-Path -LiteralPath "tools\$name") { return }
    $temp = New-Item -ItemType Directory -Path ("work\" + [guid]::NewGuid().ToString('N'))
    $archive = Join-Path $temp.FullName 'tool.zip'
    Write-Host "Getting $name"
    curl.exe -q --proto '=https' --proto-redir '=https' -fsSL --retry 2 $url -o $archive
    if ($LASTEXITCODE -ne 0 -or (Get-FileHash -LiteralPath $archive).Hash -ne $hash) {
        throw "Download or hash failure for $name. Check upstream release before updating any pinned digest."
    }
    $extract = New-Item -ItemType Directory -Path (Join-Path $temp.FullName 'files')
    tar.exe -xf $archive -C $extract.FullName
    if ($LASTEXITCODE -ne 0) { throw "Extraction failed for $name" }
    $folder = $extract.FullName
    if ($inner) { $folder = Join-Path $folder $inner }
    Move-Item -LiteralPath $folder -Destination "tools\$name"
    Remove-Item -LiteralPath $archive
}
Install-PortableDependency 'jdk' 'https://corretto.aws/downloads/resources/21.0.13.1.2/amazon-corretto-21.0.13.1.2-windows-x64-jdk.zip' 'E91D8D38FE7AF1E13DDDE5C65D6C0CDD62D68FE091E9003464F5B45C422FB683' 'jdk21.0.13_1'
Install-PortableDependency 'py' 'https://www.python.org/ftp/python/3.13.5/python-3.13.5-embed-amd64.zip' '7D2650FD9D1B9D002D4A315D5F354247FD6A44F30517C7EF577B08F57A0FB6D9' ''
Install-PortableDependency 'android' 'https://dl.google.com/android/repository/build-tools_r35_windows.zip' '5753C679A1B90BCF6FBC9945A2CE39DFB9E74F1DF0831A1E1866AE5B594326F0' 'android-15'
Install-PortableDependency 'platform' 'https://dl.google.com/android/repository/platform-tools-latest-windows.zip' '89D108360A3BF2924D3BEA837239EDACCC22FD6FF5BEFD3787C4348A9FE4F09D' 'platform-tools'
foreach ($file in 'py\python.exe','jdk\bin\java.exe','android\lib\apksigner.jar','android\aapt.exe','android\zipalign.exe','platform\adb.exe') {
    if (!(Test-Path -LiteralPath "tools\$file")) { throw "Incomplete tool directory. Missing $file" }
}
Write-Host 'Tools ready. Run Opera.cmd. Restore an existing identity before updating any copies.'
