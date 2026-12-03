# Copyright (c) 2026 Sofia Kholina — https://github.com/sofiakholina
# SPDX-License-Identifier: GPL-3.0-only
# Finds ComfyUI (Comfy Desktop / Portable / Easy-Install / any path) and runs tools\st_setup.py with its Python.
# Usage: st_find.ps1 <install|uninstall|check> [--comfy <path>] [--pick N] [other st_setup.py flags]
$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$env:PYTHONIOENCODING = "utf-8"
$env:PYTHONUTF8 = "1"
$tools = $PSScriptRoot
$root = Split-Path $tools -Parent
# same check as st_setup.py (Get-UICulture is unreliable after chcp 65001)
try {
    $k = Add-Type -MemberDefinition '[DllImport("kernel32.dll")] public static extern ushort GetUserDefaultUILanguage();' -Name UiLang -Namespace SofiaKholina -PassThru
    $ru = ($k::GetUserDefaultUILanguage() -band 0x3FF) -in @(0x19, 0x22, 0x23, 0x3F)
} catch { $ru = [System.Globalization.CultureInfo]::InstalledUICulture.TwoLetterISOLanguageName -in @("ru", "uk", "be", "kk") }
function Say($r, $e, $c) { $m = if ($ru) { $r } else { $e }; if ($c) { Write-Host $m -ForegroundColor $c } else { Write-Host $m } }

$cmd = "install"; $comfyArg = $null; $pick = 0; $rest = @()
for ($i = 0; $i -lt $args.Count; $i++) {
    $a = [string]$args[$i]
    if ($i -eq 0 -and $a -in @("install", "uninstall", "check")) { $cmd = $a; continue }
    if ($a -eq "--comfy") { $comfyArg = $args[++$i]; continue }
    if ($a -eq "--pick") { $pick = [int]$args[++$i]; continue }
    $rest += $a
}


Write-Host "Copyright (c) 2026 Sofia Kholina — https://github.com/sofiakholina"

$tokenType = Add-Type -Name InstallerToken -Namespace SofiaKholina -PassThru -MemberDefinition @'
    private const int TokenElevation = 20;

    [DllImport("advapi32.dll", SetLastError = true)]
    private static extern bool GetTokenInformation(IntPtr token, int informationClass,
        out int elevation, int size, out int returnedSize);

    public static bool IsElevated(IntPtr token) {
        int elevation, returnedSize;
        if (!GetTokenInformation(token, TokenElevation, out elevation, sizeof(int), out returnedSize))
            throw new System.ComponentModel.Win32Exception(Marshal.GetLastWin32Error());
        return elevation != 0;
    }
'@
$identity = [System.Security.Principal.WindowsIdentity]::GetCurrent()
try { $elevated = $tokenType::IsElevated($identity.Token) } finally { $identity.Dispose() }

