# HTH Pack Contract: v1
#   control: amazon-ecr-1.1
#   guide: https://howtoharden.com/guides/amazon-ecr/
#   profile: L1
#   mode: mutating
#   requires: Terraform, hashicorp/aws provider, approved account and Region
# Source: https://registry.terraform.io/providers/hashicorp/aws/latest/docs/resources/ecr_repository
# For a new release repository only. Import/migrate existing state deliberately.
# HTH Guide Excerpt: begin new-release-repository
variable "release_repository_name" {
  description = "Approved name of the new private release repository."
  type        = string
}

variable "release_kms_key_arn" {
  description = "Approved regional customer-managed symmetric KMS key ARN."
  type        = string

  validation {
    condition     = can(regex("^arn:aws:kms:[a-z0-9-]+:[0-9]{12}:key/[a-zA-Z0-9-]+$", var.release_kms_key_arn))
    error_message = "Supply the commercial AWS KMS key ARN, not an alias."
  }
}

resource "aws_ecr_repository" "release" {
  name                 = var.release_repository_name
  image_tag_mutability = "IMMUTABLE"
  force_delete         = false

  encryption_configuration {
    encryption_type = "KMS"
    kms_key         = var.release_kms_key_arn
  }

  image_scanning_configuration {
    scan_on_push = true
  }

  lifecycle {
    prevent_destroy = true
  }
}
# HTH Guide Excerpt: end new-release-repository
