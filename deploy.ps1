
# ==========================================
# HiiAi WorkerNode Deployment
# Environment: DEV
# Region: Mumbai
# ==========================================

$ErrorActionPreference = "Stop"

# Configuration
$Project = "hiiai-dev-1"
$Region = "asia-south1"
$Repository = "hii-repo"
$Service = "hiiai-one-backend-worker"

$ServiceAccount = "hiiai-worker-sa@hiiai-dev-1.iam.gserviceaccount.com"

$Image = "${Region}-docker.pkg.dev/${Project}/${Repository}/backend-worker:latest"

Push-Location $PSScriptRoot

try {
    Write-Host "================================"
    Write-Host "HiiAi WorkerNode Deployment"
    Write-Host "Project: $Project"
    Write-Host "Region: $Region"
    Write-Host "Image: $Image"
    Write-Host "================================"

    # STEP 1: Build Docker Image
    Write-Host "Building WorkerNode container..."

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
    Write-Host "Deploying WorkerNode to Mumbai..."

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
    Write-Host "Deployment completed successfully!"
    Write-Host "================================"

    gcloud run services describe $Service `
      --project=$Project `
      --region=$Region `
      --format="value(status.url)"
}
finally {
    Pop-Location
}
