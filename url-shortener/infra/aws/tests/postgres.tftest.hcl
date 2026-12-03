mock_provider "aws" {
  mock_data "aws_availability_zones" {
    defaults = {
      names = ["us-east-1a", "us-east-1b"]
    }
  }

  mock_resource "aws_db_instance" {
    defaults = {
      address = "postgres.example.internal"
      master_user_secret = [{
        secret_arn    = "arn:aws:secretsmanager:us-east-1:123456789012:secret:postgres-test"
        kms_key_id    = "arn:aws:kms:us-east-1:123456789012:key/00000000-0000-0000-0000-000000000000"
        secret_status = "active"
      }]
    }
  }
}

variables {
  aws_account_id = "123456789012"
  aws_region     = "us-east-1"
}

run "private_multi_az_database" {
  command = apply

  assert {
    condition = (
      aws_db_instance.postgres.multi_az &&
      !aws_db_instance.postgres.publicly_accessible &&
      aws_db_instance.postgres.storage_encrypted &&
      aws_db_instance.postgres.deletion_protection &&
      !aws_db_instance.postgres.skip_final_snapshot &&
      aws_db_instance.postgres.backup_retention_period > 0
    )
    error_message = "PostgreSQL must retain availability, privacy, encryption, and recovery safeguards."
  }

  assert {
    condition = (
      length(distinct(aws_subnet.database[*].availability_zone)) == 2 &&
      length(aws_route_table.database.route) == 0 &&
      alltrue([for subnet in aws_subnet.database : !subnet.map_public_ip_on_launch]) &&
      toset(aws_db_subnet_group.postgres.subnet_ids) == toset(aws_subnet.database[*].id) &&
      alltrue([
        for association in aws_route_table_association.database :
        association.route_table_id == aws_route_table.database.id
      ])
    )
    error_message = "The database must use isolated subnets spanning two availability zones."
  }

  assert {
    condition = (
      aws_vpc_security_group_ingress_rule.migration_to_database.security_group_id == aws_security_group.database.id &&
      aws_vpc_security_group_ingress_rule.migration_to_database.referenced_security_group_id == aws_security_group.migration.id &&
      aws_vpc_security_group_ingress_rule.migration_to_database.from_port == aws_db_instance.postgres.port &&
      aws_vpc_security_group_ingress_rule.migration_to_database.to_port == aws_db_instance.postgres.port &&
      aws_vpc_security_group_egress_rule.migration_to_database.referenced_security_group_id == aws_security_group.database.id
    )
    error_message = "PostgreSQL must allow migration access through security-group references, not public CIDRs."
  }

  assert {
    condition = (
      aws_db_instance.postgres.manage_master_user_password &&
      aws_db_instance.postgres.parameter_group_name == aws_db_parameter_group.postgres.name &&
      anytrue([
        for parameter in aws_db_parameter_group.postgres.parameter :
        parameter.name == "rds.force_ssl" && parameter.value == "1"
      ]) &&
      output.postgres_admin_secret_arn == "arn:aws:secretsmanager:us-east-1:123456789012:secret:postgres-test"
    )
    error_message = "RDS must manage the password and require TLS without exposing the password as an output."
  }
}

run "intentional_teardown_configuration" {
  command = apply

  variables {
    deletion_protection       = false
    final_snapshot_identifier = "url-shortener-dev-final-unique"
  }

  assert {
    condition = (
      !aws_db_instance.postgres.deletion_protection &&
      !aws_db_instance.postgres.skip_final_snapshot &&
      aws_db_instance.postgres.final_snapshot_identifier == "url-shortener-dev-final-unique"
    )
    error_message = "Intentional teardown must still require the selected final snapshot."
  }
}
