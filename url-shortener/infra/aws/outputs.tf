output "postgres_host" {
  description = "Private PostgreSQL endpoint; use certificate-verified TLS."
  value       = aws_db_instance.postgres.address
}

output "postgres_port" {
  value = aws_db_instance.postgres.port
}

output "postgres_database" {
  value = aws_db_instance.postgres.db_name
}

output "postgres_admin_secret_arn" {
  description = "Retrieve only for role bootstrap or administration, not application access."
  value       = aws_db_instance.postgres.master_user_secret[0].secret_arn
}

output "vpc_id" {
  value = aws_vpc.main.id
}

output "database_subnet_ids" {
  value = aws_subnet.database[*].id
}

output "database_security_group_id" {
  value = aws_security_group.database.id
}

output "migration_security_group_id" {
  description = "Allows PostgreSQL only; migration execution and AWS API access are not provisioned yet."
  value       = aws_security_group.migration.id
}