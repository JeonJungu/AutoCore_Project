param([switch]$Demo)
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
$serial = $null
$writer = $null
$total = 0L
$lastRx = -1L
$clock = [Diagnostics.Stopwatch]::new()
$buffer = [byte[]]::new(4096)

function Write-Event($name, [hashtable]$fields = @{}) {
    $row = [ordered]@{
        event = $name
        time = [DateTimeOffset]::Now.ToString('yyyy-MM-ddTHH:mm:ss.fffzzz')
        monotonic_ns = [long]($clock.ElapsedTicks * (1e9 / [Diagnostics.Stopwatch]::Frequency))
    }
    foreach ($key in $fields.Keys) { $row[$key] = $fields[$key] }
    $writer.WriteLine(($row | ConvertTo-Json -Compress))
}

function Read-Usb {
    if ($null -eq $serial) { return }
    $remaining = $serial.BytesToRead
    while ($remaining -gt 0) {
        try { $count = $serial.Read($buffer, 0, [Math]::Min($buffer.Length, $remaining)) }
        catch [TimeoutException] { return }
        if ($count -le 0) { return }
        $remaining -= $count
        $script:total += $count
        $script:lastRx = $clock.ElapsedMilliseconds
        Write-Event rx @{ hex = [BitConverter]::ToString($buffer, 0, $count).Replace('-', '').ToLowerInvariant() }
    }
}

function Show-Status {
    if ($total -eq 0) {
        Write-Host '수신 0바이트. 포트와 ACC/ON을 확인하세요. 볼륨을 바꿔도 수신이 없으면 Q로 종료할 수 있습니다. 초기 통신이 필요할 수 있습니다.' -ForegroundColor Yellow
    } elseif ($clock.ElapsedMilliseconds - $lastRx -ge 12000) {
        Write-Host "누적 ${total}바이트. 12초 이상 추가 수신이 없습니다. 조작할 때만 데이터가 올 수 있습니다." -ForegroundColor Yellow
    } else {
        Write-Host "누적 ${total}바이트 수신"
    }
}

function Sample([int]$seconds) {
    $until = $clock.ElapsedMilliseconds + $seconds * 1000
    while ($clock.ElapsedMilliseconds -lt $until) {
        Read-Usb
        Start-Sleep -Milliseconds 40
    }
}

function Read-CaptureInput {
    $line = [Text.StringBuilder]::new()
    $nextStatus = $clock.ElapsedMilliseconds + 12000
    while ($true) {
        Read-Usb
        if ([Console]::KeyAvailable) {
            $key = [Console]::ReadKey($true)
            if ($key.Key -eq 'Enter') {
                Write-Host ''
                return $line.ToString().Trim()
            }
            if ($key.Key -eq 'Backspace' -and $line.Length -gt 0) {
                $line.Length--
                [Console]::Write("`b `b")
            } elseif ($key.KeyChar -ne [char]0 -and -not [char]::IsControl($key.KeyChar) -and $line.Length -lt 200) {
                [void]$line.Append($key.KeyChar)
                [Console]::Write($key.KeyChar)
            }
        } else {
            if ($clock.ElapsedMilliseconds -ge $nextStatus) {
                Write-Host ''
                Show-Status
                [Console]::Write('> ' + $line.ToString())
                $nextStatus = $clock.ElapsedMilliseconds + 12000
            }
            Start-Sleep -Milliseconds 40
        }
    }
}

function Invoke-Step($id, $instruction, [switch]$Required) {
    Write-Host ''
    Write-Host $instruction -ForegroundColor Cyan
    if ($Required) {
        Write-Host '완료 후 Enter. 화면 값이나 메모를 적고 Enter를 눌러도 됩니다.'
    } else {
        Write-Host '완료 후 Enter · 메모 입력 가능 · S 건너뛰기 · Q 종료'
    }
    Write-Event prompt @{ step = $id; instruction = $instruction }
    [Console]::Write('> ')
    $answer = Read-CaptureInput
    if (-not $Required -and $answer -in @('s', 'q')) {
        Write-Event $(if ($answer -eq 'q') { 'cancelled' } else { 'skipped' }) @{ step = $id }
        return $answer.ToLowerInvariant()
    }
    Write-Event confirmed @{ step = $id; observation = $answer }
    Sample 2
    return 'done'
}

