// CI pipeline: triggered by a push to main (GitHub webhook).
// Stages so far: Build. Next: Selenium tests, Docker build, Docker push.
pipeline {
  agent any

  options {
    timeout(time: 30, unit: 'MINUTES')    // kill hung builds
    buildDiscarder(logRotator(numToKeepStr: '20'))
  }

  environment {
    // Next.js inlines NEXT_PUBLIC_* vars at build time, so they must be set here.
    // Credential IDs are created by jenkins/add-credentials.ps1.
    NEXT_PUBLIC_SUPABASE_URL             = credentials('supabase-url')
    NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY = credentials('supabase-publishable-key')
    NEXT_PUBLIC_TRIGGER_API_URL          = credentials('trigger-api-url')
    NEXT_TELEMETRY_DISABLED              = '1'
  }

  stages {
    stage('Build') {
      steps {
        dir('ai_investment_platform') {
          bat 'node --version && npm --version'
          bat 'npm ci'
          bat 'npm run build'
        }
      }
    }
  }
}
