# Deployment Runbook

This runbook captures the exact deployment flow and troubleshooting steps for:

- Backend: AWS App Runner (Docker image from ECR)
- Frontend: Hugging Face Space (Docker SDK with Streamlit)

---

## 1) One-time AWS Bootstrap

### 1.1 Create deploy user and access keys (run as root/admin once)

```powershell
$DEPLOY_USER="medibot-deployer"
aws iam create-user --user-name $DEPLOY_USER
aws iam create-access-key --user-name $DEPLOY_USER > deploy-user-keys.json
```

### 1.2 Configure local AWS profile

```powershell
$k = (Get-Content deploy-user-keys.json | ConvertFrom-Json).AccessKey
aws configure set aws_access_key_id $k.AccessKeyId --profile medibot-deploy
aws configure set aws_secret_access_key $k.SecretAccessKey --profile medibot-deploy
aws configure set region us-east-1 --profile medibot-deploy
aws configure set output json --profile medibot-deploy
aws sts get-caller-identity --profile medibot-deploy
```

### 1.3 Create App Runner ECR access role

```powershell
@"
{
  "Version":"2012-10-17",
  "Statement":[
    {"Effect":"Allow","Principal":{"Service":"build.apprunner.amazonaws.com"},"Action":"sts:AssumeRole"}
  ]
}
"@ | Set-Content apprunner-ecr-trust-policy.json

aws iam create-role --role-name AppRunnerECRAccessRole --assume-role-policy-document file://apprunner-ecr-trust-policy.json
aws iam attach-role-policy --role-name AppRunnerECRAccessRole --policy-arn arn:aws:iam::aws:policy/service-role/AWSAppRunnerServicePolicyForECRAccess
```

### 1.4 Create App Runner instance role (for runtime secret access)

```powershell
@"
{
  "Version":"2012-10-17",
  "Statement":[
    {"Effect":"Allow","Principal":{"Service":"tasks.apprunner.amazonaws.com"},"Action":"sts:AssumeRole"}
  ]
}
"@ | Set-Content apprunner-instance-trust.json

aws iam create-role --role-name AppRunnerInstanceRoleMedibot --assume-role-policy-document file://apprunner-instance-trust.json
```

### 1.5 Create/update Gemini API key in Secrets Manager

```powershell
aws secretsmanager create-secret --name medibot/gemini_api_key --secret-string "YOUR_REAL_GEMINI_KEY" --region us-east-1 --profile medibot-deploy
```

If secret exists:

```powershell
aws secretsmanager put-secret-value --secret-id medibot/gemini_api_key --secret-string "YOUR_REAL_GEMINI_KEY" --region us-east-1 --profile medibot-deploy
```

### 1.6 Allow instance role to read that secret (critical)

```powershell
$SECRET_ARN="arn:aws:secretsmanager:us-east-1:502121868115:secret:medibot/gemini_api_key-BVDzsT"

@"
{
  "Version":"2012-10-17",
  "Statement":[
    {
      "Effect":"Allow",
      "Action":["secretsmanager:GetSecretValue","secretsmanager:DescribeSecret"],
      "Resource":"$SECRET_ARN"
    }
  ]
}
"@ | Set-Content apprunner-instance-secret-policy.json

aws iam put-role-policy --role-name AppRunnerInstanceRoleMedibot --policy-name ReadGeminiSecret --policy-document file://apprunner-instance-secret-policy.json
```

### 1.7 Ensure deploy user permissions

Deploy user needs at minimum:

- `apprunner:CreateService`, `UpdateService`, `StartDeployment`, `DescribeService`, `ListServices`, `ListOperations`, `DeleteService`
- `ecr:*` push/pull operations
- `iam:GetRole`, `iam:PassRole` for:
  - `AppRunnerECRAccessRole`
  - `AppRunnerInstanceRoleMedibot`
- `iam:CreateServiceLinkedRole` for `apprunner.amazonaws.com` (first service create)
- `logs:*read` for troubleshooting
- `secretsmanager:*` used in deployment flow

---

## 2) First Backend Deployment (AWS App Runner)

```powershell
$PROFILE="medibot-deploy"
$AWS_REGION="us-east-1"
$APP_NAME="medibot-backend"
$ECR_REPO="medibot-backend"
$IMAGE_TAG="latest"

cd C:\Users\ishit\Devlopment\Medibot

$AWS_ACCOUNT_ID=(aws sts get-caller-identity --query Account --output text --profile $PROFILE).Trim()
aws ecr create-repository --repository-name $ECR_REPO --region $AWS_REGION --profile $PROFILE
aws ecr get-login-password --region $AWS_REGION --profile $PROFILE | docker login --username AWS --password-stdin "$AWS_ACCOUNT_ID.dkr.ecr.$AWS_REGION.amazonaws.com"

docker build -t "${ECR_REPO}:${IMAGE_TAG}" .
docker tag "${ECR_REPO}:${IMAGE_TAG}" "${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${ECR_REPO}:${IMAGE_TAG}"
docker push "${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com/${ECR_REPO}:${IMAGE_TAG}"
```

Generate `apprunner-service.json` using `ConvertTo-Json` so ARN values remain strings:

