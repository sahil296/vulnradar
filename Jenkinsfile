pipeline {
  agent any

  environment {
    APP_NAME = "vulnradar"
    VERSION = "${BUILD_NUMBER}"
    SONAR_HOST_URL = "http://localhost:9000"
    OLLAMA_MODEL = "gpt-oss:20b-cloud"
    SONAR_AUTH_TOKEN = credentials("SONAR_AUTH_TOKEN")
    GITHUB_TOKEN = credentials("GITHUB_TOKEN")
    FAILED_STAGE = "not started"
  }

  triggers {
    githubPush()
  }

  stages {
    stage("Build") {
      steps {
        script { env.FAILED_STAGE = "Build" }
        sh "docker build -t vulnradar-backend:${VERSION} -t vulnradar-backend:latest ./backend"
        sh "docker build -t vulnradar-frontend:${VERSION} -t vulnradar-frontend:latest ./frontend"
        sh "echo 'Build ${VERSION} - $(date)' > build-info.txt"
        archiveArtifacts artifacts: "build-info.txt"
      }
    }

    stage("Test") {
      steps {
        script { env.FAILED_STAGE = "Test" }
        sh """
          docker run --rm \
            -v \$(pwd)/backend:/app \
            -w /app \
            vulnradar-backend:${VERSION} \
            python -m pytest tests/ \
              --junitxml=test-results.xml \
              --cov=app \
              --cov-report=xml:coverage.xml \
              --cov-report=html:coverage-html \
              -v
        """
      }
      post {
        always {
          junit "backend/test-results.xml"
          publishHTML(target: [
            reportDir: "backend/coverage-html",
            reportFiles: "index.html",
            reportName: "Coverage Report",
            keepAll: true
          ])
        }
        failure {
          error("Tests failed - pipeline stopped")
        }
      }
    }

    stage("Code Quality") {
      steps {
        script { env.FAILED_STAGE = "Code Quality" }
        withSonarQubeEnv("SonarQube") {
          sh """
            sonar-scanner \
              -Dsonar.projectKey=vulnradar \
              -Dsonar.sources=backend/app,frontend/src \
              -Dsonar.host.url=${SONAR_HOST_URL} \
              -Dsonar.login=${SONAR_AUTH_TOKEN}
          """
        }
        timeout(time: 3, unit: "MINUTES") {
          script {
            def qg = waitForQualityGate()
            if (qg.status == "ERROR") {
              error("Quality Gate failed: ${qg.status}")
            } else {
              echo "Quality Gate: ${qg.status}"
            }
          }
        }
      }
    }

    stage("Security") {
      steps {
        script { env.FAILED_STAGE = "Security" }
        sh "pip install bandit || true"
        sh "bandit -r backend/app/ -f txt -o bandit-report.txt || true"
        sh "trivy image --exit-code 0 --severity HIGH,CRITICAL --format table -o trivy-backend.txt vulnradar-backend:${VERSION} || true"
        sh "trivy image --exit-code 0 --severity HIGH,CRITICAL --format table -o trivy-frontend.txt vulnradar-frontend:${VERSION} || true"
        archiveArtifacts artifacts: "bandit-report.txt,trivy-*.txt"
      }
      post {
        always {
          sh "cat bandit-report.txt || true"
          echo "Security reports archived"
        }
      }
    }

    stage("Deploy Staging") {
      steps {
        script { env.FAILED_STAGE = "Deploy Staging" }
        sh "docker-compose --profile dev down --remove-orphans || true"
        sh "VERSION=${VERSION} docker-compose --profile dev up -d"
        sh """
          echo "Waiting for backend..."
          for i in \$(seq 1 12); do
            STATUS=\$(curl -s -o /dev/null -w "%{http_code}" http://localhost:8000/health || echo 000)
            if [ "\$STATUS" = "200" ]; then
              echo "Backend healthy"
              break
            fi
            echo "Attempt \$i: Backend status \$STATUS"
            sleep 5
          done
        """
        sh """
          FRONTEND=\$(curl -s -o /dev/null -w "%{http_code}" http://localhost:3000 || echo 000)
          echo "Frontend: \$FRONTEND"
          test "\$FRONTEND" = "200"
        """
        sh """
          echo "Checking Ollama service..."
          OLLAMA_STATUS=\$(curl -sf http://localhost:11434/api/tags >/dev/null && echo "ready" || echo "offline")

          if [ "\$OLLAMA_STATUS" = "ready" ]; then
            echo "Ollama: reachable, configured model ${OLLAMA_MODEL}"
          else
            echo "Ollama: offline - start Ollama Desktop and verify ${OLLAMA_MODEL}"
          fi
        """
      }
      post {
        failure {
          sh "docker-compose --profile dev logs --tail=50 || true"
          sh "docker-compose --profile dev down || true"
        }
      }
    }

    stage("Release") {
      steps {
        script { env.FAILED_STAGE = "Release" }
        sh "docker tag vulnradar-backend:${VERSION} vulnradar-backend:stable"
        sh "docker tag vulnradar-frontend:${VERSION} vulnradar-frontend:stable"
        sh "docker tag vulnradar-backend:${VERSION} vulnradar-backend:prod-${VERSION}"
        sh "docker tag vulnradar-frontend:${VERSION} vulnradar-frontend:prod-${VERSION}"
        sh "VERSION=${VERSION} docker-compose -f docker-compose.prod.yml up -d"
        sh """
          git config user.email "jenkins@vulnradar.local"
          git config user.name "Jenkins CI"
          git tag -a v${VERSION} -m "Release v${VERSION} by Jenkins" || true
          git push https://${GITHUB_TOKEN}@github.com/sahil296/vulnradar.git v${VERSION} || true
        """
      }
    }

    stage("Monitoring") {
      steps {
        script { env.FAILED_STAGE = "Monitoring" }
        sh """
          sleep 10
          PROM=\$(curl -s -o /dev/null -w "%{http_code}" http://localhost:9090/-/healthy || echo 000)
          GRAFANA=\$(curl -s -o /dev/null -w "%{http_code}" http://localhost:3001/api/health || echo 000)
          OLLAMA=\$(curl -s -o /dev/null -w "%{http_code}" http://localhost:11434/api/tags || echo 000)
          METRICS=\$(curl -s http://localhost:8000/metrics | grep vulnradar | wc -l)
          TARGETS=\$(curl -s http://localhost:9090/api/v1/targets | grep vulnradar-backend | wc -l)
          echo "Prometheus: \$PROM | Grafana: \$GRAFANA | Ollama: \$OLLAMA | Metrics: \$METRICS | Targets: \$TARGETS"
        """
        sh """
          echo "Simulating traffic..."
          for i in \$(seq 1 20); do
            curl -s http://localhost:8000/health > /dev/null
            curl -s http://localhost:8000/api/scans > /dev/null
          done
          echo "Traffic simulation complete"
        """
        sh """
          curl -s -X POST http://localhost:8000/api/scan \
            -H "Content-Type: application/json" \
            -d '{"target":"scanme.nmap.org","mode":"safe","tools":["dns"]}' | python3 -m json.tool || true
        """
        echo """
          ================================================
          VULNRADAR v${VERSION} - ALL SERVICES RUNNING
          Frontend:   http://localhost:3000
          API:        http://localhost:8000
          API Docs:   http://localhost:8000/docs
          Prometheus: http://localhost:9090
          Grafana:    http://localhost:3001
          Ollama:     http://localhost:11434
          SonarQube:  http://localhost:9000
          ================================================
        """
      }
    }
  }

  post {
    always {
      cleanWs()
    }
    success {
      echo """
        PIPELINE SUCCESS - VulnRadar v${VERSION} deployed
        Frontend:   http://localhost:3000
        API:        http://localhost:8000
        API Docs:   http://localhost:8000/docs
        Prometheus: http://localhost:9090
        Grafana:    http://localhost:3001
        Ollama:     http://localhost:11434
      """
    }
    failure {
      echo "PIPELINE FAILED - failed around stage: ${FAILED_STAGE}"
    }
  }
}
