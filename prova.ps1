# Prova reale: raccoglie le notizie, Claude sceglie le 2 piu importanti e scrive gli articoli.
# Le chiavi vengono chieste in modo nascosto, usate solo da questo script e non vengono salvate.
Set-Location $PSScriptRoot

function Read-Secret($prompt) {
    $s = Read-Host $prompt -AsSecureString
    $b = [Runtime.InteropServices.Marshal]::SecureStringToBSTR($s)
    try { return [Runtime.InteropServices.Marshal]::PtrToStringBSTR($b) }
    finally { [Runtime.InteropServices.Marshal]::ZeroFreeBSTR($b) }
}

try {
    $env:ANTHROPIC_API_KEY = Read-Secret "Incolla la chiave API di Claude (non verra mostrata)"
    $env:PIXABAY_API_KEY = Read-Secret "Incolla la chiave di Pixabay (oppure premi Invio per usare Openverse)"
    $env:ARTICLES_PER_RUN = "2"
    & .\.venv\Scripts\python.exe -m magazine.run
}
finally {
    Remove-Item Env:ANTHROPIC_API_KEY, Env:PIXABAY_API_KEY, Env:ARTICLES_PER_RUN -ErrorAction SilentlyContinue
}
Write-Host ""
Write-Host "Prova finita. Torna nella chat e scrivi 'fatto'."