- Include `SourceConfiguration.ImageRepository.ImageIdentifier`
- Include `RuntimeEnvironmentSecrets.GEMINI_API_KEY`
- Include top-level `InstanceConfiguration.InstanceRoleArn`

Create service:

```powershell
aws apprunner create-service --cli-input-json file://apprunner-service.json --region $AWS_REGION --profile $PROFILE
```

---

## 3) Backend Verify

```powershell
$PROFILE="medibot-deploy"
$AWS_REGION="us-east-1"
$APP_RUNNER_SERVICE_ARN = aws apprunner list-services --region $AWS_REGION --query "ServiceSummaryList[?ServiceName=='medibot-backend'].ServiceArn | [0]" --output text --profile $PROFILE
aws apprunner describe-service --service-arn $APP_RUNNER_SERVICE_ARN --region $AWS_REGION --profile $PROFILE --query "Service.Status"
```

```powershell
$SERVICE_URL = (aws apprunner describe-service --service-arn $APP_RUNNER_SERVICE_ARN --region $AWS_REGION --query "Service.ServiceUrl" --output text --profile $PROFILE).Trim()
Invoke-RestMethod -Uri ("https://{0}/health" -f $SERVICE_URL) -Method Get
```

```powershell
$headers = @{
  "Content-Type" = "application/json"
  "Authorization" = "Bearer your_api_auth_token"
}
$body = @{ query = "I have fever and cough"; thread_id = "aws_test_1" } | ConvertTo-Json
Invoke-RestMethod -Uri ("https://{0}/predict" -f $SERVICE_URL) -Method Post -Headers $headers -Body $body
```

---

## 4) Frontend Deployment (Hugging Face Docker Space)

### 4.1 Create Space

```powershell
huggingface-cli repo create medibot-ui --repo-type space --space_sdk docker
```

### 4.2 Clone and prepare Space repo

```powershell
git clone https://huggingface.co/spaces/<hf_username>/medibot-ui .deploy_hf_ui_docker
cd .deploy_hf_ui_docker
```

Copy:

- `frontend_streamlit/app.py` -> `app.py`
- `frontend_streamlit/requirements.txt` -> `requirements.txt`

Use this `Dockerfile`:

```dockerfile
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV PIP_NO_CACHE_DIR=1
WORKDIR /app
COPY requirements.txt /app/requirements.txt
RUN pip install --upgrade pip && pip install -r /app/requirements.txt
COPY app.py /app/app.py
EXPOSE 7860
CMD ["streamlit", "run", "app.py", "--server.address=0.0.0.0", "--server.port=7860"]
```

Push:

```cmd
git add .
git commit -m "Deploy UI"
git push
```

Set Space variables/secrets:

- `MEDIBOT_BACKEND_URL=https://<aws-apprunner-url>`
- `MEDIBOT_API_TOKEN=<api_auth_token>` (if backend auth enabled)

---

## 5) Day-2 Operations (Future Updates)

### 5.1 Backend updates (recommended command)

```powershell
cd C:\Users\ishit\Devlopment\Medibot
powershell -ExecutionPolicy Bypass -File .\scripts\deploy.ps1 -Profile medibot-deploy -Region us-east-1 -ServiceName medibot-backend -EcrRepository medibot-backend
```

Verify:

```powershell
powershell -ExecutionPolicy Bypass -File .\scripts\verify.ps1 -Profile medibot-deploy -Region us-east-1 -ServiceName medibot-backend -ApiToken "your_api_auth_token"
```

### 5.2 Frontend updates

```cmd
cd C:\Users\ishit\Devlopment\Medibot\.deploy_hf_ui_docker
copy ..\frontend_streamlit\app.py app.py /Y
copy ..\frontend_streamlit\requirements.txt requirements.txt /Y
git add .
git commit -m "Update UI"
git push
```

---

## 6) Troubleshooting Log (What Failed and Fixes)

1. Docker tag PowerShell parse error with `:`  
Fix: use `"${ECR_REPO}:${IMAGE_TAG}"`.

2. App Runner `imageIdentifier` invalid (missing repo/tag)  
Fix: regenerate JSON with object + `ConvertTo-Json`.

3. `RuntimeEnvironmentSecrets` requires instance role  
Fix: add top-level `InstanceConfiguration.InstanceRoleArn`.

4. `InstanceRoleArn` became `{}`  
Fix: ensure string ARN, not object.

5. `iam:PassRole` and `iam:GetRole` denied  
Fix: grant for both App Runner roles.

6. `iam:CreateServiceLinkedRole` denied  
Fix: allow creation for service name `apprunner.amazonaws.com`.

7. `CREATE_FAILED` with no status reason  
Fix: inspect CloudWatch logs and found secret access denied.

8. Secret retrieval access denied  
Fix: add `secretsmanager:GetSecretValue` on exact secret ARN to `AppRunnerInstanceRoleMedibot`.

9. Hugging Face Dockerfile parse errors  
Fix: valid Linux Dockerfile syntax (separate `ENV` lines).

---

## 7) Security Notes

- Keep `GEMINI_API_KEY` only in AWS Secrets Manager.
- If backend is public, protect `/predict` with `API_AUTH_TOKEN`.
- Do not hardcode tokens in repo.
## 8) Below are links

https://huggingface.co/spaces/prahlad4085/medibot-ui
https://dtkb9jah6z.us-east-1.awsapprunner.com
