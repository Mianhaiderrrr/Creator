param(
    [string]$InputJson = "C:\CreatorStudioAI\projects\transcriptions\c9e4e8ca-565e-4d00-851c-a316f3168eb1\scene_evidence\florence_scene_prompt_v4_10images_results.json"
)

$ErrorActionPreference = "Stop"

if (-not (Test-Path $InputJson)) {
    throw "Input JSON not found: $InputJson"
}

$data = Get-Content $InputJson -Raw | ConvertFrom-Json
$results = @($data.results)

if ($results.Count -eq 0) {
    throw "No results found in JSON."
}

$evaluated = foreach ($r in $results) {
    $words = @([regex]::Matches(
        $r.caption.ToLower(),
        "[a-z0-9']+"
    ) | ForEach-Object { $_.Value })

    $unique = @($words | Select-Object -Unique)
    $repeatWords = $words.Count - $unique.Count

    $bigrams = @()
    for ($i = 0; $i -lt $words.Count - 1; $i++) {
        $bigrams += "$($words[$i]) $($words[$i+1])"
    }

    $repeatBigrams = $bigrams.Count - @($bigrams | Select-Object -Unique).Count

    [pscustomobject]@{
        Image = $r.image
        Prompt = $r.prompt
        Tokens = [int]$r.generated_tokens
        Seconds = [double]$r.generation_seconds
        EOS = [bool]$r.eos_reached
        Words = $words.Count
        RepeatedWords = $repeatWords
        RepeatedBigrams = $repeatBigrams
        Caption = $r.caption
    }
}

$summary = $evaluated | Group-Object Prompt | ForEach-Object {
    $group = @($_.Group)
    $count = $group.Count

    [pscustomobject]@{
        Prompt = $group[0].Prompt
        Images = $count
        AverageSeconds = [math]::Round(
            (($group | Measure-Object Seconds -Average).Average), 3
        )
        AverageTokens = [math]::Round(
            (($group | Measure-Object Tokens -Average).Average), 2
        )
        AverageWords = [math]::Round(
            (($group | Measure-Object Words -Average).Average), 2
        )
        EOSCount = @($group | Where-Object EOS).Count
        EOSPercent = [math]::Round(
            (@($group | Where-Object EOS).Count / $count) * 100, 1
        )
        RepeatedWords = ($group | Measure-Object RepeatedWords -Sum).Sum
        RepeatedBigrams = ($group | Measure-Object RepeatedBigrams -Sum).Sum
    }
}

$folder = Split-Path $InputJson -Parent
$base = [IO.Path]::GetFileNameWithoutExtension($InputJson)

$csvPath = Join-Path $folder "${base}_evaluation.csv"
$detailPath = Join-Path $folder "${base}_details.csv"

$summary | Export-Csv $csvPath -NoTypeInformation -Encoding UTF8
$evaluated | Export-Csv $detailPath -NoTypeInformation -Encoding UTF8

Write-Host "`n===== FLORENCE PROMPT EVALUATION =====" -ForegroundColor Cyan
Write-Host "Input: $InputJson"
Write-Host "Total captions: $($results.Count)"

$summary | Format-List

Write-Host "`n===== PER-IMAGE DETAILS =====" -ForegroundColor Cyan
$evaluated |
    Select-Object Image, Tokens, Seconds, EOS, RepeatedWords, RepeatedBigrams |
    Format-Table -AutoSize

Write-Host "`nREPORTS SAVED" -ForegroundColor Green
Write-Host $csvPath
Write-Host $detailPath
