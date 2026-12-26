#!/usr/bin/env bash
# Build the image with Cloud Build and deploy it to Cloud Run (Step 8).
# Usage: PROJECT=<gcp project> REGION=us-central1 [SERVICE_CORS_ORIGINS=https://x.vercel.app] [SERVICE_MODE=shadow]
#   [DATABASE_URL_SECRET=<secret>] [GEMINI_API_KEY_SECRET=<secret>] [CLOUDSQL_INSTANCE=<project:region:name>] deploy/cloudrun.sh
set -euo pipefail
: "${PROJECT:?set PROJECT}" "${REGION:?set REGION}"
cd "$(git rev-parse --show-toplevel)"

image="${REGION}-docker.pkg.dev/${PROJECT}/cuad/service:$(git rev-parse --short HEAD)"
gcloud builds submit --project "$PROJECT" --region "$REGION" --tag "$image" .
digest="$(gcloud artifacts docker images describe "$image" --project "$PROJECT" --format='value(image_summary.digest)')"
echo "image ${image%%:*}@${digest}"

extra=()
secrets=()
[ -n "${DATABASE_URL_SECRET:-}" ] && secrets+=("DATABASE_URL=${DATABASE_URL_SECRET}:latest")
[ -n "${GEMINI_API_KEY_SECRET:-}" ] && secrets+=("GEMINI_API_KEY=${GEMINI_API_KEY_SECRET}:latest")
[ ${#secrets[@]} -gt 0 ] && extra+=(--set-secrets "$(IFS=,; echo "${secrets[*]}")")
[ -n "${CLOUDSQL_INSTANCE:-}" ] && extra+=(--add-cloudsql-instances "$CLOUDSQL_INSTANCE")
[ "${SERVICE_MODE:-local}" != local ] && extra+=(--no-cpu-throttling)

gcloud run deploy clause-review-api --project "$PROJECT" --region "$REGION" \
  --image "${image%%:*}@${digest}" \
  --cpu 2 --memory 8Gi --max-instances 3 --min-instances 0 --concurrency 4 --timeout 900 --cpu-boost \
  --allow-unauthenticated \
  --set-env-vars "^|^SERVICE_CORS_ORIGINS=${SERVICE_CORS_ORIGINS:-}|SERVICE_MODE=${SERVICE_MODE:-local}|SERVICE_LLM_TIMEOUT_S=${SERVICE_LLM_TIMEOUT_S:-60}" \
  ${extra[@]+"${extra[@]}"}
gcloud run services describe clause-review-api --project "$PROJECT" --region "$REGION" --format='value(status.url)'
