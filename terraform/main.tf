# !! OLD EC2 SERVER, DESTROY ONLY. Do not add anything here. !!
# The new hosting (Amplify, Lightsail, CloudFront) lives in terraform/hosting/ and
# terraform/bootstrap/. They use their own state and never touch this folder, and this
# folder's state (in Jenkins) never touches them.
#
# NOT USED by the pipeline since M0-13: Jenkins no longer runs terraform. Kept ONLY
# so Hamza can run `terraform destroy` on the existing EC2 server (see docs/DEPLOY.md).
# Delete this file once the destroy is done and the AWS console shows nothing left.
# One EC2 server (was stages 6-8). State is local (terraform.tfstate in this
# folder, inside the Jenkins workspace), so reruns reuse the same server.
terraform {
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    tls = {
      source  = "hashicorp/tls"
      version = "~> 4.0"
    }
    local = {
      source  = "hashicorp/local"
      version = "~> 2.0"
    }
  }
}

provider "aws" {
  region = "us-east-2"
}

# SSH key generated here instead of stored in Jenkins. The private key lands in
# ansible/key.pem (gitignored), where ansible/run.sh picks it up.
resource "tls_private_key" "ssh" {
  algorithm = "RSA"
  rsa_bits  = 4096
}

resource "aws_key_pair" "app" {
  key_name   = "ai-platform-key"
  public_key = tls_private_key.ssh.public_key_openssh
}

resource "local_sensitive_file" "ssh_key" {
  content  = tls_private_key.ssh.private_key_pem
  filename = "${path.module}/../ansible/key.pem"
}

data "aws_ami" "ubuntu" {
  most_recent = true
  owners      = ["099720109477"] # Canonical

  filter {
    name   = "name"
    values = ["ubuntu/images/hvm-ssd-gp3/ubuntu-noble-24.04-amd64-server-*"]
  }
}

resource "aws_security_group" "app" {
  name        = "ai-platform-sg"
  description = "SSH, app container (80) and Kubernetes NodePort range"

  ingress {
    from_port   = 22
    to_port     = 22
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    from_port   = 80
    to_port     = 80
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    from_port   = 8000
    to_port     = 8000
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  ingress {
    from_port   = 30000
    to_port     = 32767
    protocol    = "tcp"
    cidr_blocks = ["0.0.0.0/0"]
  }

  egress {
    from_port   = 0
    to_port     = 0
    protocol    = "-1"
    cidr_blocks = ["0.0.0.0/0"]
  }
}

resource "aws_instance" "app" {
  ami                    = data.aws_ami.ubuntu.id
  instance_type          = "t3.medium"
  key_name               = aws_key_pair.app.key_name
  vpc_security_group_ids = [aws_security_group.app.id]

  root_block_device {
    volume_size = 20
    volume_type = "gp3"
  }

  tags = {
    Name = "ai-investment-platform"
  }
}

output "public_ip" {
  value = aws_instance.app.public_ip
}
