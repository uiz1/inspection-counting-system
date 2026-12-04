# Put converted MobileCount WOOD data on this Windows machine.
# Default destination matches the local path used in this project.
#
#   powershell -ExecutionPolicy Bypass -File reproduction\scripts\install_wood_processed.ps1
#
param(
    [string]$Src = "E:\bishe_light_data\wood\annotated_dataset",
    [string]$Dst = "E:\bishe_light_data\wood\ProcessedData\wood_log_counting"
)

$ErrorActionPreference = "Stop"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RepoRoot = (Resolve-Path (Join-Path $ScriptDir "..\..")).Path
$Converter = Join-Path $ScriptDir "yolo_boxes_to_density.py"

function Get-Python {
    foreach ($cmd in @("py", "python", "python3")) {
        try {
            if ($cmd -eq "py") {
                $v = & py -3 -c "import sys; print(sys.executable)" 2>$null
            } else {
                $v = & $cmd -c "import sys; print(sys.executable)" 2>$null
            }
            if ($LASTEXITCODE -eq 0 -and $v) { return $v.Trim() }
        } catch { }
    }
    throw "未找到 Python。请先安装 Python 3，并勾选 Add python.exe to PATH。"
}

if (-not (Test-Path $Src)) {
    throw "找不到原始数据集: $Src`n请确认 annotated_dataset 已解压到该目录。"
}
if (-not (Test-Path (Join-Path $Src "images"))) {
    throw "$Src 下没有 images\ 文件夹。--src 应指向 annotated_dataset。"
}
if (-not (Test-Path $Converter)) {
    throw "找不到转换脚本: $Converter`n请先 git pull 本仓库 cursor/yolo-boxes-to-density-39c1。"
}

$Python = Get-Python
Write-Host "Python: $Python"
Write-Host "Src:    $Src"
Write-Host "Dst:    $Dst"

& $Python -m pip install -q numpy pandas pillow
if ($LASTEXITCODE -ne 0) { throw "pip install numpy pandas pillow 失败" }

New-Item -ItemType Directory -Force -Path $Dst | Out-Null
& $Python $Converter --src $Src --dst $Dst --max-side 1024
if ($LASTEXITCODE -ne 0) { throw "转换失败" }

Write-Host ""
Write-Host "完成。训练数据在:"
Write-Host "  $Dst"
Write-Host "  train\img  val\img  test\img"
Write-Host "不要把该目录提交到 Git。"
