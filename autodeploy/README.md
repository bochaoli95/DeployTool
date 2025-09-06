# Autodeploy (LangGraph + Terraform on AWS) — Minimal Skeleton

This is a minimal, runnable skeleton that takes a natural language intent and a Git repo URL,
plans a simple deployment (EC2 VM path for MVP), renders Terraform, applies it to AWS,
and returns the public IP/DNS.

## Prereqs
- Terraform CLI installed: https://developer.hashicorp.com/terraform/downloads
- Python 3.9+
- AWS credentials (with permissions for EC2, SG, DescribeImages) available via env or profile
- OpenAI API key

## Quick Start

```bash
python3 -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

export OPENAI_API_KEY=sk-...
export AWS_ACCESS_KEY_ID=...
export AWS_SECRET_ACCESS_KEY=...
export AWS_DEFAULT_REGION=us-east-1

python app/main.py
```

The script will:
1) Parse intent using an LLM (LangChain).
2) Scan the repo heuristically (MVP logic).
3) Make a simple VM plan.
4) Render Terraform (Jinja2 -> .tf files).
5) `terraform init && terraform apply -auto-approve`.
6) Print Terraform outputs (public_ip / public_dns).

> **Cost note:** This creates an EC2 instance. Remember to destroy it when done.

## Destroy
The tf files are created in a temp directory, e.g. `/tmp/tf_run_xxx`.
To destroy the latest one (example only):
```bash
TF_DIR=$(ls -td /tmp/tf_run_* 2>/dev/null | head -1)
if [ -n "$TF_DIR" ]; then (cd "$TF_DIR" && terraform destroy -auto-approve); fi
```

## Extend Later
- ECS/ECR path when a Dockerfile is detected
- Lambda + API Gateway for serverless
- Secure SSH (or remove), use SSM Session Manager
- Repo real scanning (clone & parse)
- Confidence/clarification loop via LangGraph nodes
- Secrets via SSM Parameter Store / Secrets Manager
