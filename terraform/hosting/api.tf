# API: one Lightsail server (Ubuntu 24.04, 1 GB) behind CloudFront for free HTTPS.
# Port 22 is NOT opened here. Port 80 is open but nginx on the server refuses any request
# without the gate header that only CloudFront sends.

resource "random_password" "gate" {
  length  = 40
  special = false
}

resource "aws_lightsail_instance" "api" {
  name              = "agentum-api"
  availability_zone = "${var.region}a"
  blueprint_id      = "ubuntu_24_04"
  bundle_id         = "micro_3_0" # 1 GB. Unchecked id: confirm with `aws lightsail get-bundles`.
  ip_address_type   = "ipv4"      # no IPv6, so no second way in

  # No secrets here. install.sh sets up the server and the self-update timer.
  user_data = join("\n", [
    "#!/bin/bash",
    "export REPO_URL='${var.repo_url}'",
    "export BRANCH='${var.deploy_branch}'",
    file("${path.module}/server/install.sh"),
  ])
}

resource "aws_lightsail_static_ip" "api" {
  name = "agentum-api-ip"
}

resource "aws_lightsail_static_ip_attachment" "api" {
  static_ip_name = aws_lightsail_static_ip.api.name
  instance_name  = aws_lightsail_instance.api.name
}

resource "aws_lightsail_instance_public_ports" "api" {
  instance_name = aws_lightsail_instance.api.name
  port_info {
    protocol  = "tcp"
    from_port = 80
    to_port   = 80
  }
}

locals {
  # CloudFront needs a DNS name, not a bare IP. AWS gives every address in its range this name.
  origin_host = "ec2-${replace(aws_lightsail_static_ip.api.ip_address, ".", "-")}.${var.region}.compute.amazonaws.com"
}

data "aws_cloudfront_cache_policy" "disabled" {
  name = "Managed-CachingDisabled"
}

data "aws_cloudfront_origin_request_policy" "all_viewer" {
  name = "Managed-AllViewerExceptHostHeader" # forwards Authorization, Origin, cookies, query strings
}

resource "aws_cloudfront_distribution" "api" {
  enabled         = true
  comment         = "agentum api"
  price_class     = "PriceClass_100"
  is_ipv6_enabled = true
  http_version    = "http2"

  origin {
    origin_id   = "lightsail"
    domain_name = local.origin_host

    custom_origin_config {
      http_port                = 80
      https_port               = 443
      origin_protocol_policy   = "http-only" # a bare IP cannot have a certificate; see docs/HOSTING.md
      origin_ssl_protocols     = ["TLSv1.2"]
      origin_read_timeout      = 60 # the highest AWS allows without asking
      origin_keepalive_timeout = 30
    }

    custom_header {
      name  = "X-Origin-Verify"
      value = random_password.gate.result
    }
  }

  default_cache_behavior {
    target_origin_id         = "lightsail"
    viewer_protocol_policy   = "redirect-to-https"
    allowed_methods          = ["GET", "HEAD", "OPTIONS", "PUT", "POST", "PATCH", "DELETE"]
    cached_methods           = ["GET", "HEAD"]
    cache_policy_id          = data.aws_cloudfront_cache_policy.disabled.id # nothing is cached
    origin_request_policy_id = data.aws_cloudfront_origin_request_policy.all_viewer.id
    compress                 = true
  }

  restrictions {
    geo_restriction {
      restriction_type = "none"
    }
  }

  viewer_certificate {
    cloudfront_default_certificate = true
  }
}
