# HTH Pack Contract: v1
#   control: aws-iam-credential-broker-1.2
#   guide: https://howtoharden.com/guides/aws-iam-credential-broker/
#   profile: L1
#   mode: mutating
#   requires: Terraform, hashicorp/aws, an existing purpose-specific role
# Source: https://docs.aws.amazon.com/IAM/latest/UserGuide/credential-broker-security.html
# HTH Guide Excerpt: begin scoped-m2m-role
variable "workload_role_name" {
  description = "Existing dedicated same-account M2M IAM role name."
  type        = string
}

variable "broker_provider_arn" {
  description = "Exact commercial AWS ARN of the approved client-credentials provider."
  type        = string

  validation {
    condition     = can(regex("^arn:aws:credentialbroker:[a-z0-9-]+:[0-9]{12}:credentialproviderpool/[a-z0-9]{1,64}/credentialprovider/[a-z0-9]{1,64}$", var.broker_provider_arn))
    error_message = "Specify a single Credential Broker provider ARN without wildcards."
  }
}

variable "broker_client_secret_arn" {
  description = "Exact backing Secrets Manager ARN, not the secret value."
  type        = string

  validation {
    condition     = can(regex("^arn:aws:secretsmanager:[a-z0-9-]+:[0-9]{12}:secret:[A-Za-z0-9/_+=.@!-]+-[A-Za-z0-9]{6}$", var.broker_client_secret_arn))
    error_message = "Specify a full Secrets Manager secret ARN without wildcards."
  }
}

data "aws_caller_identity" "broker_policy" {}

resource "aws_iam_role_policy" "scoped_broker_m2m" {
  name = "hth-credential-broker-m2m"
  role = var.workload_role_name

  lifecycle {
    precondition {
      condition = (
        split(":", var.broker_provider_arn)[4] == data.aws_caller_identity.broker_policy.account_id &&
        split(":", var.broker_client_secret_arn)[4] == data.aws_caller_identity.broker_policy.account_id &&
        split(":", var.broker_provider_arn)[3] == split(":", var.broker_client_secret_arn)[3]
      )
      error_message = "This example requires one account and the same Region for provider and secret."
    }
  }

  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Sid      = "UseApprovedOAuthProvider"
      Effect   = "Allow"
      Action   = ["credentialbroker:GetOAuthToken"]
      Resource = var.broker_provider_arn
      }, {
      Sid      = "ReadBackingSecretOnlyThroughBroker"
      Effect   = "Allow"
      Action   = ["secretsmanager:GetSecretValue", "secretsmanager:DescribeSecret"]
      Resource = var.broker_client_secret_arn
      Condition = {
        "ForAnyValue:StringEquals" = {
          "aws:CalledVia" = ["credentialbroker.amazonaws.com"]
        }
      }
    }]
  })
}
# HTH Guide Excerpt: end scoped-m2m-role