$interactive = -not ($rest -contains "--yes")
$langPath = Join-Path $env:LOCALAPPDATA "SofiaKholina\3D-Texturing\language.txt"
$lang = $null
for ($i = 0; $i -lt ($rest.Count - 1); $i++) {
    if ($rest[$i] -eq "--lang" -and $rest[$i+1] -in @("ru", "en")) { $lang = $rest[$i+1] }
}
if (-not $lang) {
    $lang = Get-Content -LiteralPath $langPath -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($lang -notin @("ru", "en")) {
        $lang = if ($ru) { "ru" } else { "en" }
        if ($interactive -and -not $elevated) {
            $answer = Read-Host "1) Русский  2) English  [$(if ($ru) { 1 } else { 2 })]"
            if ($answer -eq "1") { $lang = "ru" }
            if ($answer -eq "2") { $lang = "en" }
        }
    }
    $rest += @("--lang", $lang)
}
$ru = $lang -eq "ru"
if ($elevated) {
    Say "Установщик запущен от имени администратора. Это может привести к проблемам с доступом к установленным файлам.`n`nЗакройте это окно и запустите BAT-файл обычным двойным щелчком." `
        "The installer is running as administrator. This may cause problems accessing installed files.`n`nClose this window and run the BAT file by double-clicking it normally." Yellow
    exit 2
}
if ($interactive) {
    try {
        [void](New-Item -ItemType Directory -Force -Path (Split-Path $langPath -Parent))
        Set-Content -LiteralPath $langPath -Encoding ascii -Value $lang
    } catch { Say "[Внимание] Не удалось сохранить язык." "[Action] Could not save the language." Yellow }
}

function Stop-Discovery {
    if ($cmd -ne "uninstall") {
        $report = Join-Path $root "diagnostic_report.txt"
        try {
            Set-Content -LiteralPath $report -Encoding UTF8 -Value "Mode: $cmd" , "Installer: 3D-Texturing" , "OS: $([Environment]::OSVersion.VersionString)" , "E01: ComfyUI or its Python could not be selected."
        } catch {
            $reportDir = Join-Path ([IO.Path]::GetTempPath()) ("3D-Texturing-" + [Guid]::NewGuid())
            [void](New-Item -ItemType Directory -Path $reportDir)
            $report = Join-Path $reportDir "diagnostic_report.txt"
            Set-Content -LiteralPath $report -Encoding UTF8 -Value "Mode: $cmd" , "Installer: 3D-Texturing" , "OS: $([Environment]::OSVersion.VersionString)" , "E01: ComfyUI or its Python could not be selected."
        }
        Say "Отправьте мне в Telegram файл diagnostic_report.txt: https://t.me/sofiakholina" "Send me the file diagnostic_report.txt on Telegram: https://t.me/sofiakholina" Yellow
        if ($interactive) {
            Say "Папка с файлом откроется автоматически." "The folder containing the file will open automatically." Yellow
            Start-Process explorer.exe -ArgumentList ('/select,"' + $report + '"')
        }
        Say "Путь к файлу: $report" "File path: $report" Yellow
    }
    exit 2
}

if ($interactive -and -not $comfyArg) {
    $startRu = "Откройте ComfyUI, для которого вы устанавливаете workflow."
    $startEn = "Open the ComfyUI installation you want to add the workflow to."
    if ($cmd -eq "check") {
        $startRu = "Откройте ComfyUI, который хотите проверить."
        $startEn = "Open the ComfyUI installation you want to check."
    } elseif ($cmd -eq "uninstall") {
        $startRu = "Откройте ComfyUI, из которого хотите удалить компоненты проекта."
        $startEn = "Open the ComfyUI installation you want to remove the project components from."
    }
    Say "$startRu Дождитесь его полной загрузки и нажмите здесь Enter.`nЕсли ComfyUI не открывается, нажмите Enter для поиска." "$startEn Wait for it to finish loading, then press Enter here.`nIf ComfyUI does not open, press Enter to search." Cyan
    [void](Read-Host)
}

$found = New-Object System.Collections.ArrayList
function Add-Found($kind, $comfy, $base, $python, $yaml, $label) {
    if (-not (Test-Path -LiteralPath (Join-Path $comfy "main.py") -PathType Leaf) -or
        -not (Test-Path -LiteralPath (Join-Path $comfy "folder_paths.py") -PathType Leaf)) { return }
    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) { return }
    foreach ($f in $found) { if ($f.Python -eq $python -and $f.Base -eq $base) { return } }
    [void]$found.Add([pscustomobject]@{ Kind = $kind; Comfy = $comfy; Base = $base; Python = $python; Yaml = $yaml; Label = $label })
}

function Parent-Of($p) { if (-not $p) { return $null }; $x = Split-Path $p -Parent; if ($x) { return $x } else { return $null } }

function Probe-Folder($p) {
    try { Probe-FolderInner $p } catch { }
}

function Probe-FolderInner($p) {
    if (-not $p -or -not (Test-Path -LiteralPath $p)) { return }
    $p = (Resolve-Path -LiteralPath $p).Path
    # Portable / Easy-Install: <dir>\python_embeded + <dir>\ComfyUI
    foreach ($d in @($p, (Join-Path $p "ComfyUI_windows_portable"), (Parent-Of $p))) {
        if (-not $d) { continue }
        $py = Join-Path $d "python_embeded\python.exe"
        if (Test-Path -LiteralPath $py) { Add-Found "portable" (Join-Path $d "ComfyUI") (Join-Path $d "ComfyUI") $py $null $d }
    }
    # venv next to ComfyUI (Comfy Desktop install folder, manual installs)
    foreach ($c in @($p, (Join-Path $p "ComfyUI"))) {
        foreach ($v in @(".venv", "venv")) {
            foreach ($vd in @((Join-Path $c $v), $(if (Parent-Of $c) { Join-Path (Parent-Of $c) $v }))) {
                if (-not $vd) { continue }
                $py = Join-Path $vd "Scripts\python.exe"
                if (Test-Path -LiteralPath $py) { Add-Found "venv" $c $c $py $null $c }
            }
        }
    }
}

if ($comfyArg) {
    Probe-Folder $comfyArg
} else {
    # 1) Comfy Desktop (new launcher)
    $cd = Join-Path $env:APPDATA "Comfy Desktop"
    $inst = Join-Path $cd "installations.json"
    if (Test-Path -LiteralPath $inst) {
        try {
            $list = Get-Content -LiteralPath $inst -Raw -Encoding UTF8 | ConvertFrom-Json
            foreach ($x in @($list)) {
                if ($x.status -and $x.status -ne "installed") { continue }
                $c = Join-Path $x.installPath "ComfyUI"
                $y = Join-Path $cd ("instance-model-paths\" + $x.id + ".yaml")
                if (-not (Test-Path -LiteralPath $y)) { $y = $null }
                Add-Found "comfy-desktop" $c $c (Join-Path $c ".venv\Scripts\python.exe") $y ("Comfy Desktop: " + $x.name)
            }
        } catch { }
    }
    # 2) ComfyUI Desktop (older official app) - not tested
    $old = Join-Path $env:APPDATA "ComfyUI\config.json"
    if (Test-Path -LiteralPath $old) {
        try {
            $cfg = Get-Content -LiteralPath $old -Raw -Encoding UTF8 | ConvertFrom-Json
            $b = $cfg.basePath
            $res = Get-ChildItem -Path (Join-Path $env:LOCALAPPDATA "Programs") -Directory -ErrorAction SilentlyContinue |
                ForEach-Object { Join-Path $_.FullName "resources\ComfyUI" } | Where-Object { Test-Path -LiteralPath (Join-Path $_ "main.py") }
            $y = Join-Path $env:APPDATA "ComfyUI\extra_models_config.yaml"
            if (-not (Test-Path -LiteralPath $y)) { $y = $null }
            if ($b) { foreach ($legacyRoot in @($res)) { if ($legacyRoot) { Add-Found "desktop-legacy" $legacyRoot $b (Join-Path $b ".venv\Scripts\python.exe") $y "ComfyUI Desktop" } } }
        } catch { }
    }
    # 3) Portable / Easy-Install / venv around this folder
    $d = $root
    for ($k = 0; $k -lt 4 -and $d -and (Parent-Of $d); $k++) {
        Probe-Folder $d
        Get-ChildItem -LiteralPath $d -Directory -ErrorAction SilentlyContinue | ForEach-Object { Probe-Folder $_.FullName }
        $d = Parent-Of $d
    }
}


# Prefer the launch path when it agrees with the process executable.
# Python checks the working directory, interpreter and listener ownership again.
if (-not $comfyArg -and -not $pick) {
    $running = @()
    try {
        $procs = @(Get-CimInstance Win32_Process -Filter "Name = 'python.exe' OR Name = 'pythonw.exe'")
        foreach ($proc in $procs) {
            if ($proc.CommandLine -notmatch '(?i)(?:"([^"]*\\main\.py)"|(?:^|\s)([^\s"]*main\.py)(?=\s|$))') { continue }
            $scriptPath = if ($Matches[1]) { $Matches[1] } else { $Matches[2] }
            $exe = $proc.ExecutablePath
            if (-not $exe) { continue }
            $parent = $procs | Where-Object { $_.ProcessId -eq $proc.ParentProcessId -and $_.CommandLine -eq $proc.CommandLine } | Select-Object -First 1
            if ($parent -and $parent.ExecutablePath) { $exe = $parent.ExecutablePath }
            if ([IO.Path]::IsPathRooted($scriptPath)) {
                $comfy = Split-Path $scriptPath -Parent
                $kind = if ((Split-Path (Split-Path $exe -Parent) -Leaf) -eq "python_embeded") { "portable" } else { "venv" }
                Add-Found $kind $comfy $comfy $exe $null $comfy
                $running += @($found | Where-Object { $_.Python -eq $exe -and $_.Comfy -eq $comfy })
            } else {
                if ((Split-Path (Split-Path $exe -Parent) -Leaf) -eq "python_embeded") {
                    Probe-Folder (Split-Path (Split-Path $exe -Parent) -Parent)
                }
                $running += @($found | Where-Object { $_.Python -eq $exe })
            }
        }
    } catch { }
    $running = @($running | Sort-Object -Property Comfy, Python -Unique)
    if ($running.Count -eq 1) {
        $found = [System.Collections.ArrayList]::new()
        [void]$found.Add($running[0])
        $fromProcess = $true
    }
}
while ($found.Count -eq 0) {
    if ($rest -contains "--yes") { Say "ComfyUI не найден. Установите Comfy Desktop (https://www.comfy.org/download) или укажите путь: --comfy <папка>" "ComfyUI not found. Install Comfy Desktop (https://www.comfy.org/download) or pass --comfy <folder>"; Stop-Discovery }
    Say "Не удалось автоматически найти ComfyUI." "Could not find ComfyUI automatically."
    if ($cmd -ne "uninstall") {
        Say "`nЕсли ComfyUI ещё не установлен:`n1. Скачайте Comfy Desktop: https://www.comfy.org/download`n2. Установите его с поддержкой NVIDIA, если у вас подходящая видеокарта.`n3. Откройте ComfyUI и снова запустите Install.bat." "`nIf ComfyUI is not installed yet:`n1. Download Comfy Desktop: https://www.comfy.org/download`n2. Install it with NVIDIA support if you have a supported graphics card.`n3. Open ComfyUI and run Install.bat again."
    }
    Say "`nЕсли ComfyUI уже установлен, откройте его папку в Проводнике, скопируйте путь из адресной строки и вставьте сюда. Укажите папку (где находится файл main.py или папка python_embeded) и нажмите Enter.`nЧтобы выйти, нажмите Enter без пути:" "`nIf ComfyUI is already installed, open its folder in File Explorer, copy the address from the address bar and paste it here. Specify the folder (with main.py or the python_embeded folder) and press Enter.`nTo exit, press Enter without a path:"
    $p = (Read-Host).Trim().Trim('"')
    if (-not $p) { Stop-Discovery }
    Probe-Folder $p
    if ($found.Count -eq 0) { Say "В этой папке не найдена установка ComfyUI с Python. Проверьте путь." "No ComfyUI installation with Python was found in this folder. Check the path." }
}

function Ask-OtherPath {
    # returns a ComfyUI found at a path the user pastes, or $null on empty input
    while ($true) {
        Say "Вставьте путь к папке ComfyUI (где находится main.py) или папке Portable (где находится python_embeded) и нажмите Enter.`nЧтобы выйти, нажмите Enter без пути:" "Paste the path to the ComfyUI folder (with main.py) or the Portable folder (with python_embeded) and press Enter.`nTo exit, press Enter without a path:" Yellow
        $p = (Read-Host).Trim().Trim('"')
        if (-not $p) { return $null }
        $saved = $script:found
        $script:found = New-Object System.Collections.ArrayList
        Probe-Folder $p
        $new = $script:found
        $script:found = $saved
        if ($new.Count -eq 1) { return $new[0] }
        if ($new.Count -gt 1) { Say "По этому пути найдено несколько вариантов Python для ComfyUI. Укажите папку нужной установки." "Several Python environments for ComfyUI were found at this path. Specify the folder of the installation you need." Yellow; continue }
        Say "В этой папке не найдена установка ComfyUI с Python. Проверьте путь." "No ComfyUI installation with Python was found in this folder. Check the path." Red
    }
}

if ($pick -lt 0 -or $pick -gt $found.Count) {
    Say "Укажите номер установки из списка." "Choose an installation number from the list." Yellow
    Stop-Discovery
}
$sel = $found[0]
$interactive = -not $comfyArg -and -not ($rest -contains "--yes") -and -not ($pick -ge 1 -and $pick -le $found.Count)
if ($found.Count -eq 1 -and $interactive -and -not $fromProcess) {
    Say ("Найдена ComfyUI: " + $sel.Comfy + "   [" + $sel.Label + "]") ("Found ComfyUI: " + $sel.Comfy + "   [" + $sel.Label + "]") Cyan
    Say "Если на компьютере несколько ComfyUI (например, Comfy Desktop и ещё Portable в другой папке), установщик мог найти не ту. Нужна эта - просто нажмите Enter. Нужна другая - вставьте путь к её папке и нажмите Enter." "If you have several ComfyUI on this computer (e.g. Comfy Desktop and a Portable in another folder), the installer may have found the wrong one. This one - just press Enter. Another one - paste the path to its folder and press Enter." Yellow
    $p = (Read-Host).Trim().Trim('"')
    if ($p) {
        $saved = $found; $found = New-Object System.Collections.ArrayList
        Probe-Folder $p
        $new = $found; $found = $saved
        if ($new.Count -eq 1) { $sel = $new[0] } else { Say "В этой папке не найдена установка ComfyUI с Python. Проверьте путь." "No ComfyUI installation with Python was found in this folder. Check the path." Red; $o = Ask-OtherPath; if (-not $o) { Stop-Discovery }; $sel = $o }
    }
}
elseif ($found.Count -gt 1) {
    if ($pick -ge 1 -and $pick -le $found.Count) { $sel = $found[$pick - 1] }
    else {
        Say "Найдено несколько установок ComfyUI." "Several ComfyUI installations were found." Cyan
        for ($i = 0; $i -lt $found.Count; $i++) {
            $versionFile = Join-Path $found[$i].Comfy "comfyui_version.py"
            $match = Select-String -LiteralPath $versionFile -Pattern '__version__\s*=\s*["'']([^"'']+)' -ErrorAction SilentlyContinue | Select-Object -First 1
            $version = if ($match) { $match.Matches[0].Groups[1].Value } else { "?" }
            Write-Host ("  {0}) {1}   [{2}, {3}]   {4}" -f ($i + 1), $found[$i].Comfy, $found[$i].Label, $version, $found[$i].Python)
        }
        if ($rest -contains "--yes" -or $comfyArg) { Say "Выберите: --pick N" "Choose with --pick N"; Stop-Discovery }
        Say "  0) Нужного ComfyUI нет в списке" "  0) The ComfyUI installation I need is not listed"
        $q = "Enter the installation number and press Enter"; if ($ru) { $q = "Введите номер нужной установки и нажмите Enter" }
        do { $n = Read-Host $q } until ($n -match '^\d+$' -and [int]$n -ge 0 -and [int]$n -le $found.Count)
        if ([int]$n -eq 0) { $o = Ask-OtherPath; if (-not $o) { Stop-Discovery }; $sel = $o }
        else { $sel = $found[[int]$n - 1] }
    }
}

$pyArgs = @("-s", "-B", "-X", "utf8", (Join-Path $tools "st_setup.py"), $cmd, "--comfy", $sel.Comfy, "--base", $sel.Base, "--kind", $sel.Kind)
if ($sel.Yaml) { $pyArgs += @("--extra-yaml", $sel.Yaml) }
$pyArgs += $rest
& $sel.Python @pyArgs
exit $LASTEXITCODE
