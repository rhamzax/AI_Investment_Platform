# M0-13 fix round 1: review findings

Your work is on your branch. M0-2 is merged into v2, so backend/requirements-dev.txt and backend/tests/ will exist after the merge: update what docs/DEPLOY.md says about them.

1. docs/DEPLOY.md teardown: `local_sensitive_file.ssh_key` points to ../ansible/key.pem, which the copy leaves out. Copy terraform/ and ansible/key.pem with the same folder layout, and say that a plan listing 4 resources without ssh_key is also fine.
2. Jenkins does not show saved secret values. Tell Hamza to create a new IAM access key for the teardown and delete it afterwards.
3. Use `terraform plan -destroy -out=destroy.tfplan`, then `terraform apply destroy.tfplan`, so what he checked is what runs.
4. jenkins/run-selenium.ps1: the unit tests run with every real key in their environment. Clear those variables for the unit-test step only and restore them for the servers and Selenium, even when the tests fail. Fix the comment.
5. No stage uses the AWS credentials any more. Tell Hamza to delete them from Jenkins now, not at the end.

Reply with the files changed and what you could not test.
