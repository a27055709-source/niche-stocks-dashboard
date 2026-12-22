# 陌生股＆冷門股研究儀表板 — 一鍵啟動腳本
$ErrorActionPreference = "Stop"
$ProjectDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $ProjectDir

# 依序尋找本專案 .venv、共用 vcp_dashboard .venv、或系統 Python
$Candidates = @(
    (Join-Path $ProjectDir ".venv\Scripts\python.exe"),
    (Join-Path (Split-Path -Parent $ProjectDir) "vcp_dashboard\.venv\Scripts\python.exe"),
    "python"
)

$PythonExe = $null
foreach ($Candidate in $Candidates) {
    if ($Candidate -eq "python" -or (Test-Path $Candidate)) {
        $PythonExe = $Candidate
        break
    }
}

if (-not $PythonExe) {
    Write-Error "找不到可用的 Python 環境，請先安裝 requirements.txt。"
    exit 1
}

Write-Host "使用環境：$PythonExe" -ForegroundColor Cyan
& $PythonExe -m streamlit run streamlit_app.py --server.port 8502
