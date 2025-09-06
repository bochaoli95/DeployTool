# app/services.py
import json
import os
import tempfile
import time
from typing import Union
from .schemas import WorkflowState, ValidationResult, IntentSpec, RepoSpec, PlanSpec
from .intent import analyze_intent
from .repo_scan import scan_repo
from .planner import make_plan
from .terraform_runner import apply, outputs
from .render_tf import render_tf
from .utils import check_repo_url, extract_repo_url, clean_text_after_url
from .deployment_strategies import DeploymentStrategyFactory
from .enhanced_deployment_strategies import EnhancedDeploymentStrategyFactory
from .monitoring import DeploymentMonitor
from .logging_system import get_logger


class RepoService:
    """Repository parsing service"""
    
    @staticmethod
    def parse_repo(state: WorkflowState) -> Union[WorkflowState, ValidationResult]:
        """
        Extract the first http/https URL from merged conversation + user_input text.
        - Success and downloadable: write repo_url, remove URL from merged text, remaining text as new user_input.
        - Missing or unavailable: return ValidationResult for outer driver to ask for completion.
        """
        history = state.conversation
        base_input = state.user_input.strip()
        merged = " ".join([s for s in (history + [base_input]) if s]).strip()

        # Extract URL
        repo_url = extract_repo_url(merged)
        if not repo_url:
            return ValidationResult(need="repo_url", message="Please provide an accessible repository address (http/https)")

        # Validate URL
        if not check_repo_url(repo_url):
            return ValidationResult(need="repo_url", message=f"Repository address unavailable: {repo_url}, please provide a new repository address (http/https)")

        # Success: write repo_url and clean user_input
        cleaned = clean_text_after_url(merged, repo_url)
        state.repo_url = repo_url
        state.user_input = cleaned if cleaned else merged
        return state


class IntentService:
    """Intent analysis service"""
    
    @staticmethod
    def analyze_intent(state: WorkflowState) -> Union[WorkflowState, ValidationResult]:
        """
        Merge conversation + user_input and pass to analyze_intent.
        - Success: write intent.
        - Missing required fields: return ValidationResult for outer driver to ask.
        """
        history = state.conversation
        base_input = state.user_input.strip()
        merged = " ".join([s for s in (history + [base_input]) if s]).strip()

        result = analyze_intent(merged)

        # analyze_intent convention: return ValidationResult when fields are missing
        if isinstance(result, ValidationResult):
            return result

        state.intent = result.model_dump()
        return state


class RepoAnalysisService:
    """Repository analysis service"""
    
    @staticmethod
    def analyze_repo(state: WorkflowState) -> WorkflowState:
        """Analyze repository structure"""
        logger = get_logger()
        start_time = time.time()
        
        try:
            repo = scan_repo(state.repo_url)
            state.repo = repo.model_dump()
            
            duration = time.time() - start_time
            logger.log_key_step("repo_analysis", {
                "repo_url": state.repo_url,
                "language": repo.language,
                "framework": repo.framework,
                "port": repo.port,
                "dependencies_count": len(repo.dependencies),
                "duration_seconds": duration
            })
            logger.log_performance("repo_scan", duration)
            
            print("\n=== [Repo Analysis] ===")
            print(json.dumps(state.repo, indent=2, ensure_ascii=False))
            return state
            
        except Exception as e:
            duration = time.time() - start_time
            logger.log_error("repo_analysis_error", f"Failed to analyze repository: {str(e)}", {
                "repo_url": state.repo_url,
                "duration_seconds": duration
            })
            raise


class PlanningService:
    """Deployment planning service"""
    
    @staticmethod
    def create_plan(state: WorkflowState) -> WorkflowState:
        """Create deployment plan"""
        logger = get_logger()
        start_time = time.time()
        
        try:
            plan = make_plan(IntentSpec(**state.intent), RepoSpec(**state.repo), state.repo_url)
            state.plan = plan.model_dump()
            
            duration = time.time() - start_time
            logger.log_key_step("deployment_plan_created", {
                "cloud": plan.cloud,
                "region": plan.region,
                "deployment_type": plan.deployment_type,
                "instance_type": plan.instance_type,
                "app_port": plan.app_port,
                "resource_group": plan.resource_group_name,
                "duration_seconds": duration
            })
            logger.log_performance("plan_creation", duration)
            
            print("\n=== [Deployment Plan] ===")
            print(json.dumps(state.plan, indent=2, ensure_ascii=False))
            return state
            
        except Exception as e:
            duration = time.time() - start_time
            logger.log_error("plan_creation_error", f"Failed to create deployment plan: {str(e)}", {
                "intent": state.intent,
                "repo": state.repo,
                "duration_seconds": duration
            })
            raise


