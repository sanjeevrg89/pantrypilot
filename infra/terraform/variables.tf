variable "project_id" {
  description = "Google Cloud project ID where PantryPilot will be deployed."
  type        = string
}

variable "region" {
  description = "Google Cloud region for Cloud Run and Artifact Registry."
  type        = string
  default     = "us-central1"
}

variable "service_name" {
  description = "Cloud Run service name."
  type        = string
  default     = "pantrypilot"
}

variable "environment" {
  description = "Deployment environment label (e.g. staging, production)."
  type        = string
  default     = "staging"
}

variable "container_image" {
  description = "Full Artifact Registry container image URI to deploy."
  type        = string
}

variable "default_model" {
  description = "Gemini model identifier used by PantryPilot agents."
  type        = string
  default     = "gemini-2.5-flash"
}

variable "min_instance_count" {
  description = "Minimum number of warm Cloud Run instances (0 enables scale-to-zero)."
  type        = number
  default     = 0
}

variable "max_instance_count" {
  description = "Maximum number of Cloud Run instances."
  type        = number
  default     = 5
}

variable "allow_unauthenticated" {
  description = "Whether to allow public unauthenticated HTTPS invocations (default false for security)."
  type        = bool
  default     = false
}

variable "enable_web_ui" {
  description = "Expose the ADK Web UI in the deployed Cloud Run container."
  type        = bool
  default     = false
}

variable "hitl_order_threshold_usd" {
  description = "Synthetic grocery order threshold (USD) requiring human-in-the-loop confirmation."
  type        = number
  default     = 35
}
