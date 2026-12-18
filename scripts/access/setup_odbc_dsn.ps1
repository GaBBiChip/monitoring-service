# ============================================================
# Регистрация пользовательского ODBC-драйвера psqlODBC и DSN
# для текущего пользователя Windows (без прав администратора).
# Драйвер предварительно распаковывается из psqlodbc_x64.msi:
#   msiexec /a psqlodbc_x64.msi /qn TARGETDIR=C:\pg\odbc\extracted
# ============================================================
param(
    [string]$BinDir = "C:\pg\odbc\extracted\PFiles64\psqlODBC\1800\bin",
    [string]$Dsn = "f1_analyst_dsn",
    [string]$Server = "localhost",
    [int]$Port = 5432,
    [string]$Database = "f1_db",
    [string]$Uid = "f1_analyst",
    [string]$Pwd = "F1_analyst_2026!"
)
$ErrorActionPreference = "Stop"
$drvW = Join-Path $BinDir "podbc35w.dll"
$drvA = Join-Path $BinDir "podbc30a.dll"
if (-not (Test-Path $drvW)) { throw "Не найден драйвер $drvW" }

# Драйвер в профиле пользователя
New-Item -Path "HKCU:\SOFTWARE\ODBC\ODBCINST.INI\ODBC Drivers" -Force | Out-Null
New-Item -Path "HKCU:\SOFTWARE\ODBC\ODBCINST.INI\PostgreSQL Unicode(x64)" -Force | Out-Null
New-Item -Path "HKCU:\SOFTWARE\ODBC\ODBCINST.INI\PostgreSQL ANSI(x64)" -Force | Out-Null
Set-ItemProperty "HKCU:\SOFTWARE\ODBC\ODBCINST.INI\ODBC Drivers" -Name "PostgreSQL Unicode(x64)" -Value "Installed"
Set-ItemProperty "HKCU:\SOFTWARE\ODBC\ODBCINST.INI\ODBC Drivers" -Name "PostgreSQL ANSI(x64)" -Value "Installed"
Set-ItemProperty "HKCU:\SOFTWARE\ODBC\ODBCINST.INI\PostgreSQL Unicode(x64)" -Name "Driver" -Value $drvW
Set-ItemProperty "HKCU:\SOFTWARE\ODBC\ODBCINST.INI\PostgreSQL Unicode(x64)" -Name "Setup" -Value $drvW
Set-ItemProperty "HKCU:\SOFTWARE\ODBC\ODBCINST.INI\PostgreSQL Unicode(x64)" -Name "UsageCount" -Value 1 -Type DWord
Set-ItemProperty "HKCU:\SOFTWARE\ODBC\ODBCINST.INI\PostgreSQL ANSI(x64)" -Name "Driver" -Value $drvA
Set-ItemProperty "HKCU:\SOFTWARE\ODBC\ODBCINST.INI\PostgreSQL ANSI(x64)" -Name "Setup" -Value $drvA
Set-ItemProperty "HKCU:\SOFTWARE\ODBC\ODBCINST.INI\PostgreSQL ANSI(x64)" -Name "UsageCount" -Value 1 -Type DWord

# Пользовательский DSN
New-Item -Path "HKCU:\SOFTWARE\ODBC\ODBC.INI\ODBC Data Sources" -Force | Out-Null
Set-ItemProperty "HKCU:\SOFTWARE\ODBC\ODBC.INI\ODBC Data Sources" -Name $Dsn -Value "PostgreSQL Unicode(x64)"
$dsnKey = "HKCU:\SOFTWARE\ODBC\ODBC.INI\$Dsn"
New-Item -Path $dsnKey -Force | Out-Null
Set-ItemProperty $dsnKey -Name "Driver" -Value $drvW
Set-ItemProperty $dsnKey -Name "Servername" -Value $Server
Set-ItemProperty $dsnKey -Name "Port" -Value "$Port"
Set-ItemProperty $dsnKey -Name "Database" -Value $Database
Set-ItemProperty $dsnKey -Name "Username" -Value $Uid
Set-ItemProperty $dsnKey -Name "Password" -Value $Pwd
Set-ItemProperty $dsnKey -Name "SSLmode" -Value "require"
Set-ItemProperty $dsnKey -Name "ReadOnly" -Value "1"
Write-Output "ODBC DSN '$Dsn' зарегистрирован для пользователя $env:USERNAME"
