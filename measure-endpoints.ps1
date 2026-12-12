$body = @{ email = "m4verify@scaleup.test"; password = "VerifyPass123" } | ConvertTo-Json
$login = Invoke-RestMethod -Uri "http://localhost:8001/auth/login" -Method Post -Body $body -ContentType "application/json"
$headers = @{ Authorization = "Bearer $($login.access_token)" }

function Measure5($name, $scriptblock) {
    $times = @()
    for ($i = 0; $i -lt 5; $i++) {
        $t = Measure-Command { & $scriptblock }
        $times += $t.TotalMilliseconds
    }
    $sorted = $times | Sort-Object
    $min = [math]::Round($sorted[0], 1)
    $median = [math]::Round($sorted[2], 1)
    $max = [math]::Round($sorted[4], 1)
    Write-Host ("{0,-28} min={1,8} ms  median={2,8} ms  max={3,8} ms" -f $name, $min, $median, $max)
}

Measure5 "login (fresh, no token)" { Invoke-RestMethod -Uri "http://localhost:8001/auth/login" -Method Post -Body $body -ContentType "application/json" | Out-Null }
Measure5 "auth/me" { Invoke-RestMethod -Uri "http://localhost:8001/auth/me" -Headers $headers | Out-Null }
Measure5 "uploads list" { Invoke-RestMethod -Uri "http://localhost:8001/uploads" -Headers $headers | Out-Null }
Measure5 "sales kpis" { Invoke-RestMethod -Uri "http://localhost:8001/analytics/sales/kpis?from=2026-01-01&to=2026-04-30" -Headers $headers | Out-Null }
Measure5 "sales trend" { Invoke-RestMethod -Uri "http://localhost:8001/analytics/sales/trend?from=2026-01-01&to=2026-04-30" -Headers $headers | Out-Null }
Measure5 "product ranking" { Invoke-RestMethod -Uri "http://localhost:8001/analytics/products/ranking?from=2026-01-01&to=2026-04-30" -Headers $headers | Out-Null }
Measure5 "inventory alerts" { Invoke-RestMethod -Uri "http://localhost:8001/analytics/inventory/alerts" -Headers $headers | Out-Null }
Measure5 "expenses categories" { Invoke-RestMethod -Uri "http://localhost:8001/expenses/categories?month=2026-02" -Headers $headers | Out-Null }
Measure5 "anomalies list" { Invoke-RestMethod -Uri "http://localhost:8001/anomalies" -Headers $headers | Out-Null }
Measure5 "billing/me" { Invoke-RestMethod -Uri "http://localhost:8001/billing/me" -Headers $headers | Out-Null }
