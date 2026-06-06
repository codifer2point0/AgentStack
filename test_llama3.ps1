$body = @{
    model = "llama3"
    prompt = "Hello! What is 2+2?"
    stream = $false
} | ConvertTo-Json

$response = Invoke-WebRequest -Uri "http://localhost:11345/api/generate" -Method POST -Body $body -ContentType "application/json"
$response.Content
