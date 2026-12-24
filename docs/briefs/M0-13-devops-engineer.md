# M0-13 Take EC2, server containers and Kubernetes out for now, keep Terraform

Decision by Hamza: do not use the EC2 server, the containers on it, or Kubernetes for now. Keep using Terraform for the project's DevOps. Your M0-10 work is committed on the branch you are on: build on it.

1. Jenkinsfile: remove the stages that apply Terraform to AWS, configure the server, run containers there and deploy to Kubernetes, along with helpers and credentials only they use. Keep Build and Test. Keep Docker Build and Docker Push only if something still uses the images: recommend, but leave them in and make them safe if unsure. After this change no push to any branch may create, change or delete anything on AWS.
2. The existing AWS server may still exist and Terraform's state file is only in the Jenkins workspace. Do NOT delete terraform/main.tf or strip the EC2 resources from it: Hamza needs it to run `terraform destroy`. Move the ansible/ files nowhere. Add one comment at the top of terraform/main.tf and ansible/ entry files saying they are not used by the pipeline, and why main.tf is kept until the destroy is done.
3. The hard-coded IP 3.23.129.7: remove it wherever it is no longer needed.
4. docs/DEPLOY.md: rewrite for the new pipeline. Keep the exact teardown steps for Hamza, including how to check in the AWS console (us-east-2) that nothing is left, and what to do if the state file is gone.
5. In docs/design/M0-13-terraform.md, at most one page, propose what Terraform should manage now, without EC2 or Kubernetes. Compare at least: (a) the Supabase project's auth settings through the Supabase provider (email confirmation, site URL, redirect URLs), (b) GitHub settings such as protecting main, (c) frontend and backend hosting on a managed service that includes HTTPS. For each: what it gives, monthly cost, which key it needs, where state is kept safely, and the risk. The FastAPI backend needs background tasks and, from M2, a daily scheduler, so say which hosts support that. Mark anything you are not sure of as unchecked. Recommend one first step. Do not write that Terraform code yet.

You cannot run Jenkins, Docker or Terraform, and must not. Never read .env files or keys.

Files you may change: Jenkinsfile, jenkins/, terraform/main.tf (comment only), ansible/ (comments only), docs/DEPLOY.md, docs/design/M0-13-terraform.md.

Reply with the files changed, what you could not test, and the decisions Hamza must make.
