# Website: Amplify Hosting, Next.js server rendering, built from one branch.
# Needs Amplify to support this Next.js version (16). Unchecked: see docs/HOSTING.md.

resource "aws_amplify_app" "web" {
  name         = "agentum-web"
  repository   = var.repo_url
  access_token = var.github_token
  platform     = "WEB_COMPUTE"

  enable_auto_branch_creation = false
  enable_branch_auto_build    = true
  enable_branch_auto_deletion = false

  environment_variables = {
    AMPLIFY_MONOREPO_APP_ROOT            = "ai_investment_platform"
    NEXT_TELEMETRY_DISABLED              = "1"
    NEXT_PUBLIC_SUPABASE_URL             = var.supabase_url
    NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY = var.supabase_publishable_key
    NEXT_PUBLIC_TRIGGER_API_URL          = "https://${aws_cloudfront_distribution.api.domain_name}"
  }

  build_spec = <<-YAML
    version: 1
    applications:
      - appRoot: ai_investment_platform
        frontend:
          phases:
            preBuild:
              commands:
                - nvm install 22.12.0
                - nvm use 22.12.0
                - npm ci
            build:
              commands:
                - npm run build
          artifacts:
            baseDirectory: .next
            files:
              - '**/*'
          cache:
            paths:
              - node_modules/**/*
              - .next/cache/**/*
  YAML
}

resource "aws_amplify_branch" "site" {
  app_id            = aws_amplify_app.web.id
  branch_name       = var.deploy_branch
  framework         = "Next.js - SSR"
  stage             = "PRODUCTION"
  enable_auto_build = true
}
