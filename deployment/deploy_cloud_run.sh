#!/usr/bin/env bash
# Deploy PantryPilot to Google Cloud Run using Vertex AI (no static API keys).
set -euo pipefail

: "${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT before deploying}"
REGION="${GOOGLE_CLOUD_LOCATION:-us-central1}"
SERVICE_NAME="${SERVICE_NAME:-pantrypilot}"
ARTIFACT_REPO="${ARTIFACT_REPO:-pantrypilot}"
IMAGE_TAG="${IMAGE_TAG:-$(git rev-parse --short HEAD 2>/dev/null || date +%Y%m%d%H%M%S)}"
IMAGE_URI="${REGION}-docker.pkg.dev/${GOOGLE_CLOUD_PROJECT}/${ARTIFACT_REPO}/${SERVICE_NAME}:${IMAGE_TAG}"

echo "Building and submitting ${IMAGE_URI}..."
gcloud builds submit --project "${GOOGLE_CLOUD_PROJECT}" --tag "${IMAGE_URI}" .

echo "Deploying ${SERVICE_NAME} to Cloud Run (${REGION})..."
gcloud run deploy "${SERVICE_NAME}" \
  --project "${GOOGLE_CLOUD_PROJECT}" \
  --region "${REGION}" \
  --image "${IMAGE_URI}" \
  --platform managed \
  --no-allow-unauthenticated \
  --set-env-vars "GOOGLE_GENAI_USE_VERTEXAI=TRUE,GOOGLE_CLOUD_PROJECT=${GOOGLE_CLOUD_PROJECT},GOOGLE_CLOUD_LOCATION=${REGION},PANTRYPILOT_ENV=production,PANTRYPILOT_OTEL_EXPORTER=gcp_trace,PANTRYPILOT_LOG_FORMAT=json,PANTRYPILOT_ENABLE_WEB_UI=false"
