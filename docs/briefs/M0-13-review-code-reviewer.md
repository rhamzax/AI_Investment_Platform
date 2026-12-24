# Review M0-10 and M0-13: the Jenkins pipeline without EC2

Branch devops-engineer/M0-10 is checked out in your worktree. Run `git log v2..HEAD` and `git diff v2...HEAD`. Goal: no push to any branch can create, change or delete anything on AWS, backend unit tests run before Selenium, and Hamza can still tear down the old server with terraform/main.tf.

Check: is the Jenkinsfile still valid, with no use of anything that was removed? Can any secret reach a log or an image? Are the teardown steps in docs/DEPLOY.md correct and safe, above all the state file handling? Is anything stated as fact that is only a guess? Nothing here has been run.

Reply with blocking and minor issues, each with file, line and a concrete way it goes wrong.
