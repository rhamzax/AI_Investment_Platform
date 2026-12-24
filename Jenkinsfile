// CI pipeline: triggered by a push to main (GitHub webhook).
// Stages: Build -> Test -> Docker Build -> Docker Push. A failing stage stops the
// pipeline. Since M0-13 nothing here creates, changes or deletes anything on AWS
// (no Terraform, Ansible, server containers or Kubernetes); it only builds, tests
// and pushes images to Docker Hub. Nothing deploys the images yet.
pipeline {
  agent any

  options {
    timeout(time: 60, unit: 'MINUTES')    // kill hung builds
    buildDiscarder(logRotator(numToKeepStr: '20'))
  }

  environment {
    // Next.js inlines NEXT_PUBLIC_* vars at build time, so they must be set here.
    // Credential IDs are created by jenkins/add-credentials.ps1.
    NEXT_PUBLIC_SUPABASE_URL             = credentials('supabase-url')
    NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY = credentials('supabase-publishable-key')
    NEXT_PUBLIC_TRIGGER_API_URL          = credentials('trigger-api-url')
    NEXT_TELEMETRY_DISABLED              = '1'

    // Pushed to Docker Hub as <dockerhub username>/ai-investment-platform.
    IMAGE_NAME = 'ai-investment-platform'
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
        // Backend unit tests (pytest in backend/), then starts backend (:8000) + frontend (:3000),
        // runs the Selenium tests headless, stops both. A failing unit test fails the stage.
        bat 'powershell -NoProfile -ExecutionPolicy Bypass -File jenkins\\run-selenium.ps1'
      }
      post {
        always {
          // Server output, downloadable from the build page (useful when a test fails).
          archiveArtifacts artifacts: 'logs/*.log, logs/*.png', allowEmptyArchive: true
        }
      }
    }

    // Kept only because the images may be deployed to a managed host later
    // (docs/design/M0-13-terraform.md). Nothing uses them today: recommend removing
    // both Docker stages if that plan is dropped.
    stage('Docker Build') {
      environment {
        // "Username with password" credential: sets DOCKERHUB_USR / DOCKERHUB_PSW.
        // Scoped to the Docker stages so earlier stages never see the password.
        DOCKERHUB = credentials('dockerhub')
      }
      steps {
        // Fails fast with a clear message if Docker Desktop isn't running.
        bat 'docker version'
        dir('ai_investment_platform') {
          // "--build-arg NAME" (no value) reads NAME from the environment, so the
          // values never appear on the command line or in the console log.
          // The backend URL is the 'trigger-api-url' credential, so these images
          // point wherever that credential points (likely localhost).
          bat """
            docker build ^
              --build-arg NEXT_PUBLIC_SUPABASE_URL ^
              --build-arg NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY ^
              --build-arg NEXT_PUBLIC_TRIGGER_API_URL ^
              -t %DOCKERHUB_USR%/%IMAGE_NAME%:%BUILD_NUMBER% ^
              -t %DOCKERHUB_USR%/%IMAGE_NAME%:latest ^
              .
          """
        }
        // Backend API image: no secrets inside, they're passed at run time.
        bat 'docker build -t %DOCKERHUB_USR%/%IMAGE_NAME%-backend:%BUILD_NUMBER% backend'
      }
    }

    stage('Docker Push') {
      environment {
        DOCKERHUB = credentials('dockerhub')
      }
      steps {
        // Password goes in via stdin, never on the command line. PowerShell
        // rather than "echo |" so special characters in the password are safe.
        bat 'powershell -NoProfile -Command "$env:DOCKERHUB_PSW | docker login -u $env:DOCKERHUB_USR --password-stdin; exit $LASTEXITCODE"'
        bat 'docker push %DOCKERHUB_USR%/%IMAGE_NAME%:%BUILD_NUMBER%'
        bat 'docker push %DOCKERHUB_USR%/%IMAGE_NAME%:latest'
        bat 'docker push %DOCKERHUB_USR%/%IMAGE_NAME%-backend:%BUILD_NUMBER%'
      }
      post {
        always {
          bat 'docker logout'
          // Free disk space: the pushed tags live on Docker Hub now.
          bat 'docker image rm %DOCKERHUB_USR%/%IMAGE_NAME%:%BUILD_NUMBER% %DOCKERHUB_USR%/%IMAGE_NAME%:latest %DOCKERHUB_USR%/%IMAGE_NAME%-backend:%BUILD_NUMBER% || exit 0'
        }
      }
    }
  }
}
