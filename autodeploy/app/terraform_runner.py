import subprocess
import sys
import os
import json

def run(cmd, cwd):
    print(">>", " ".join(cmd))
    try:
        result = subprocess.run(cmd, cwd=cwd, check=True, capture_output=True, text=True)
        if result.stdout:
            print(result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ Command failed: {' '.join(cmd)}")
        print(f"Exit code: {e.returncode}")
        
        if e.stdout:
            print(f"STDOUT:\n{e.stdout}")
        if e.stderr:
            print(f"STDERR:\n{e.stderr}")
        
        # Provide specific error resolution suggestions
        error_output = (e.stderr or "") + (e.stdout or "")
        
        if "az" in error_output and "executable file not found" in error_output:
            print("\n🔧 Azure CLI not found. Please install Azure CLI:")
            print("   Windows: https://aka.ms/installazurecliwindows")
            print("   Or use service principal authentication by setting environment variables:")
            print("   ARM_CLIENT_ID, ARM_CLIENT_SECRET, ARM_SUBSCRIPTION_ID, ARM_TENANT_ID")
        
        elif "aws" in error_output and "executable file not found" in error_output:
            print("\n🔧 AWS CLI not found. Please install AWS CLI:")
            print("   Windows: https://aws.amazon.com/cli/")
            print("   Or set AWS credentials via environment variables:")
            print("   AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_DEFAULT_REGION")
        
        elif "authentication" in error_output.lower() or "unauthorized" in error_output.lower():
            print("\n🔐 Authentication failed. Please check your cloud credentials:")
            print("   Azure: Run 'az login' or set ARM_* environment variables")
            print("   AWS: Run 'aws configure' or set AWS_* environment variables")
        
        elif "permission" in error_output.lower() or "forbidden" in error_output.lower():
            print("\n🚫 Permission denied. Please check your account permissions:")
            print("   Ensure your account has the necessary permissions to create resources")
        
        elif "quota" in error_output.lower() or "limit" in error_output.lower():
            print("\n📊 Resource quota exceeded. Please check your cloud account limits")
        
        else:
            print("\n🔍 General Terraform error. Please check the error details above.")
            print("   Common solutions:")
            print("   1. Check your cloud provider credentials")
            print("   2. Verify you have necessary permissions")
            print("   3. Check resource quotas and limits")
            print("   4. Review the Terraform configuration for syntax errors")
        
        return False

def apply(terraform_dir: str):
    print("\n🚀 Initializing Terraform...")
    init_success = run(["terraform", "init", "-upgrade"], cwd=terraform_dir)
    
    if not init_success:
        print("\n⚠️  Terraform initialization failed.")
        return False
    
    print("\n🚀 Applying Terraform configuration...")
    apply_success = run(["terraform", "apply", "-auto-approve"], cwd=terraform_dir)
    
    if not apply_success:
        print("\n⚠️  Terraform apply failed.")
        return False
    
    print("\n✅ Terraform apply completed successfully!")
    return True

def outputs(terraform_dir: str) -> str:
    try:
        out = subprocess.check_output(["terraform", "output", "-json"], cwd=terraform_dir)
        return out.decode("utf-8")
    except subprocess.CalledProcessError as e:
        print(f"⚠️  Could not get Terraform outputs: {e}")
        return '{"message": "Terraform outputs not available"}'

def show_ssh_info(terraform_dir: str):
    """Display SSH connection information and deployment script"""
    try:
        # Get terraform output
        outputs_json = outputs(terraform_dir)
        outputs_data = json.loads(outputs_json)
        
        # Check if SSH connection information exists
        if "ssh_connection_info" in outputs_data:
            ssh_info = outputs_data["ssh_connection_info"]["value"]
            print("\n🔑 SSH Connection Information:")
            print(ssh_info)
        
        # Check if SSH key file exists
        ssh_key_path = os.path.join(terraform_dir, "ssh_key")
        if os.path.exists(ssh_key_path):
            print(f"\n📁 SSH private key saved to: {ssh_key_path}")
            print("   Please keep this key file safe for SSH connection")
        else:
            print("\n⚠️  SSH key file not found")
        
        # Display deployment script content
        deploy_script_path = os.path.join(terraform_dir, "deploy.sh")
        if os.path.exists(deploy_script_path):
            print("\n" + "="*80)
            print("📜 DEPLOYMENT SCRIPT (for SSH reference):")
            print("="*80)
            with open(deploy_script_path, 'r', encoding='utf-8') as f:
                script_content = f.read()
                print(script_content)
            print("="*80)
            print(f"📄 Script also saved to: {deploy_script_path}")
        else:
            print("\n⚠️  Deployment script file not found")
            
    except Exception as e:
        print(f"⚠️  Unable to display SSH information: {e}")

def plan(terraform_dir: str):
    """Run terraform plan to preview changes"""
    print("\n📋 Running Terraform plan...")
    return run(["terraform", "plan"], cwd=terraform_dir)
