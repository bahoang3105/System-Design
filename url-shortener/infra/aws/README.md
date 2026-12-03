# AWS PostgreSQL

Terraform creates a private VPC, two isolated subnets in different AZs, and an
encrypted RDS PostgreSQL Multi-AZ instance with backups and a managed admin secret.
The standby supports failover, not application reads.

**Costs apply:** two database instances, storage, backups, and Secrets Manager.
No Redis, ECS tasks, NAT gateways, application users, or SQL tables are created.

## Configure

Requires Terraform 1.10+, AWS CLI, and an authenticated AWS profile with deployment
permissions. Run commands from this directory.

```powershell
aws sso login --profile your-profile
$env:AWS_PROFILE = 'your-profile'
aws sts get-caller-identity
Copy-Item terraform.tfvars.example terraform.tfvars
Copy-Item backend.hcl.example backend.hcl
```

Set your real account ID and region in `terraform.tfvars`. Confirm the engine
version and instance class support Multi-AZ in that region:

```powershell
aws rds describe-orderable-db-instance-options --engine postgres --db-instance-class db.t4g.small --region us-east-1 --query "OrderableDBInstanceOptions[?MultiAZCapable].[EngineVersion,DBInstanceClass]" --output table
```

Set `backend.hcl` to an **existing private, encrypted, versioned S3 state bucket**.
Use a distinct key per environment. The deployment identity needs state access
and permission to create/delete the associated `.tflock` object. State bucket
bootstrap is separate from this stack. Never commit state, plans, or credentials.

## Validate and provision

```powershell
terraform init -backend-config=backend.hcl
terraform fmt -check
terraform validate
terraform test
terraform plan -out=tfplan
```

Tests use a mocked AWS provider: no credentials or real AWS resources are used by
the tests themselves. Review the real plan and expected costs before provisioning:

```powershell
terraform apply tfplan
terraform output
```

For offline validation without configuring the backend, use
`terraform init -backend=false`, then `terraform validate` and `terraform test`.
Commit `.terraform.lock.hcl` to share provider versions.

## Access and next step

The database has no public access. A future migration task can use the exported
migration security group; it currently permits only PostgreSQL traffic.
Add task execution, HTTPS egress, and NAT or AWS VPC endpoints before running it.
Bootstrap migration/application roles using the admin secret, then run the
shared [SQL migrations](../../backend/src/db/migrations) with a migration role.
Use TLS with certificate verification and the AWS RDS CA bundle.

RDS-managed master passwords currently prevent creating PostgreSQL read replicas;
revisit that choice before adding read replicas or cross-region replication.
See [AWS limitations](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/rds-secrets-manager.html).

## Teardown

Set `deletion_protection = false` and a unique `final_snapshot_identifier` in
`terraform.tfvars`, then run `terraform apply` before `terraform destroy`.
Final snapshots and retained automated backups can continue to incur charges.
