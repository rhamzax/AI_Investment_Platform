// CI pipeline: triggered by a push to main (GitHub webhook).
// Stages so far: Build, Test. Next: Docker build, Docker push.
pipeline {
  agent any

  options {
    timeout(time: 45, unit: 'MINUTES')    // kill hung builds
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

    stage('Test') {
      // Backend secrets: only this stage needs them (backend/.env isn't in git).
      environment {
        SUPABASE_URL          = credentials('supabase-url')
        SUPABASE_SECRET_KEY   = credentials('supabase-secret-key')
        GEMINI_API_KEY        = credentials('gemini-api-key')
        FRED_API_KEY          = credentials('fred-api-key')
        FINNHUB_API_KEY       = credentials('finnhub-api-key')
        ALPHA_VANTAGE_API_KEY = credentials('alpha-vantage-api-key')
        SEC_EDGAR_USER_AGENT  = credentials('sec-edgar-user-agent')
      }
      steps {
        // Starts backend (:8000) + frontend (:3000), runs pytest headless, stops both.
        bat 'powershell -NoProfile -ExecutionPolicy Bypass -File jenkins\\run-selenium.ps1'
      }
      post {
        always {
          // Server output, downloadable from the build page (useful when a test fails).
          archiveArtifacts artifacts: 'logs/*.log, logs/*.png', allowEmptyArchive: true
        }
      }
    }
  }
}
