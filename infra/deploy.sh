#!/bin/bash
# ============================================================
# Argus one-command deploy script
# Deploys: backend API + Argus agent + three sample agents
# ============================================================
set -euo pipefail

PROJECT="${GOOGLE_CLOUD_PROJECT:?Set GOOGLE_CLOUD_PROJECT}"
REGION="${GOOGLE_CLOUD_LOCATION:-us-central1}"
REPO="gcr.io/${PROJECT}"

echo "==> Argus deploy → project=${PROJECT} region=${REGION}"

# 1. Enable required APIs (idempotent)
echo "--- Enabling GCP APIs ---"
gcloud services enable \
  run.googleapis.com \
  aiplatform.googleapis.com \
  secretmanager.googleapis.com \
  firestore.googleapis.com \
  cloudbuild.googleapis.com \
  --project="${PROJECT}"

# 2. Store secrets if they aren't there yet
echo "--- Secrets ---"
_upsert_secret() {
  local name=$1
  local value=$2
  if ! gcloud secrets describe "${name}" --project="${PROJECT}" &>/dev/null; then
    printf '%s' "${value}" | gcloud secrets create "${name}" \
      --data-file=- --project="${PROJECT}"
    echo "  created ${name}"
  else
    echo "  ${name} already exists — skipping"
  fi
}

_upsert_secret "DYNATRACE_API_TOKEN" "${DYNATRACE_API_TOKEN:?Set DYNATRACE_API_TOKEN}"
_upsert_secret "DYNATRACE_ENV_ID"    "${DYNATRACE_ENV_ID:?Set DYNATRACE_ENV_ID}"
_upsert_secret "GOOGLE_API_KEY"      "${GOOGLE_API_KEY:-}"

# 3. Build and push the Argus backend image
echo "--- Building Argus backend ---"
IMAGE="${REPO}/argus-backend:latest"
gcloud builds submit . \
  --tag="${IMAGE}" \
  --project="${PROJECT}"

# 4. Deploy Argus backend to Cloud Run
echo "--- Deploying Argus backend ---"
gcloud run deploy argus-backend \
  --image="${IMAGE}" \
  --platform=managed \
  --region="${REGION}" \
  --allow-unauthenticated \
  --set-secrets="DYNATRACE_API_TOKEN=DYNATRACE_API_TOKEN:latest,DYNATRACE_ENV_ID=DYNATRACE_ENV_ID:latest,GOOGLE_API_KEY=GOOGLE_API_KEY:latest" \
  --set-env-vars="GEMINI_MODEL=${GEMINI_MODEL:-gemini-2.5-pro},GOOGLE_CLOUD_PROJECT=${PROJECT},GOOGLE_CLOUD_LOCATION=${REGION}" \
  --project="${PROJECT}"

BACKEND_URL=$(gcloud run services describe argus-backend \
  --platform=managed --region="${REGION}" --project="${PROJECT}" \
  --format="value(status.url)")

echo ""
echo "================================================================"
echo "  Argus backend deployed: ${BACKEND_URL}"
echo "  Health check:           ${BACKEND_URL}/health"
echo "  API docs:               ${BACKEND_URL}/docs"
echo "================================================================"
