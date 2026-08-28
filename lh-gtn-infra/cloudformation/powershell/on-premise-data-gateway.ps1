

$dsnConnectionName = "gtn-db"

$dbHost = "lfs-example.us-east-1.rds.amazonaws.com"
$dbName = "lfs_gtn_db"

$postgresDriverUrl = "https://ftp.postgresql.org/pub/odbc/versions/msi/psqlodbc_15_00_0000-x64.zip"

$npgsqlFilename = "Npgsql-4.0.10.msi"
$npgsqlDriverUrl = "https://github.com/npgsql/npgsql/releases/download/v4.0.10/$npgsqlFilename"

$onPremiseDataGatewayFilename = "GatewayInstall.exe"
$onPremiseDataGatewayUrl = "https://go.microsoft.com/fwlink/?LinkId=2116849&clcid=0x409"

$dBeaverFilename = "dbeaver-ce-latest-x86_64-setup.exe"
$dBeaverUrl = "https://dbeaver.io/files/dbeaver-ce-latest-x86_64-setup.exe"

## Install Postgres Drivers
Write-Host "Installing PostgreSQL ODBC drivers..." -ForegroundColor Cyan

Write-Host "Downloading..."
$zipPath = "$($env:USERPROFILE)\psqlodbc_15_00_0000-x64.zip"
$zipOut = "$($env:USERPROFILE)\psqlodbc"
(New-Object Net.WebClient).DownloadFile("$postgresDriverUrl", $zipPath)

Write-Host "Unpacking..."
Expand-Archive $zipPath -DestinationPath $zipOut
del $zipPath

Write-Host "Installing..."
$msiPath = "$zipOut\psqlodbc_x64.msi"
cmd /c start /wait msiexec /i $msiPath /q

Remove-Item $zipOut -Recurse -Force
Write-Host "PostgreSQL ODBC drivers installed" -ForegroundColor Green



## Install System DSN
Write-Host "Installing ODBC System DSN..." -ForegroundColor Cyan
#Add-OdbcDsn -Name "$dsnConnectionName" -DriverName "PostgreSQL ANSI" -DsnType "System" -Platform "64-bit" -SetPropertyValue @("Server=$dbHost", "Database=$dbName")
Write-Host "ODBC System DSN installed" -ForegroundColor Green



## Install Npgsql
Write-Host "Installing Npgsql driver..." -ForegroundColor Cyan
Write-Host "Downloading..."
$msiPath = "$($env:USERPROFILE)\$npgsqlFilename"
(New-Object Net.WebClient).DownloadFile("$postgresDriverUrl", $msiPath)

Write-Host "Installing..."
cmd /c start /wait msiexec /i $msiPath /q

Write-Host "Npgsql driver installed" -ForegroundColor Green



## Install Microsoft On-Premise Data Gateway
##
## Manage the gateway data connections at:
## https://app.powerbi.com/groups/me/gateways
##
Write-Host "Installing Microsoft On-Premise Data Gateway..." -ForegroundColor Cyan

Write-Host "Downloading..."
$exePath = "$($env:USERPROFILE)\$onPremiseDataGatewayFilename"
(New-Object Net.WebClient).DownloadFile("$onPremiseDataGatewayUrl", $exePath)

Write-Host "Launching installer..."
Start-Process -FilePath $exePath

Write-Host "Setup complete" -ForegroundColor Green



# Install DBeaver
Write-Host "Installing DBeaver..." -ForegroundColor Cyan

Write-Host "Downloading..."
$exePath = "$($env:USERPROFILE)\$dBeaverFilename"
(New-Object Net.WebClient).DownloadFile("$dBeaverUrl", $exePath)

Write-Host "Launching installer..."
Start-Process -FilePath $exePath
