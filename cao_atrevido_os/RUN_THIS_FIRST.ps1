$ErrorActionPreference = "Stop"

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
[System.Windows.Forms.Application]::EnableVisualStyles()

$script:pythonInfo = $null
$script:installProcess = $null
$script:installing = $false
$script:installStartedAt = $null
$script:installPurpose = $null
$script:page = 0
$script:fontStatus = "Mojangles v2 has not been installed."

function Test-PythonExecutable {
    param([string]$Executable)

    if (-not (Test-Path -LiteralPath $Executable -PathType Leaf)) {
        return $null
    }

    $probe = "import base64, sys, tkinter, pip; print(base64.b64encode(sys.executable.encode('utf-8')).decode('ascii') + '|' + str(sys.version_info.major) + '.' + str(sys.version_info.minor))"
    $output = & $Executable -c $probe 2>$null
    $exitCode = $LASTEXITCODE
    if ($exitCode -ne 0) {
        return $null
    }

    foreach ($line in $output) {
        if ([string]$line -match "^([A-Za-z0-9+/=]+)\|(\d+)\.(\d+)$") {
            $pythonExecutable = [System.Text.Encoding]::UTF8.GetString(
                [Convert]::FromBase64String($Matches[1])
            )
            $major = [int]$Matches[2]
            $minor = [int]$Matches[3]
            $pythonw = Join-Path (Split-Path -Parent $pythonExecutable) "pythonw.exe"
            if (-not (Test-Path -LiteralPath $pythonw -PathType Leaf) -and
                $pythonExecutable -match "\\WindowsApps\\PythonSoftwareFoundation\.Python\.") {
                $storePackage = Get-AppxPackage `
                    -Name ("PythonSoftwareFoundation.Python.{0}.{1}" -f $major, $minor) `
                    -ErrorAction SilentlyContinue |
                    Select-Object -First 1
                if ($storePackage) {
                    $pythonw = Join-Path $storePackage.InstallLocation "pythonw.exe"
                }
            }
            if (($major -gt 3 -or ($major -eq 3 -and $minor -ge 9)) -and
                (Test-Path -LiteralPath $pythonw -PathType Leaf)) {
                return [PSCustomObject]@{
                    Executable = $Executable
                    Pythonw = $pythonw
                    Version = "$major.$minor"
                }
            }
        }
    }
    return $null
}

