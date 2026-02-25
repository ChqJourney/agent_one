$body = @{
    message = "你好，请用 Python 写一个计算斐波那契数列的函数"
} | ConvertTo-Json

Write-Host "发送请求..." -ForegroundColor Green
Invoke-RestMethod -Uri "http://localhost:8000/api/chat/stream" -Method POST -ContentType "application/json" -Body $body
