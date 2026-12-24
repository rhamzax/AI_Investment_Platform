# HOSTING on Amazon: Amplify (website), Lightsail (API), CloudFront (HTTPS for the API),
# a budget alarm. See docs/HOSTING.md.
#
# Not the old server. terraform/main.tf (one folder up) only destroys the old EC2 server and
# its state is in Jenkins. This folder has its own state in S3 (made by terraform/bootstrap/)
# and shares nothing with it. Never run `terraform destroy` here to "clean up" the old server.
#
# Start with:  terraform init -backend-config="bucket=<state_bucket from terraform/bootstrap>"
# Values are passed as TF_VAR_* environment variables, never in a file in the repo.
terraform {
  required_version = ">= 1.10.0, < 2.0.0"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.20"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.7"
    }
  }

  # bucket comes from -backend-config (backend blocks cannot use variables).
  backend "s3" {
    key          = "hosting/terraform.tfstate"
    region       = "us-east-2"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = { app = "agentum", managed-by = "terraform-hosting" }
  }
}

variable "region" {
  type    = string
  default = "us-east-2"
}

variable "repo_url" {
  description = "HTTPS address of the GitHub repo, e.g. https://github.com/<you>/<repo>"
  type        = string
}

variable "deploy_branch" {
  description = "The one branch that updates both website and API when pushed. Never main."
  type        = string
  default     = "v2"
  validation {
    condition     = var.deploy_branch != "main"
    error_message = "main deploys the old pipeline; host a different branch."
  }
}

variable "github_token" {
  description = "Fine-grained GitHub token, read-only on this one repo. Lets Amplify watch the branch. It ends up in the state (private, encrypted); see docs/HOSTING.md."
  type        = string
  sensitive   = true
}

variable "supabase_url" {
  description = "Public Supabase address (already shipped to every browser)."
  type        = string
}

variable "supabase_publishable_key" {
  description = "Supabase PUBLISHABLE key only (already shipped to every browser). Never the secret key."
  type        = string
}

variable "alert_email" {
  description = "Where the budget alarm is sent."
  type        = string
}

variable "budget_usd" {
  type    = number
  default = 20
}

output "website_address" {
  value = "https://${aws_amplify_branch.site.branch_name}.${aws_amplify_app.web.default_domain}"
}

output "api_address" {
  value = "https://${aws_cloudfront_distribution.api.domain_name}"
}

output "server_ip" {
  value = aws_lightsail_static_ip.api.ip_address
}

# Typed once on the server by `sudo agentum-set-secrets`. Gate value, not a data key; it is in state.
output "origin_gate" {
  value     = random_password.gate.result
  sensitive = true
}

resource "aws_budgets_budget" "monthly" {
  name         = "agentum-monthly"
  budget_type  = "COST"
  limit_amount = tostring(var.budget_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 80
    threshold_type             = "PERCENTAGE"
    notification_type          = "ACTUAL"
    subscriber_email_addresses = [var.alert_email]
  }

  notification {
    comparison_operator        = "GREATER_THAN"
    threshold                  = 100
    threshold_type             = "PERCENTAGE"
    notification_type          = "FORECASTED"
    subscriber_email_addresses = [var.alert_email]
  }
}
