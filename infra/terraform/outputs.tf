output "service_url" {
  description = "HTTPS URL of the deployed PantryPilot Cloud Run service."
  value       = google_cloud_run_v2_service.app.uri
}

output "artifact_registry_repository" {
  description = "Artifact Registry Docker repository path."
  value       = "${var.region}-docker.pkg.dev/${var.project_id}/${google_artifact_registry_repository.repo.repository_id}"
}

output "runtime_service_account_email" {
  description = "Email of the least-privilege runtime service account."
  value       = google_service_account.runtime.email
}

output "artifacts_bucket" {
  description = "GCS bucket storing exported meal-plan artifacts."
  value       = google_storage_bucket.artifacts.name
}
