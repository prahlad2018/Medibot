param(
    [string]$Profile = "medibot-deploy",
    [string]$Region = "us-east-1",
    [string]$ServiceName = "medibot-backend",
    [string]$TestQuery = "I have fever and cough",
    [string]$ThreadId = "post_deploy_test",
    [string]$ApiToken = ""
)

$ErrorActionPreference = "Stop"

Write-Host "== MediBot Verify Script =="
Write-Host "Profile: $Profile | Region: $Region | Service: $ServiceName"

$ServiceArn = (aws apprunner list-services --region $Region --profile $Profile --query "ServiceSummaryList[?ServiceName=='$ServiceName'].ServiceArn | [0]" --output text).Trim()
if (-not $ServiceArn -or $ServiceArn -eq "None") {
    throw "App Runner service '$ServiceName' not found."
}

Write-Host "Service ARN: $ServiceArn"

$Status = (aws apprunner describe-service --service-arn $ServiceArn --region $Region --profile $Profile --query "Service.Status" --output text).Trim()
Write-Host "Current status: $Status"

if ($Status -ne "RUNNING") {
    Write-Warning "Service is not RUNNING yet. Exiting verification."
    exit 1
}

$ServiceUrl = (aws apprunner describe-service --service-arn $ServiceArn --region $Region --profile $Profile --query "Service.ServiceUrl" --output text).Trim()
Write-Host "Service URL: https://$ServiceUrl"

Write-Host "Testing /health ..."
$health = Invoke-RestMethod -Uri ("https://{0}/health" -f $ServiceUrl) -Method Get
$health | ConvertTo-Json -Depth 8

Write-Host "Testing /predict ..."
$headers = @{ "Content-Type" = "application/json" }
if ($ApiToken.Trim().Length -gt 0) {
    $headers["Authorization"] = "Bearer $ApiToken"
}
$body = @{ query = $TestQuery; thread_id = $ThreadId } | ConvertTo-Json
$predict = Invoke-RestMethod -Uri ("https://{0}/predict" -f $ServiceUrl) -Method Post -Headers $headers -Body $body
$predict | ConvertTo-Json -Depth 10

Write-Host "Verification complete."
