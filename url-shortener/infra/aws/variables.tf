variable "aws_account_id" {
  description = "AWS account allowed to receive this deployment."
  type        = string

  validation {
    condition     = can(regex("^[0-9]{12}$", var.aws_account_id))
    error_message = "Use a 12-digit AWS account ID."
  }
}

variable "aws_region" {
  description = "AWS region containing the database and both availability zones."
  type        = string
}

variable "environment" {
  description = "Short environment name used in resource identifiers."
  type        = string
  default     = "dev"

  validation {
    condition     = can(regex("^[a-z][a-z0-9]{0,11}$", var.environment))
    error_message = "Use 1-12 lowercase letters or digits, starting with a letter."
  }
}

variable "postgres_version" {
  description = "Supported PostgreSQL major version or full version; a major prefix allows automatic minor upgrades."
  type        = string
  default     = "17"

  validation {
    condition     = can(regex("^[0-9]+(\\.[0-9]+)*$", var.postgres_version))
    error_message = "Use a PostgreSQL version such as 17 or 17.6."
  }
}

variable "db_instance_class" {
  description = "RDS PostgreSQL instance class supporting Multi-AZ in the selected region."
  type        = string
  default     = "db.t4g.small"
}

variable "deletion_protection" {
  description = "Keep enabled except when intentionally preparing to destroy this database."
  type        = bool
  default     = true
}

variable "final_snapshot_identifier" {
  description = "Optional unique final snapshot name; defaults to url-shortener-<environment>-final."
  type        = string
  default     = null

  validation {
    condition = var.final_snapshot_identifier == null ? true : (
      can(regex("^[a-zA-Z][a-zA-Z0-9-]{0,254}$", var.final_snapshot_identifier)) &&
      !endswith(var.final_snapshot_identifier, "-") &&
      !strcontains(var.final_snapshot_identifier, "--")
    )
    error_message = "Use a snapshot name starting with a letter, with no trailing or consecutive hyphens."
  }
}