function Select-Port {
    while ($true) {
        $ports = @([IO.Ports.SerialPort]::GetPortNames() | Sort-Object)
        $candidates = @(Get-CimInstance Win32_PnPEntity -Filter "Name LIKE '%(COM%'" -ErrorAction SilentlyContinue |
            Where-Object PNPDeviceID -Like '*VID_10C4&PID_EA60*' | ForEach-Object {
                if ($_.Name -match '\((COM\d+)\)$') { $Matches[1] }
            })
        if ($ports.Count -eq 0) {
            Write-Host 'COM 포트가 없습니다. USB와 차량 ACC/ON을 확인하세요. 장치 관리자에 10C4:EA60이 보이면 Silicon Labs CP210x VCP 드라이버를 확인하세요.' -ForegroundColor Yellow
        }
        foreach ($port in $ports) {
            if ($port -in $candidates) { Write-Host "$port  ·  N-TRIP 후보 (10C4:EA60)" }
            else { Write-Host $port }
        }
        $answer = (Read-Host '트립 USB의 COM 번호 입력 (예 COM3) · Enter 다시 찾기 · Q 종료').Trim().ToUpperInvariant()
        if ($answer -eq 'Q') { return }
        if ($answer -in $ports) { return $answer }
        if ($answer) { Write-Host '목록에 있는 COM 포트를 입력하세요.' -ForegroundColor Yellow }
    }
}

function Invoke-FreeCapture {
    Write-Event free_capture_start
    $index = 0
    Write-Host ''
    Write-Host '자유 기록' -ForegroundColor Cyan
    Write-Host '미등 켜기, 조수석 문 열기, 오디오 소스 변경 등 시험할 동작의 이름을 먼저 적으세요.'
    Write-Host '동작 안내가 뜨면 한 가지 동작만 하세요. 원래 상태로 되돌리는 동작도 별도로 기록하면 비교할 수 있습니다.'
    while ($true) {
        Write-Host ''
        Write-Host '동작 이름 입력 · 동작 없이 관찰하려면 계속 대기 · Q 캡처 완료'
        [Console]::Write('> ')
        $label = Read-CaptureInput
        if ($label -eq 'q') { return 'complete' }
        if (-not $label) { continue }
        $index++
        $answer = Invoke-Step "custom_$index" "지금 실행하세요. $label"
        if ($answer -eq 'q') { return 'operator_stopped' }
    }
}

