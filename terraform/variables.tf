variable "alert_email" {
  description = "Receives failure alerts. AWS sends a confirmation link first."
  type        = string
  sensitive   = true
}
