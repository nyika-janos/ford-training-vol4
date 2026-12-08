# Cloud Shell / Bash. A repo gyökeréből használd: source 01-setup/env.sh
export PROJECT_ID="${PROJECT_ID:-$(gcloud config get-value project 2>/dev/null)}"
export TRAINING_USER="${TRAINING_USER:-janos}"
export REGION="${REGION:-europe-west4}"
if [[ ! "$TRAINING_USER" =~ ^[a-z][a-z0-9]{0,15}$ || -z "$PROJECT_ID" || "$PROJECT_ID" == "(unset)" ]]; then
  echo "Állítsd be a PROJECT_ID-t és egy rövid, kisbetűs TRAINING_USER nevet." >&2
  return 1
fi
export BUCKET="${BUCKET:-$PROJECT_ID-vol4-$TRAINING_USER}"
export AR="vol4-images-$TRAINING_USER"
export IMAGE_ROOT="$REGION-docker.pkg.dev/$PROJECT_ID/$AR"
export WORKFLOW="vol4-monthly-$TRAINING_USER"
export DF_REPO="vol4-dataform-$TRAINING_USER"
export DF_WS="vol4-workspace-$TRAINING_USER"
export IMPORT_JOB="vol4-import-$TRAINING_USER"
export EXPORT_JOB="vol4-export-$TRAINING_USER"
export IMPORT_SA="$IMPORT_JOB@$PROJECT_ID.iam.gserviceaccount.com"
export EXPORT_SA="$EXPORT_JOB@$PROJECT_ID.iam.gserviceaccount.com"
export DF_SA="vol4-df-$TRAINING_USER@$PROJECT_ID.iam.gserviceaccount.com"
export WF_SA="vol4-wf-$TRAINING_USER@$PROJECT_ID.iam.gserviceaccount.com"
export MONTH="2026-01"