$groups = @(
    @{ Prefix = 'volume_knob'; First = 'up'; Second = 'down'; Go = '순정 볼륨 노브를 한 칸 올려 주세요.'; Back = '노브를 한 칸 내려 원래대로 돌려 주세요.' }
    @{ Prefix = 'volume_steering'; First = 'up'; Second = 'down'; Go = '스티어링 휠 볼륨 + 버튼을 짧게 한 번 눌러 주세요.'; Back = '볼륨 − 버튼을 짧게 한 번 눌러 원래대로 돌려 주세요.' }
    @{ Prefix = 'driver_door'; First = 'open'; Second = 'close'; Go = 'P에서 운전석 문만 열어 주세요.'; Back = '운전석 문을 닫아 주세요.' }
)
$port = 'DEMO'
$gear = $false
if (-not $Demo) {
    Write-Host 'SM5 N-TRIP USB 기록' -ForegroundColor Cyan
    Write-Host '평지에서 P, 주차 브레이크 체결, 엔진 정지 상태로 준비하세요. ACC 또는 ON에서 오디오를 켜고 볼륨을 중간으로 둡니다. 문을 닫아 주세요.'
    Write-Host 'LS800T에 꽂혀 있던 트립 USB를 노트북에 연결하세요. 포트를 모르면 연결 전후의 목록을 비교하세요.'
    $port = Select-Port
    if (-not $port) { return }
    $gear = (Read-Host '동승자가 노트북을 조작할 수 있고 엔진을 끈 채 정상 변속이 가능한 경우 D와 P 시험을 추가하려면 Y 입력').Trim() -eq 'y'
}
if ($gear) {
    $groups += @{ Prefix = 'gear'; First = 'drive'; Second = 'park'; Go = '문을 닫고 주차 브레이크와 풋브레이크를 유지한 채 D로 옮기세요. 동승자가 Enter를 누릅니다. 건너뛰거나 종료할 때는 P에 두세요.'; Back = '풋브레이크를 유지하고 P로 복귀하세요. 동승자가 Enter를 누릅니다.' }
}
$directory = if ($Demo) { $env:TEMP } else { [Environment]::GetFolderPath('MyDocuments') }
if (-not (Test-Path -LiteralPath $directory -PathType Container)) { $directory = $PSScriptRoot }
$prefix = if ($Demo) { 'NTRIP-DEMO-' } else { 'NTRIP-' }
$path = Join-Path $directory ($prefix + (Get-Date -Format 'yyyyMMdd-HHmmss-fff') + '.jsonl')
$reason = 'operator_stopped'
try {
    if (-not $Demo) {
        $serial = [IO.Ports.SerialPort]::new($port, 115200, 'None', 8, 'One')
        $serial.Handshake = 'None'
        $serial.DtrEnable = $false
        $serial.RtsEnable = $false
        $serial.ReadTimeout = 100
        $serial.Open()
    }
    $writer = [IO.StreamWriter]::new([IO.File]::Open($path, 'CreateNew', 'Write', 'Read'), [Text.UTF8Encoding]::new($false))
    $writer.AutoFlush = $true
    $clock.Start()
    Write-Host "저장 위치 $path"
    Write-Event start @{ schema = 'ntrip-capture/windows-1'; port = $port; baud = 115200; format = '8N1'; gear_opt_in = $gear; demo = [bool]$Demo }
    Write-Event baseline_start
    if ($Demo) {
        Write-Event baseline_end @{ bytes_received = 0 }
        Write-Event no_rx @{ phase = 'baseline' }
        Show-Status
        Write-Event free_capture_start
        Write-Event prompt @{ step = 'custom_1'; instruction = '미등 켜기 (모의 시험)' }
        Write-Event rx @{ hex = 'c0a8000162caca' }
        $total = 7
        Write-Event confirmed @{ step = 'custom_1'; observation = '미등 켜짐 (모의 시험)' }
        $reason = 'complete'
    } else {
        Write-Host '기준 기록 10초 동안 차량과 오디오를 조작하지 마세요.'
        Sample 10
        Write-Event baseline_end @{ bytes_received = $total }
        if ($total -eq 0) { Write-Event no_rx @{ phase = 'baseline' } }
        Show-Status
        :guided foreach ($group in $groups) {
            foreach ($repeat in 1..3) {
                $first = "$($group.Prefix)_$($group.First)_$repeat"
                $second = "$($group.Prefix)_$($group.Second)_$repeat"
                $answer = Invoke-Step $first "($repeat/3) $($group.Go)"
                if ($answer -eq 'q') { break guided }
                if ($answer -eq 's') {
                    Write-Event skipped @{ step = $second; reason = 'paired_action_skipped' }
                    continue
                }
                $answer = Invoke-Step $second "($repeat/3) $($group.Back)" -Required:($group.Prefix -eq 'gear')
                if ($answer -eq 'q') { break guided }
            }
        }
        if ($answer -ne 'q') { $reason = Invoke-FreeCapture }
    }
} catch {
    $reason = 'error'
    if ($writer) {
        try { Write-Event capture_error @{ message = $_.Exception.Message } }
        catch { Write-Host "오류를 파일에 기록하지 못했습니다. $($_.Exception.Message)" -ForegroundColor Yellow }
    }
    Write-Host "기록 오류. COM 포트, 케이블, ACC/ON 및 저장 공간을 확인하세요. $($_.Exception.Message)" -ForegroundColor Yellow
} finally {
    if ($writer) {
        try { Write-Event end @{ reason = $reason; bytes_received = $total } }
        catch { Write-Host "종료 상태를 파일에 기록하지 못했습니다. $($_.Exception.Message)" -ForegroundColor Yellow }
        finally { $writer.Dispose() }
        Write-Host "기록 파일 $path" -ForegroundColor Cyan
        Write-Host "총 ${total}바이트. 분석할 때 위 JSONL 파일 하나를 Codex에 첨부하세요."
    }
    if ($serial) { $serial.Dispose() }
}
if ($reason -eq 'error') { exit 1 }
