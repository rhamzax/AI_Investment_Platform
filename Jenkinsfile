// CI/CD pipeline: triggered by a push to main (GitHub webhook).
// Stages: Build -> Test -> Docker Build -> Docker Push -> Terraform (EC2) ->
// Ansible (Docker + k3s) -> Run Container -> Kubernetes. A failing stage stops
// the pipeline, so only builds whose tests pass get pushed and deployed.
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

    stage('Docker Build') {
      environment {
        // "Username with password" credential: sets DOCKERHUB_USR / DOCKERHUB_PSW.
        // Scoped to the Docker stages so earlier stages never see the password.
        DOCKERHUB = credentials('dockerhub')
        // The deployed frontend calls the backend container on the EC2 server
        // (the Test stage keeps using its own localhost backend).
        // shortcut: the server's current IP; update it if the server is recreated.
        NEXT_PUBLIC_TRIGGER_API_URL = 'http://3.23.129.7:8000'
      }
      steps {
        // Fails fast with a clear message if Docker Desktop isn't running.
        bat 'docker version'
        dir('ai_investment_platform') {
          // "--build-arg NAME" (no value) reads NAME from the environment, so the
          // values never appear on the command line or in the console log.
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
        script {
          // Read by the deploy stages; the server pulls these tags from Docker Hub.
          env.FULL_IMAGE = "${DOCKERHUB_USR}/${IMAGE_NAME}:${BUILD_NUMBER}"
          env.BACKEND_IMAGE = "${DOCKERHUB_USR}/${IMAGE_NAME}-backend:${BUILD_NUMBER}"
        }
      }
      post {
        always {
          bat 'docker logout'
          // Free disk space: the pushed tags live on Docker Hub now.
          bat 'docker image rm %DOCKERHUB_USR%/%IMAGE_NAME%:%BUILD_NUMBER% %DOCKERHUB_USR%/%IMAGE_NAME%:latest %DOCKERHUB_USR%/%IMAGE_NAME%-backend:%BUILD_NUMBER% || exit 0'
        }
      }
    }

    stage('Terraform: Deploy Server') {
      environment {
        AWS_ACCESS_KEY_ID     = credentials('aws-access-key-id')
        AWS_SECRET_ACCESS_KEY = credentials('aws-secret-access-key')
      }
      steps {
        dir('terraform') {
          bat 'terraform version'
          bat 'terraform init -input=false -no-color'
          // Local state in the workspace: reruns find the existing server and change nothing.
          bat 'terraform apply -auto-approve -input=false -no-color'
          script {
            // "@" stops bat echoing the command into the captured output.
            env.SERVER_IP = bat(script: '@terraform output -raw public_ip', returnStdout: true).trim()
          }
        }
        echo "EC2 server public IP: ${env.SERVER_IP}"
      }
    }

    stage('Ansible: Configure Server') {
      steps {
        runAnsible('configure.yml')
      }
    }

    stage('Run Container') {
      // Backend API keys, written to a temporary env file for the server.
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
        script {
          try {
            bat 'powershell -NoProfile -ExecutionPolicy Bypass -File jenkins\\write-backend-env.ps1'
            runAnsible('run-container.yml')
          } finally {
            // Never leave the API keys lying in the workspace.
            bat 'del /F /Q ansible\\backend.env 2>nul & exit 0'
          }
        }
        echo "Container running at http://${env.SERVER_IP} (backend API at http://${env.SERVER_IP}:8000)"
      }
    }

    stage('Kubernetes Orchestration') {
      steps {
        runAnsible('deploy-automation.yml')
        echo "Kubernetes app at http://${env.SERVER_IP}:<NodePort shown in the services output above>"
      }
    }
  }
}

// Ansible doesn't run on Windows, so run it in a Linux container with the
// ansible/ folder mounted at /work. SERVER_IP and the image names are passed via -e.
// The SSH key (ansible/key.pem) is written by Terraform in stage 5.
def runAnsible(String playbook) {
  withEnv(["IMAGE=${env.FULL_IMAGE}"]) {
    bat "docker run --rm -v \"%WORKSPACE%\\ansible:/work\" -e SERVER_IP -e IMAGE -e BACKEND_IMAGE python:3.12-slim sh /work/run.sh ${playbook}"
  }
}
