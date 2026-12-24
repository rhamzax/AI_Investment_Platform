# M0-10 Take ownership of the Jenkins pipeline

You now own the Jenkinsfile, jenkins/, ansible/, terraform/ and both Dockerfiles. Hamza wants you to work out how it all fits together and keep it working while v2 is built. A push to `main` deploys to a real server. You cannot run Jenkins, Docker, Terraform or Ansible here, and must not try. Never read .env, ansible/backend.env or ansible/key.pem.

1. Read every file in those folders, plus testing_scripts/conftest.py, backend/requirements.txt and docs/design/M0-1.md (proposed design, not approved yet).
2. Write docs/DEPLOY.md, at most a page and a half, in plain English for Hamza: what each stage does, which credentials it needs by name, what it touches (Docker Hub, AWS, the real database), what costs money, how to stop or tear it down, and what fails if Jenkins runs today.
3. In the Jenkins Test stage, run the backend unit tests before the Selenium tests: install backend/requirements-dev.txt and run pytest in backend/. Another role is creating backend/requirements-dev.txt and backend/tests/, so they are not in your worktree. The unit tests need no secrets and no running server. A failing unit test must fail the stage. Follow the way jenkins/run-selenium.ps1 already creates its environment.
4. In docs/DEPLOY.md, add "Changes needed for logins (M0)": exact files and lines to change for CORS_ORIGINS, the login tests and anything else in the design. Do not make those changes yet.
5. List problems you find, most serious first, each with the file, line and how it goes wrong. Look at the hard-coded server IP, secrets handling, open ports, plain HTTP once logins exist, and whether a failed deploy leaves the old version running. Do not fix them. Hamza will choose.

Files you may change: docs/DEPLOY.md, jenkins/run-selenium.ps1, Jenkinsfile, and a new script in jenkins/ if one is really needed.

Reply with the files changed, what you could not test, and the problem list.
