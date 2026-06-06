$body = @{
    model = "llama3"
    prompt = "What is 2+2?"
    stream = $false
} | ConvertTo-Json -Compress

$result = Invoke-RestMethod -Uri "http://localhost:11345/api/generate" -Method Post -Body $body -ContentType "application/json"
Write-Host $result.response
