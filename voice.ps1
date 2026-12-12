param([ValidateSet('listen', 'speak')][string]$Mode)
$ErrorActionPreference = 'Stop'
Add-Type -AssemblyName System.Speech
$request = [Console]::In.ReadToEnd() | ConvertFrom-Json
$engine = $null
try {
    if ($Mode -eq 'listen') {
        $failure = 10
        $engine = [System.Speech.Recognition.SpeechRecognitionEngine]::new([cultureinfo]'en-US')
        $engine.LoadGrammar([System.Speech.Recognition.DictationGrammar]::new())
        if ($request.wav) {
            $failure = 15
            $engine.SetInputToWaveFile($request.wav)
        } else {
            $failure = 11
            $engine.SetInputToDefaultAudioDevice()
        }
        $heard = $engine.Recognize([timespan]::FromSeconds(8))
        if (!$heard.Text) { exit 12 }
        [Console]::OutputEncoding = [Text.UTF8Encoding]::new($false)
        [Console]::Write($heard.Text)
    } else {
        $failure = 13
        $engine = [System.Speech.Synthesis.SpeechSynthesizer]::new()
        $engine.SelectVoice('Microsoft David Desktop')
        if ($request.wav) {
            $failure = 15
            $engine.SetOutputToWaveFile($request.wav)
        } else {
            $failure = 14
            $engine.SetOutputToDefaultAudioDevice()
        }
        $engine.Speak([string]$request.text)
    }
} catch {
    exit $failure
} finally {
    if ($engine) { $engine.Dispose() }
}
