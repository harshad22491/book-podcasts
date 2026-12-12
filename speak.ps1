param([string]$ScriptFile, [string]$WaveFile)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$voice = New-Object System.Speech.Synthesis.SpeechSynthesizer
try {
    $lines = Get-Content -LiteralPath $ScriptFile -Raw -Encoding UTF8 | ConvertFrom-Json
    $voice.SetOutputToWaveFile($WaveFile)
    foreach ($line in $lines) {
        if ($line[0] -eq 'Zira') {
            $voice.SelectVoice('Microsoft Zira Desktop')
        } else {
            $voice.SelectVoice('Microsoft David Desktop')
        }
        $voice.Speak([string]$line[1])
    }
} finally {
    $voice.Dispose()
}