function Get-PythonRuntime {
    $candidates = New-Object System.Collections.ArrayList
    foreach ($name in @("python.exe", "python")) {
        $command = Get-Command $name -CommandType Application -ErrorAction SilentlyContinue
        $storePythonInstalled = @(
            Get-AppxPackage -Name "PythonSoftwareFoundation.Python*" `
                -ErrorAction SilentlyContinue
        ).Count -gt 0
        if (
            $command -and $command.Source -and
            ($command.Source -notmatch "\\WindowsApps\\" -or $storePythonInstalled)
        ) {
            [void]$candidates.Add($command.Source)
        }
    }

    $pythonRoots = @(
        (Join-Path $env:LOCALAPPDATA "Programs\Python"),
        $env:ProgramFiles,
        ${env:ProgramFiles(x86)}
    ) | Where-Object { $_ -and (Test-Path -LiteralPath $_ -PathType Container) }
    foreach ($root in $pythonRoots) {
        Get-ChildItem -LiteralPath $root -Directory -Filter "Python*" -ErrorAction SilentlyContinue |
            ForEach-Object {
                $candidate = Join-Path $_.FullName "python.exe"
                if (Test-Path -LiteralPath $candidate -PathType Leaf) {
                    [void]$candidates.Add($candidate)
                }
            }
    }

    foreach ($candidate in ($candidates | Select-Object -Unique)) {
        $runtime = Test-PythonExecutable ([string]$candidate)
        if ($runtime) {
            return $runtime
        }
    }

    $launcher = Get-Command "py.exe" -CommandType Application -ErrorAction SilentlyContinue
    if ($launcher) {
        $probe = "import base64, sys, tkinter, pip; print(base64.b64encode(sys.executable.encode('utf-8')).decode('ascii') + '|' + str(sys.version_info.major) + '.' + str(sys.version_info.minor))"
        $output = & $launcher.Source -3 -c $probe 2>$null
        $exitCode = $LASTEXITCODE
        if ($exitCode -eq 0) {
            foreach ($line in $output) {
                if ([string]$line -match "^([A-Za-z0-9+/=]+)\|(\d+)\.(\d+)$") {
                    $pythonExecutable = [System.Text.Encoding]::UTF8.GetString(
                        [Convert]::FromBase64String($Matches[1])
                    )
                    $runtime = Test-PythonExecutable $pythonExecutable
                    if ($runtime) {
                        return $runtime
                    }
                }
            }
        }
    }
    return $null
}

function Install-MojanglesFont {
    $fontSource = Join-Path $PSScriptRoot "assets\fonts\mojangles-v2.otf"
    if (-not (Test-Path -LiteralPath $fontSource -PathType Leaf)) {
        throw "Bundled Mojangles v2 font was not found: $fontSource"
    }

    $fontDirectory = Join-Path $env:LOCALAPPDATA "Microsoft\Windows\Fonts"
    $fontDestination = Join-Path $fontDirectory "mojangles-v2.otf"
    New-Item -ItemType Directory -Path $fontDirectory -Force | Out-Null
    Copy-Item -LiteralPath $fontSource -Destination $fontDestination -Force

    $fontRegistry = "HKCU:\Software\Microsoft\Windows NT\CurrentVersion\Fonts"
    New-Item -Path $fontRegistry -Force | Out-Null
    New-ItemProperty `
        -Path $fontRegistry `
        -Name "Mojangles v2 (OpenType)" `
        -Value $fontDestination `
        -PropertyType String `
        -Force | Out-Null

    if (-not ([System.Management.Automation.PSTypeName]"MojanglesFontBroadcast").Type) {
        Add-Type -TypeDefinition @"
using System;
using System.Runtime.InteropServices;
public static class MojanglesFontBroadcast {
    [DllImport("user32.dll", SetLastError = true, CharSet = CharSet.Auto)]
    public static extern IntPtr SendMessageTimeout(
        IntPtr hWnd, uint Msg, IntPtr wParam, string lParam,
        uint fuFlags, uint uTimeout, out IntPtr lpdwResult);
}
"@
    }
    $broadcastResult = [IntPtr]::Zero
    [void][MojanglesFontBroadcast]::SendMessageTimeout(
        [IntPtr]0xffff,
        0x001D,
        [IntPtr]::Zero,
        "",
        0x0002,
        5000,
        [ref]$broadcastResult
    )
    return "Mojangles v2 installed for this Windows user."
}

$form = New-Object System.Windows.Forms.Form
$form.Text = "C_A OS Setup Assistant"
$form.ClientSize = New-Object System.Drawing.Size(620, 390)
$form.StartPosition = "CenterScreen"
$form.FormBorderStyle = "FixedDialog"
$form.Font = New-Object System.Drawing.Font("Mojangles v2", 9)
$form.MaximizeBox = $false
$form.MinimizeBox = $false
$form.BackColor = [System.Drawing.Color]::White

$banner = New-Object System.Windows.Forms.Panel
$banner.Dock = "Top"
$banner.Height = 78
$banner.BackColor = [System.Drawing.Color]::FromArgb(26, 42, 68)
$form.Controls.Add($banner)

$bannerTitle = New-Object System.Windows.Forms.Label
$bannerTitle.Text = "C_A OS Setup Assistant"
$bannerTitle.ForeColor = [System.Drawing.Color]::White
$bannerTitle.Font = New-Object System.Drawing.Font("Mojangles v2", 18, [System.Drawing.FontStyle]::Bold)
$bannerTitle.Location = New-Object System.Drawing.Point(26, 14)
$bannerTitle.AutoSize = $true
$banner.Controls.Add($bannerTitle)

$bannerSubtitle = New-Object System.Windows.Forms.Label
$bannerSubtitle.Text = "Guided Python and Tkinter setup"
$bannerSubtitle.ForeColor = [System.Drawing.Color]::FromArgb(215, 225, 238)
$bannerSubtitle.Font = New-Object System.Drawing.Font("Mojangles v2", 9)
$bannerSubtitle.Location = New-Object System.Drawing.Point(29, 49)
$bannerSubtitle.AutoSize = $true
$banner.Controls.Add($bannerSubtitle)

$pageTitle = New-Object System.Windows.Forms.Label
$pageTitle.Location = New-Object System.Drawing.Point(28, 102)
$pageTitle.Size = New-Object System.Drawing.Size(560, 32)
$pageTitle.Font = New-Object System.Drawing.Font("Mojangles v2", 15, [System.Drawing.FontStyle]::Bold)
$form.Controls.Add($pageTitle)

$pageText = New-Object System.Windows.Forms.Label
$pageText.Location = New-Object System.Drawing.Point(30, 145)
$pageText.Size = New-Object System.Drawing.Size(555, 82)
$pageText.Font = New-Object System.Drawing.Font("Mojangles v2", 10)
$form.Controls.Add($pageText)

$statusText = New-Object System.Windows.Forms.Label
$statusText.Location = New-Object System.Drawing.Point(30, 235)
$statusText.Size = New-Object System.Drawing.Size(555, 48)
$statusText.Font = New-Object System.Drawing.Font("Mojangles v2", 9)
$statusText.ForeColor = [System.Drawing.Color]::FromArgb(45, 70, 105)
$form.Controls.Add($statusText)

$progress = New-Object System.Windows.Forms.ProgressBar
$progress.Location = New-Object System.Drawing.Point(30, 286)
$progress.Size = New-Object System.Drawing.Size(555, 12)
$progress.Style = "Marquee"
$progress.Visible = $false
$form.Controls.Add($progress)

$backButton = New-Object System.Windows.Forms.Button
$backButton.Text = "< Back"
$backButton.Location = New-Object System.Drawing.Point(294, 335)
$backButton.Size = New-Object System.Drawing.Size(88, 30)
$backButton.Enabled = $false
$form.Controls.Add($backButton)

$installButton = New-Object System.Windows.Forms.Button
$installButton.Text = "Install Python 3.12"
$installButton.Location = New-Object System.Drawing.Point(388, 335)
$installButton.Size = New-Object System.Drawing.Size(112, 30)
$installButton.Visible = $false
$form.Controls.Add($installButton)

$nextButton = New-Object System.Windows.Forms.Button
$nextButton.Text = "Next >"
$nextButton.Location = New-Object System.Drawing.Point(506, 335)
$nextButton.Size = New-Object System.Drawing.Size(82, 30)
$form.Controls.Add($nextButton)

$cancelButton = New-Object System.Windows.Forms.Button
$cancelButton.Text = "Cancel"
$cancelButton.Location = New-Object System.Drawing.Point(30, 335)
$cancelButton.Size = New-Object System.Drawing.Size(82, 30)
$form.Controls.Add($cancelButton)

$launchCheck = New-Object System.Windows.Forms.CheckBox
$launchCheck.Text = "Launch C_A OS when I click Finish"
$launchCheck.Location = New-Object System.Drawing.Point(30, 292)
$launchCheck.Size = New-Object System.Drawing.Size(400, 24)
$launchCheck.Checked = $true
$launchCheck.Visible = $false
$form.Controls.Add($launchCheck)

$installTimer = New-Object System.Windows.Forms.Timer
$installTimer.Interval = 500
$installTimer.Add_Tick({
    if ($script:installProcess -and $script:installProcess.HasExited) {
        $finishedProcess = $script:installProcess
        $script:installProcess = $null
        $installExitCode = $finishedProcess.ExitCode
        $finishedProcess.Dispose()
        $installPurpose = $script:installPurpose
        $installTimer.Stop()
        $script:installing = $false
        $script:installStartedAt = $null
        $script:installPurpose = $null
        $progress.Visible = $false
        $cancelButton.Enabled = $true
        if ($installPurpose -eq "pip-upgrade") {
            # Best-effort pip upgrade: whatever its exit code, the
            # setup continues with the pip that is already there.
            Start-RequirementsInstall
        } elseif ($installPurpose -eq "pillow") {
            $dependenciesReady = $false
            if ($script:pythonInfo) {
                & $script:pythonInfo.Executable -c "import PIL, cryptography" 2>$null
                $dependenciesReady = $LASTEXITCODE -eq 0
            }
            if ($installExitCode -eq 0 -and $dependenciesReady) {
                $statusText.Text = "Pillow and cryptography are ready. Image support and confidential files are enabled."
                $statusText.ForeColor = [System.Drawing.Color]::FromArgb(20, 120, 55)
                $nextButton.Enabled = $true
            } else {
                $statusText.Text = "Dependency installation failed (code $installExitCode). Check the pip window and internet connection, then go Back and retry."
                $statusText.ForeColor = [System.Drawing.Color]::Firebrick
                $nextButton.Enabled = $false
                $backButton.Enabled = $true
            }
        } else {
            $script:pythonInfo = Get-PythonRuntime
            if ($script:pythonInfo) {
                $backButton.Enabled = $true
                Show-SetupPage
            } else {
                $statusText.Text = "Python was not detected after winget exited (code $installExitCode). Check the installer window and try again."
                $statusText.ForeColor = [System.Drawing.Color]::Firebrick
                $nextButton.Enabled = $false
                $installButton.Enabled = $true
            }
        }
        # The finished process was already disposed above; in the
        # pip-upgrade branch a new install process now owns
        # $script:installProcess and must be left running.
    } elseif ($script:installing -and $script:installStartedAt) {
        $elapsedMinutes = [int][Math]::Floor(
            ((Get-Date) - $script:installStartedAt).TotalMinutes
        )
        if ($elapsedMinutes -ge 1) {
            if ($script:installPurpose -eq "pip-upgrade") {
                $statusText.Text = "Still updating pip ($elapsedMinutes min). Check the pip window for progress or prompts."
            } else {
                $statusText.Text = "Installation is still running ($elapsedMinutes min). Check the winget or Python installer window for progress or prompts."
            }
        }
    }
})

function Start-PipUpgrade {
    # pip is the installer itself, so it does not belong in
    # requirements.txt — but the setup upgrades it first, so the
    # requirements install runs with a current pip. Best-effort: if
    # the upgrade cannot start, or fails, the setup continues with
    # the pip that is already installed.
    try {
        $startInfo = New-Object System.Diagnostics.ProcessStartInfo
        $startInfo.FileName = $script:pythonInfo.Executable
        $startInfo.Arguments = "-m pip install --disable-pip-version-check --upgrade pip"
        $startInfo.UseShellExecute = $false
        $startInfo.CreateNoWindow = $false
        $startInfo.WindowStyle = [System.Diagnostics.ProcessWindowStyle]::Normal
        $startInfo.WorkingDirectory = $PSScriptRoot
        $script:installProcess = New-Object System.Diagnostics.Process
        $script:installProcess.StartInfo = $startInfo
        if (-not $script:installProcess.Start()) {
            throw "Pip could not be started."
        }

        $script:installPurpose = "pip-upgrade"
        $script:installing = $true
        $script:installStartedAt = Get-Date
        $backButton.Enabled = $false
        $installButton.Visible = $false
        $nextButton.Enabled = $false
        $cancelButton.Enabled = $false
        $statusText.Text = "Updating pip first. If the upgrade fails, setup continues with the pip already installed."
        $statusText.ForeColor = [System.Drawing.Color]::FromArgb(45, 70, 105)
        $progress.Visible = $true
        $installTimer.Start()
    } catch {
        # The upgrade could not even start: continue with the
        # requirements install using the existing pip.
        Start-RequirementsInstall
    }
}

function Start-RequirementsInstall {
    try {
        $requirementsPath = Join-Path $PSScriptRoot "requirements.txt"
        $startInfo = New-Object System.Diagnostics.ProcessStartInfo
        $startInfo.FileName = $script:pythonInfo.Executable
        $startInfo.Arguments = "-m pip install --disable-pip-version-check -r `"$requirementsPath`""
        $startInfo.UseShellExecute = $false
        $startInfo.CreateNoWindow = $false
        $startInfo.WindowStyle = [System.Diagnostics.ProcessWindowStyle]::Normal
        $startInfo.WorkingDirectory = $PSScriptRoot
        $script:installProcess = New-Object System.Diagnostics.Process
        $script:installProcess.StartInfo = $startInfo
        if (-not $script:installProcess.Start()) {
            throw "Pip could not be started."
        }

        $script:installPurpose = "pillow"
        $script:installing = $true
        $script:installStartedAt = Get-Date
        $backButton.Enabled = $false
        $installButton.Visible = $false
        $nextButton.Enabled = $false
        $cancelButton.Enabled = $false
        $statusText.Text = "Installing Pillow image support. A pip window will show progress."
        $statusText.ForeColor = [System.Drawing.Color]::FromArgb(45, 70, 105)
        $progress.Visible = $true
        $installTimer.Start()
    } catch {
        $script:installPurpose = $null
        $script:installing = $false
        $statusText.Text = "Could not install Pillow: $($_.Exception.Message)"
        $statusText.ForeColor = [System.Drawing.Color]::Firebrick
        $nextButton.Enabled = $false
        $backButton.Enabled = $true
        $cancelButton.Enabled = $true
    }
}

function Show-SetupPage {
    if ($script:page -eq 0) {
        $pageTitle.Text = "Welcome"
        $pageText.Text = "This assistant checks your Python setup and guides you through any missing requirements. It can install Python 3.12 for your Windows user if needed."
        $statusText.Text = "C_A OS needs Python 3.9 or newer, Tkinter (Tcl/Tk), and pip."
        $statusText.ForeColor = [System.Drawing.Color]::FromArgb(45, 70, 105)
        $backButton.Enabled = $false
        $installButton.Visible = $false
        $nextButton.Text = "Next >"
        $nextButton.Enabled = $true
        $launchCheck.Visible = $false
    } elseif ($script:page -eq 1) {
        $pageTitle.Text = "Python and related components"
        $pageText.Text = "Tkinter is included with Python. Pillow provides image support, and cryptography enables password-protected C_A files. Mojangles v2 is installed for your Windows user."
        $backButton.Enabled = $true
        $nextButton.Text = "Next >"
        $nextButton.Enabled = $false
        $launchCheck.Visible = $false
        $progress.Visible = $false
        $script:pythonInfo = Get-PythonRuntime
        try {
            $script:fontStatus = Install-MojanglesFont
        } catch {
            $script:fontStatus = "Mojangles v2 could not be installed: $($_.Exception.Message)"
        }
        if ($script:pythonInfo) {
            & $script:pythonInfo.Executable -c "import PIL, cryptography" 2>$null
            if ($LASTEXITCODE -eq 0) {
                $statusText.Text = "Ready: Python $($script:pythonInfo.Version), pip, Tkinter, Pillow and cryptography.`r`n$($script:pythonInfo.Executable)"
                $statusText.ForeColor = [System.Drawing.Color]::FromArgb(20, 120, 55)
                $nextButton.Enabled = $true
                $installButton.Visible = $false
            } else {
                Start-PipUpgrade
            }
        } else {
            $statusText.Text = "A compatible Python with pip, Tkinter and pythonw was not found. Internet and winget are needed to install Python 3.12."
            $statusText.ForeColor = [System.Drawing.Color]::Firebrick
            $installButton.Visible = $true
            $installButton.Enabled = $true
            $nextButton.Enabled = $false
        }
        $statusText.Text += "`r`n$script:fontStatus"
    } else {
        $pageTitle.Text = "Setup complete"
        if ($script:fontStatus -like "Mojangles v2 installed*") {
            $pageText.Text = "Your computer is ready to run C_A OS. Mojangles v2 is installed for your Windows user. You can start it now or close this assistant and use C_A_OS.bat later."
        } else {
            $pageText.Text = "Your computer is ready to run C_A OS. Mojangles v2 could not be installed; C_A OS will use the system font fallback. You can start it now or close this assistant and use C_A_OS.bat later."
        }
        $statusText.Text = "Verified Python $($script:pythonInfo.Version), pip, Tkinter, Pillow, cryptography and pythonw.`r`n$($script:pythonInfo.Executable)`r`n$script:fontStatus"
        if ($script:fontStatus -like "Mojangles v2 installed*") {
            $statusText.ForeColor = [System.Drawing.Color]::FromArgb(20, 120, 55)
        } else {
            $statusText.ForeColor = [System.Drawing.Color]::DarkOrange
        }
        $backButton.Enabled = $true
        $installButton.Visible = $false
        $nextButton.Text = "Finish"
        $nextButton.Enabled = $true
        $launchCheck.Visible = $true
        $launchCheck.BringToFront()
    }
}

$nextButton.Add_Click({
    if ($script:page -eq 0) {
        $script:page = 1
        Show-SetupPage
    } elseif ($script:page -eq 1 -and $script:pythonInfo) {
        $script:page = 2
        Show-SetupPage
    } elseif ($script:page -eq 2) {
        if ($launchCheck.Checked) {
            $pythonDirectory = Split-Path -Parent $script:pythonInfo.Executable
            $env:Path = $pythonDirectory + ";" + $env:Path
            Start-Process -FilePath (Join-Path $PSScriptRoot "C_A_OS.bat") -WorkingDirectory $PSScriptRoot
        }
        $form.Close()
    }
})

$backButton.Add_Click({
    if ($script:page -gt 0) {
        $script:page--
        Show-SetupPage
    }
})

$installButton.Add_Click({
    $winget = Get-Command "winget.exe" -CommandType Application -ErrorAction SilentlyContinue
    if (-not $winget) {
        $statusText.Text = "winget is not available. Install Python 3.12 from python.org with Tcl/Tk, pip and pythonw, then run this assistant again."
        $statusText.ForeColor = [System.Drawing.Color]::Firebrick
        return
    }

    try {
        $startInfo = New-Object System.Diagnostics.ProcessStartInfo
        $startInfo.FileName = $winget.Source
        $startInfo.Arguments = "install --id Python.Python.3.12 --exact --scope user --accept-package-agreements --accept-source-agreements"
        $startInfo.UseShellExecute = $false
        $startInfo.CreateNoWindow = $false
        $startInfo.WindowStyle = [System.Diagnostics.ProcessWindowStyle]::Normal
        $startInfo.WorkingDirectory = $PSScriptRoot
        $script:installProcess = New-Object System.Diagnostics.Process
        $script:installProcess.StartInfo = $startInfo
        $script:installPurpose = "python"
        if (-not $script:installProcess.Start()) {
            throw "winget could not be started."
        }

        $script:installing = $true
        $script:installStartedAt = Get-Date
        $installButton.Enabled = $false
        $nextButton.Enabled = $false
        $cancelButton.Enabled = $false
        $statusText.Text = "Starting Python 3.12 setup. A winget/Python installer window will show its progress."
        $statusText.ForeColor = [System.Drawing.Color]::FromArgb(45, 70, 105)
        $progress.Visible = $true
        $installTimer.Start()
    } catch {
        $statusText.Text = "Could not start the Python installer: $($_.Exception.Message)"
        $statusText.ForeColor = [System.Drawing.Color]::Firebrick
        $installButton.Enabled = $true
    }
})

$cancelButton.Add_Click({ $form.Close() })
$form.Add_FormClosing({
    if ($script:installing) {
        $_.Cancel = $true
        [System.Windows.Forms.MessageBox]::Show(
            "Please wait for Python setup to finish before closing this assistant.",
            "Installation in progress",
            [System.Windows.Forms.MessageBoxButtons]::OK,
            [System.Windows.Forms.MessageBoxIcon]::Information
        ) | Out-Null
    }
})

Show-SetupPage
[void]$form.ShowDialog()
