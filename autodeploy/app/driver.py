# app/driver.py
import sys
import json
import time
from typing import Union
from .schemas import WorkflowState, ValidationResult
from .services import RepoService, IntentService
from .workflow import DeploymentWorkflow
from .logging_system import get_logger


class InteractiveDriver:
    """Interactive driver manager"""
    
    def __init__(self, api_mode: bool = False):
        self.workflow = DeploymentWorkflow()
        self.logger = get_logger()
        self.api_mode = api_mode
    
    def get_initial_input(self) -> str:
        """Get initial user input"""
        try:
            user_input = input().strip()
            # Log user input
            self.logger.log_user_input("initial_input", user_input)
            return user_input
        except EOFError:
            error_msg = "An input is required to start."
            print(error_msg)
            self.logger.log_error("input_error", error_msg)
            sys.exit(1)
    
    def get_additional_input(self, message: str) -> str:
        """Get additional input"""
        print(message)
        user_input = input(">>> ").strip()
        # Log additional input
        self.logger.log_user_input("additional_input", user_input, {"prompt": message})
        return user_input
    
    def handle_validation_result(self, state: WorkflowState, result: ValidationResult) -> bool:
        """Handle validation result, return whether to continue"""
        if result.need:
            if self.api_mode:
                # In API mode, we can't ask for additional input, so we fail
                self.logger.log_error("api_validation_failed", f"Additional input required: {result.message}")
                raise ValueError(f"Additional input required: {result.message}")
            else:
                extra = self.get_additional_input(result.message)
                if extra:
                    state.conversation.append(extra)
                    state.user_input = extra
                    return True
        return False
    
    def parse_repo_with_retry(self, state: WorkflowState) -> WorkflowState:
        """Parse repository URL with retry support"""
        while True:
            result = RepoService.parse_repo(state)
            if isinstance(result, ValidationResult):
                if not self.handle_validation_result(state, result):
                    continue
            else:
                return result
    
    def analyze_intent_with_retry(self, state: WorkflowState) -> WorkflowState:
        """Analyze intent with retry support"""
        while True:
            result = IntentService.analyze_intent(state)
            if isinstance(result, ValidationResult):
                if not self.handle_validation_result(state, result):
                    continue
            else:
                return result
    
    def run(self) -> WorkflowState:
        """Run the complete interactive workflow"""
        start_time = time.time()
        
        try:
            # Initialize state
            state = WorkflowState()
            self.logger.log_key_step("workflow_start", {"session_id": self.logger.session_id})
            
            # Get initial input
            if not state.user_input:
                first_input = self.get_initial_input()
                state.user_input = first_input
                state.conversation.append(first_input)
            
            # 1) Parse and validate Repo (with retry)
            repo_start_time = time.time()
            state = self.parse_repo_with_retry(state)
            repo_duration = time.time() - repo_start_time
            self.logger.log_key_step("repo_analysis_complete", {
                "repo_url": state.repo_url,
                "duration_seconds": repo_duration
            })
            self.logger.log_performance("repo_analysis", repo_duration)
            
            # 2) Intent (with retry)
            intent_start_time = time.time()
            state = self.analyze_intent_with_retry(state)
            intent_duration = time.time() - intent_start_time
            self.logger.log_key_step("intent_analysis_complete", {
                "intent": state.intent,
                "duration_seconds": intent_duration
            })
            self.logger.log_performance("intent_analysis", intent_duration)
            
            # 3) Execute subsequent workflow: Repo → Plan → Render → Apply
            workflow_start_time = time.time()
            state = self.workflow.execute(state)
            workflow_duration = time.time() - workflow_start_time
            self.logger.log_key_step("workflow_execution_complete", {
                "duration_seconds": workflow_duration
            })
            self.logger.log_performance("workflow_execution", workflow_duration)
            
            # Output final result
            print("\n=== Terraform Outputs ===")
            if hasattr(state, 'result') and state.result:
                try:
                    if isinstance(state.result, str):
                        result_data = json.loads(state.result)
                        print(json.dumps(result_data, indent=2, ensure_ascii=False))
                        self.logger.log_key_step("terraform_outputs", result_data)
                    else:
                        print(json.dumps(state.result, indent=2, ensure_ascii=False))
                        self.logger.log_key_step("terraform_outputs", state.result)
                except (json.JSONDecodeError, TypeError) as e:
                    error_msg = f"Error parsing result: {e}"
                    print(error_msg)
                    print(f"Raw result: {state.result}")
                    self.logger.log_error("result_parsing_error", error_msg, {"raw_result": str(state.result)})
            else:
                print("No result available")
                self.logger.log_key_step("terraform_outputs", {"status": "no_result"})
            
            # Log final deployment result
            total_duration = time.time() - start_time
            deployment_result = {
                "status": "success",
                "total_duration_seconds": total_duration,
                "repo_url": getattr(state, 'repo_url', 'unknown'),
                "intent": getattr(state, 'intent', {}),
                "has_result": hasattr(state, 'result') and bool(state.result)
            }
            
            if hasattr(state, 'deployment_result') and state.deployment_result:
                deployment_result["deployment_details"] = state.deployment_result
            
            self.logger.log_deployment_result(deployment_result)
            self.logger.log_performance("total_deployment", total_duration)
            
            return state
            
        except Exception as e:
            error_msg = f"Deployment workflow failed: {str(e)}"
            print(error_msg)
            self.logger.log_error("workflow_error", error_msg, {
                "exception_type": type(e).__name__,
                "traceback": str(e)
            })
            raise