class TerraformService:
    """Terraform service"""
    
    @staticmethod
    def render_templates(state: WorkflowState) -> WorkflowState:
        """Render Terraform templates"""
        tf_dir = state.tf_dir or tempfile.mkdtemp(prefix="tf_run_")
        state.tf_dir = tf_dir

        templates_dir = os.path.join(os.path.dirname(__file__), "..", "tf_templates")
        templates_dir = os.path.abspath(templates_dir)

        plan = PlanSpec(**state.plan)
        repo = RepoSpec(**state.repo)
        
        # Generate enhanced deployment script (pass repo_path for README analysis)
        deployment_script = EnhancedDeploymentStrategyFactory.generate_enhanced_deployment_script(repo, plan, repo.repo_path)
        
        # Display deployment script content
        print("\n" + "="*80)
        print("📜 DEPLOYMENT SCRIPT GENERATED:")
        print("="*80)
        print(deployment_script)
        print("="*80)
        
        # Write deployment script to file
        script_file = os.path.join(tf_dir, "deploy.sh")
        with open(script_file, "w", encoding="utf-8") as f:
            f.write(deployment_script)
        os.chmod(script_file, 0o755)
        
        # Update user_data in plan
        plan.user_data = deployment_script
        
        render_tf(plan, tf_dir, templates_dir=templates_dir)

        print(f"\n📁 Terraform config written to: {tf_dir}")
        print(f"📄 Deployment script saved to: {script_file}")
        print(f"🔧 Script permissions set to: 755")
        return state

    @staticmethod
    def apply_terraform(state: WorkflowState) -> WorkflowState:
        """Apply Terraform configuration"""
        logger = get_logger()
        start_time = time.time()
        
        print("\n=== [Terraform Apply] ===")
        print(f"Applying Terraform in: {state.tf_dir}")
        
        logger.log_key_step("terraform_apply_start", {
            "tf_dir": state.tf_dir,
            "plan": state.plan
        })
        
        try:
            # Use improved apply function
            from .terraform_runner import apply, outputs, show_ssh_info
            success = apply(state.tf_dir)
            
            if not success:
                error_msg = "Terraform apply failed. Please check the error messages above."
                print(f"❌ {error_msg}")
                state.result = '{"error": "Terraform apply failed"}'
                
                duration = time.time() - start_time
                logger.log_error("terraform_apply_failed", error_msg, {
                    "tf_dir": state.tf_dir,
                    "duration_seconds": duration
                })
                return state
            
            state.result = outputs(state.tf_dir)
            
            # Parse and log terraform outputs
            try:
                outputs_data = json.loads(state.result)
                public_ip = outputs_data.get("public_ip", {}).get("value", "UNKNOWN")
                
                duration = time.time() - start_time
                logger.log_key_step("terraform_apply_success", {
                    "public_ip": public_ip,
                    "resource_group": outputs_data.get("resource_group_name", {}).get("value"),
                    "duration_seconds": duration
                })
                logger.log_performance("terraform_apply", duration)
                
            except json.JSONDecodeError as e:
                logger.log_error("terraform_output_parse_error", f"Failed to parse terraform outputs: {str(e)}")
            
            print("\n=== [Terraform Outputs] ===")
            print(json.dumps(json.loads(state.result), indent=2, ensure_ascii=False))
            
        except Exception as e:
            duration = time.time() - start_time
            logger.log_error("terraform_apply_exception", f"Exception during terraform apply: {str(e)}", {
                "tf_dir": state.tf_dir,
                "duration_seconds": duration
            })
            raise
        
        # Display SSH connection information
        show_ssh_info(state.tf_dir)
        
        # Display deployment status check commands
        print("\n" + "="*80)
        print("🔍 DEPLOYMENT STATUS CHECK COMMANDS:")
        print("="*80)
        
        # Parse output to get IP address
        try:
            outputs_data = json.loads(state.result)
            public_ip = outputs_data.get("public_ip", {}).get("value", "UNKNOWN")
            ssh_key_path = os.path.join(state.tf_dir, "ssh_key")
            
            print(f"# Check SSH connection:")
            print(f"ssh -i {ssh_key_path} azureuser@{public_ip}")
            print()
            # Display different check commands based on application type
            plan = PlanSpec(**state.plan)
            repo = RepoSpec(**state.repo)
            app_port = plan.app_port or 5000
            
            if repo.language == "java":
                print(f"# Check Java process:")
                print(f"ssh -i {ssh_key_path} azureuser@{public_ip} 'ps aux | grep java | grep -v grep'")
            elif repo.language == "python":
                print(f"# Check Python process:")
                print(f"ssh -i {ssh_key_path} azureuser@{public_ip} 'ps aux | grep python | grep -v grep'")
            else:
                print(f"# Check application process:")
                print(f"ssh -i {ssh_key_path} azureuser@{public_ip} 'ps aux | grep -E \"(java|python|node|npm)\" | grep -v grep'")
            
            print()
            print(f"# Check port listening (port {app_port}):")
            print(f"ssh -i {ssh_key_path} azureuser@{public_ip} 'netstat -tlnp | grep :{app_port}'")
            print()
            print(f"# Check application logs:")
            print(f"ssh -i {ssh_key_path} azureuser@{public_ip} 'tail -20 /home/azureuser/app/server.log'")
            print()
            print(f"# y:")
            print(f"ssh -i {ssh_key_path} azureuser@{public_ip} 'sudo cat /var/log/cloud-init-output.log | tail -50'")
            print()
            print(f"# Check system status:")
            print(f"ssh -i {ssh_key_path} azureuser@{public_ip} 'uptime && df -h && free -h'")
            print("="*80)
            
        except Exception as e:
            print(f"Could not generate status check commands: {e}")
        
        # Start deployment monitoring
        print("\n=== [Deployment Monitoring] ===")
        plan = PlanSpec(**state.plan)
        repo = RepoSpec(**state.repo)
        
        # Get public IP from terraform output
        public_ip = None
        try:
            outputs_data = json.loads(state.result)
            public_ip = outputs_data.get("public_ip", {}).get("value")
            if public_ip:
                print(f"🎯 Monitoring target: {public_ip}:{plan.app_port}")
        except Exception as e:
            print(f"⚠️  Could not get public IP from terraform outputs: {e}")
        
        monitor = DeploymentMonitor(plan, repo, public_ip)
        
        # Wait for deployment completion
        deployment_result = monitor.wait_for_deployment()
        
        # Generate deployment report
        report = monitor.generate_deployment_report(deployment_result)
        print(report)
        
        # Add deployment result to state
        state.deployment_result = deployment_result
        
        return state
