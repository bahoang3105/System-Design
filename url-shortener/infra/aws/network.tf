locals {
  name          = "url-shortener-${var.environment}"
  postgres_port = 5432
  vpc_cidr      = "10.42.0.0/16"
  database_subnet_cidrs = [
    "10.42.10.0/24",
    "10.42.20.0/24",
  ]
}

data "aws_availability_zones" "available" {
  state = "available"

  filter {
    name   = "zone-type"
    values = ["availability-zone"]
  }

  lifecycle {
    postcondition {
      condition     = length(self.names) >= length(local.database_subnet_cidrs)
      error_message = "The selected region must expose at least two availability zones."
    }
  }
}

resource "aws_vpc" "main" {
  cidr_block           = local.vpc_cidr
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = { Name = local.name }
}

resource "aws_subnet" "database" {
  count = length(local.database_subnet_cidrs)

  vpc_id                  = aws_vpc.main.id
  cidr_block              = local.database_subnet_cidrs[count.index]
  availability_zone       = data.aws_availability_zones.available.names[count.index]
  map_public_ip_on_launch = false

  tags = { Name = "${local.name}-database-${count.index + 1}" }
}

resource "aws_route_table" "database" {
  vpc_id = aws_vpc.main.id

  tags = { Name = "${local.name}-database-isolated" }
}

resource "aws_route_table_association" "database" {
  count = length(local.database_subnet_cidrs)

  subnet_id      = aws_subnet.database[count.index].id
  route_table_id = aws_route_table.database.id
}

resource "aws_security_group" "database" {
  name_prefix = "${local.name}-database-"
  description = "PostgreSQL access from approved migration tasks only."
  vpc_id      = aws_vpc.main.id

  tags = { Name = "${local.name}-database" }
}

resource "aws_security_group" "migration" {
  name_prefix = "${local.name}-migration-"
  description = "Attach to a future migration task; no inbound connections."
  vpc_id      = aws_vpc.main.id

  tags = { Name = "${local.name}-migration" }
}

resource "aws_vpc_security_group_ingress_rule" "migration_to_database" {
  security_group_id            = aws_security_group.database.id
  referenced_security_group_id = aws_security_group.migration.id
  ip_protocol                  = "tcp"
  from_port                    = local.postgres_port
  to_port                      = local.postgres_port
}

resource "aws_vpc_security_group_egress_rule" "migration_to_database" {
  security_group_id            = aws_security_group.migration.id
  referenced_security_group_id = aws_security_group.database.id
  ip_protocol                  = "tcp"
  from_port                    = local.postgres_port
  to_port                      = local.postgres_port
}