param(
    [string]$Profile = "medibot-deploy",
    [string]$Region = "us-east-1",
    [string]$EcrRepository = "medibot-backend",
    [string]$ServiceName = "medibot-backend",
    [string]$ImageTag = "latest",
    [switch]$SkipTests
)

$ErrorActionPreference = "Stop"

Write-Host "== MediBot Deploy Script =="
Write-Host "Profile: $Profile | Region: $Region | Repo: $EcrRepository | Service: $ServiceName | Tag: $ImageTag"

if (-not $SkipTests) {
    if (Test-Path ".\.venv\Scripts\python.exe") {
        Write-Host "Running tests..."
        .\.venv\Scripts\python.exe -m pytest -q
    } else {
        Write-Warning "Local .venv not found. Skipping tests."
    }
}

Write-Host "Resolving AWS account..."
$AccountId = (aws sts get-caller-identity --query Account --output text --profile $Profile).Trim()
if (-not $AccountId) {
    throw "Unable to resolve AWS account ID. Check profile credentials."
}

$Registry = "$AccountId.dkr.ecr.$Region.amazonaws.com"
$ImageUri = "$Registry/$EcrRepository`:$ImageTag"

Write-Host "Ensuring ECR repository exists..."
aws ecr create-repository --repository-name $EcrRepository --region $Region --profile $Profile 2>$null | Out-Null

Write-Host "Logging into ECR..."
aws ecr get-login-password --region $Region --profile $Profile | docker login --username AWS --password-stdin $Registry

Write-Host "Building Docker image..."
docker build -t "${EcrRepository}:${ImageTag}" .

Write-Host "Tagging image..."
docker tag "${EcrRepository}:${ImageTag}" $ImageUri

Write-Host "Pushing image to ECR..."
docker push $ImageUri

Write-Host "Looking up App Runner service ARN..."
$ServiceArn = (aws apprunner list-services --region $Region --profile $Profile --query "ServiceSummaryList[?ServiceName=='$ServiceName'].ServiceArn | [0]" --output text).Trim()
if (-not $ServiceArn -or $ServiceArn -eq "None") {
    throw "App Runner service '$ServiceName' not found."
}

Write-Host "Starting App Runner deployment..."
aws apprunner start-deployment --service-arn $ServiceArn --region $Region --profile $Profile | Out-Null

Write-Host "Deployment triggered successfully."
Write-Host "Service ARN: $ServiceArn"
