
# ==========================================
# HiiAi WorkerNode Deployment
# Environment: DEV - Worker Trial
# Region: Mumbai
# ==========================================

$ErrorActionPreference = "Stop"

# Configuration
$Project = "hiiai-dev-1"
$Region = "asia-south1"
$Repository = "hii-trial-repo"

# NEW Cloud Run Service
$Service = "hiiai-trial-backend-worker"

$ServiceAccount = "hiiai-worker-sa@hiiai-dev-1.iam.gserviceaccount.com"

# Separate image for Worker Trial deployment
$Image = "${Region}-docker.pkg.dev/${Project}/${Repository}/backend-worker-trial:latest"

Push-Location $PSScriptRoot

try {
    Write-Host "================================"
    Write-Host "HiiAi WorkerNode Trial Deployment"
    Write-Host "Project: $Project"
    Write-Host "Region: $Region"
    Write-Host "Service: $Service"
    Write-Host "Image: $Image"
    Write-Host "================================"

    # STEP 1: Build Docker Image
    Write-Host "Building WorkerNode Trial container..."

    gcloud builds submit . `
      --project=$Project `
      --region=$Region `
      --tag=$Image `
      --timeout=1200s

    if ($LASTEXITCODE -ne 0) {
        throw "Cloud Build failed."
    }

    Write-Host "Container build successful."

    # STEP 2: Deploy to Cloud Run
    Write-Host "Deploying WorkerNode Trial to Mumbai..."

    gcloud run deploy $Service `
      --project=$Project `
      --region=$Region `
      --image=$Image `
      --platform=managed `
      --service-account=$ServiceAccount `
      --port=8080 `
      --memory=4Gi `
      --cpu=2 `
      --concurrency=1 `
      --timeout=900 `
      --no-allow-unauthenticated

    if ($LASTEXITCODE -ne 0) {
        throw "Cloud Run deployment failed."
    }

    # STEP 3: Display deployment URL
    Write-Host "================================"
    Write-Host "Worker Node Trial deployed successfully!"
    Write-Host "================================"

    gcloud run services describe $Service `
      --project=$Project `
      --region=$Region `
      --format="value(status.url)"

    if ($LASTEXITCODE -ne 0) {
        throw "Failed to retrieve Cloud Run URL."
    }
}
finally {
    Pop-Location
}
