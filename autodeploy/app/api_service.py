# app/api_service.py
"""
REST API service for auto-deployment system
"""
import json
import time
import threading
from typing import Dict, Any, Optional
from flask import Flask, request, jsonify
from flask_cors import CORS
from .driver import InteractiveDriver
from .logging_system import init_logging, close_logging, LoggingContext
from .schemas import WorkflowState


class APIDriver:
    """API driver for deployment workflow"""
    
    def __init__(self):
        self.logger = None
    
    def run_deployment(self, user_input: str, session_id: str = None) -> Dict[str, Any]:
        """Run deployment workflow with API input"""
        try:
            # Initialize logging for this session
            with LoggingContext("logs") as logger:
                self.logger = logger
                if session_id:
                    logger.session_id = session_id
                
                logger.log_user_input("api_input", user_input, {
                    "source": "api",
                    "session_id": logger.session_id
                })
                
                # Initialize state
                state = WorkflowState()
                state.user_input = user_input
                state.conversation.append(user_input)
                
                logger.log_key_step("api_workflow_start", {
                    "session_id": logger.session_id,
                    "user_input": user_input
                })
                
                # Create driver and run workflow
                driver = InteractiveDriver()
                driver.logger = logger  # Use the same logger instance
                
                # Run the workflow steps
                start_time = time.time()
                
                # 1) Parse and validate Repo (with retry)
                repo_start_time = time.time()
                state = driver.parse_repo_with_retry(state)
                repo_duration = time.time() - repo_start_time
                logger.log_key_step("repo_analysis_complete", {
                    "repo_url": state.repo_url,
                    "duration_seconds": repo_duration
                })
                logger.log_performance("repo_analysis", repo_duration)
                
                # 2) Intent (with retry)
                intent_start_time = time.time()
                state = driver.analyze_intent_with_retry(state)
                intent_duration = time.time() - intent_start_time
                logger.log_key_step("intent_analysis_complete", {
                    "intent": state.intent,
                    "duration_seconds": intent_duration
                })
                logger.log_performance("intent_analysis", intent_duration)
                
                # 3) Execute subsequent workflow: Repo → Plan → Render → Apply
                workflow_start_time = time.time()
                state = driver.workflow.execute(state)
                workflow_duration = time.time() - workflow_start_time
                logger.log_key_step("workflow_execution_complete", {
                    "duration_seconds": workflow_duration
                })
                logger.log_performance("workflow_execution", workflow_duration)
                
                # Extract deployment URL
                deployment_url = self._extract_deployment_url(state)
                
                # If URL extraction failed, try to get it from the logger's recent steps
                if not deployment_url:
                    deployment_url = self._extract_url_from_logger_steps(logger)
                
                # Log final deployment result
                total_duration = time.time() - start_time
                deployment_result = {
                    "status": "success",
                    "total_duration_seconds": total_duration,
                    "repo_url": getattr(state, 'repo_url', 'unknown'),
                    "intent": getattr(state, 'intent', {}),
                    "deployment_url": deployment_url,
                    "has_result": hasattr(state, 'result') and bool(state.result)
                }
                
                if hasattr(state, 'deployment_result') and state.deployment_result:
                    deployment_result["deployment_details"] = state.deployment_result
                
                logger.log_deployment_result(deployment_result)
                logger.log_performance("total_deployment", total_duration)
                
                return {
                    "success": True,
                    "session_id": logger.session_id,
                    "deployment_url": deployment_url,
                    "deployment_result": deployment_result,
                    "terraform_outputs": self._get_terraform_outputs(state)
                }
                
        except Exception as e:
            error_msg = f"Deployment workflow failed: {str(e)}"
            if self.logger:
                self.logger.log_error("api_workflow_error", error_msg, {
                    "exception_type": type(e).__name__,
                    "traceback": str(e)
                })
            
            return {
                "success": False,
                "error": error_msg,
                "session_id": getattr(self.logger, 'session_id', 'unknown') if self.logger else 'unknown'
            }
    
    def _extract_deployment_url(self, state: WorkflowState) -> Optional[str]:
        """Extract deployment URL from terraform outputs or deployment result"""
        try:
            # First try to get from terraform outputs
            if hasattr(state, 'result') and state.result:
                if isinstance(state.result, str):
                    outputs_data = json.loads(state.result)
                else:
                    outputs_data = state.result
                
                public_ip = outputs_data.get("public_ip", {}).get("value")
                if public_ip:
                    # Get app port from plan
                    app_port = 5000  # default
                    if hasattr(state, 'plan') and state.plan:
                        app_port = state.plan.get("app_port", 5000)
                    
                    url = f"http://{public_ip}:{app_port}"
                    if self.logger:
                        self.logger.log_key_step("url_extracted_from_terraform", {
                            "public_ip": public_ip,
                            "app_port": app_port,
                            "deployment_url": url
                        })
                    return url
            
            # If terraform outputs not available, try to get from deployment result
            if hasattr(state, 'deployment_result') and state.deployment_result:
                deployment_result = state.deployment_result
                if isinstance(deployment_result, dict):
                    # Look for public IP in deployment result
                    public_ip = None
                    app_port = 5000
                    
                    # Try different possible keys for public IP
                    for key in ['public_ip', 'ip', 'host', 'address']:
                        if key in deployment_result:
                            public_ip = deployment_result[key]
                            break
                    
                    # Get app port
                    if hasattr(state, 'plan') and state.plan:
                        app_port = state.plan.get("app_port", 5000)
                    
                    if public_ip:
                        url = f"http://{public_ip}:{app_port}"
                        if self.logger:
                            self.logger.log_key_step("url_extracted_from_deployment_result", {
                                "public_ip": public_ip,
                                "app_port": app_port,
                                "deployment_url": url
                            })
                        return url
            
            # If still no URL found, log the available data for debugging
            if self.logger:
                self.logger.log_error("url_extraction_failed", "Could not extract deployment URL", {
                    "has_result": hasattr(state, 'result') and bool(state.result),
                    "has_deployment_result": hasattr(state, 'deployment_result') and bool(state.deployment_result),
                    "state_attributes": [attr for attr in dir(state) if not attr.startswith('_')]
                })
                
        except Exception as e:
            if self.logger:
                self.logger.log_error("url_extraction_error", f"Failed to extract deployment URL: {str(e)}")
        
        return None
    
    def _extract_url_from_logger_steps(self, logger) -> Optional[str]:
        """Extract deployment URL from logger's recent steps"""
        try:
            # Look through the session data for terraform_apply_success step
            if hasattr(logger, 'session_data') and logger.session_data:
                key_steps = logger.session_data.get('key_steps', [])
                for step in key_steps:
                    if step.get('step_name') == 'terraform_apply_success':
                        step_data = step.get('data', {})
                        public_ip = step_data.get('public_ip')
                        if public_ip:
                            # Get app port from deployment_plan_created step
                            app_port = 5000  # default
                            for plan_step in key_steps:
                                if plan_step.get('step_name') == 'deployment_plan_created':
                                    plan_data = plan_step.get('data', {})
                                    app_port = plan_data.get('app_port', 5000)
                                    break
                            
                            url = f"http://{public_ip}:{app_port}"
                            if logger:
                                logger.log_key_step("url_extracted_from_logger_steps", {
                                    "public_ip": public_ip,
                                    "app_port": app_port,
                                    "deployment_url": url
                                })
                            return url
        except Exception as e:
            if logger:
                logger.log_error("logger_url_extraction_error", f"Failed to extract URL from logger steps: {str(e)}")
        
        return None
    
    def _get_terraform_outputs(self, state: WorkflowState) -> Optional[Dict]:
        """Get terraform outputs in a clean format"""
        try:
            if hasattr(state, 'result') and state.result:
                if isinstance(state.result, str):
                    return json.loads(state.result)
                else:
                    return state.result
        except Exception as e:
            if self.logger:
                self.logger.log_error("terraform_output_parse_error", f"Failed to parse terraform outputs: {str(e)}")
        
        return None


# Global API driver instance
api_driver = APIDriver()

# Flask app
app = Flask(__name__)
CORS(app)  # Enable CORS for all routes


@app.route('/health', methods=['GET'])
def health_check():
    """Health check endpoint"""
    return jsonify({
        "status": "healthy",
        "service": "auto-deployment-api",
        "timestamp": time.time()
    })


@app.route('/deploy', methods=['POST'])
def deploy():
    """Deploy application endpoint"""
    try:
        # Get request data
        data = request.get_json()
        if not data:
            return jsonify({
                "success": False,
                "error": "No JSON data provided"
            }), 400
        
        user_input = data.get('input')
        if not user_input:
            return jsonify({
                "success": False,
                "error": "Missing 'input' field in request"
            }), 400
        
        # Optional session ID
        session_id = data.get('session_id')
        
        # Run deployment
        result = api_driver.run_deployment(user_input, session_id)
        
        if result['success']:
            return jsonify(result), 200
        else:
            return jsonify(result), 500
            
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"API error: {str(e)}"
        }), 500


@app.route('/deploy/async', methods=['POST'])
def deploy_async():
    """Asynchronous deployment endpoint"""
    try:
        # Get request data
        data = request.get_json()
        if not data:
            return jsonify({
                "success": False,
                "error": "No JSON data provided"
            }), 400
        
        user_input = data.get('input')
        if not user_input:
            return jsonify({
                "success": False,
                "error": "Missing 'input' field in request"
            }), 400
        
        # Optional session ID
        session_id = data.get('session_id')
        
        # Generate task ID
        task_id = f"task_{int(time.time() * 1000)}"
        
        # Start deployment in background thread
        def run_deployment():
            result = api_driver.run_deployment(user_input, session_id)
            # Store result in a simple in-memory store (in production, use Redis or database)
            deployment_results[task_id] = result
        
        thread = threading.Thread(target=run_deployment)
        thread.daemon = True
        thread.start()
        
        return jsonify({
            "success": True,
            "task_id": task_id,
            "status": "started",
            "message": "Deployment started in background"
        }), 202
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"API error: {str(e)}"
        }), 500


# Simple in-memory store for async results (in production, use Redis or database)
deployment_results = {}


@app.route('/deploy/status/<task_id>', methods=['GET'])
def get_deployment_status(task_id):
    """Get deployment status for async task"""
    if task_id not in deployment_results:
        return jsonify({
            "success": False,
            "error": "Task not found"
        }), 404
    
    result = deployment_results[task_id]
    return jsonify(result), 200


@app.route('/logs/<session_id>', methods=['GET'])
def get_logs(session_id):
    """Get logs for a specific session"""
    try:
        import os
        from pathlib import Path
        
        log_dir = Path("logs")
        log_file = log_dir / f"deployment_session_{session_id}.log"
        summary_file = log_dir / f"session_summary_{session_id}.json"
        
        result = {
            "session_id": session_id,
            "log_file_exists": log_file.exists(),
            "summary_file_exists": summary_file.exists()
        }
        
        if summary_file.exists():
            with open(summary_file, 'r', encoding='utf-8') as f:
                result["summary"] = json.load(f)
        
        if log_file.exists():
            with open(log_file, 'r', encoding='utf-8') as f:
                result["log_content"] = f.read()
        
        return jsonify(result), 200
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"Failed to get logs: {str(e)}"
        }), 500


@app.route('/sessions', methods=['GET'])
def list_sessions():
    """List all deployment sessions"""
    try:
        import os
        from pathlib import Path
        
        log_dir = Path("logs")
        if not log_dir.exists():
            return jsonify({"sessions": []}), 200
        
        sessions = []
        for file in log_dir.glob("session_summary_*.json"):
            try:
                with open(file, 'r', encoding='utf-8') as f:
                    summary = json.load(f)
                    sessions.append({
                        "session_id": summary.get("session_id"),
                        "start_time": summary.get("start_time"),
                        "end_time": summary.get("end_time"),
                        "status": "completed" if summary.get("end_time") else "running"
                    })
            except Exception as e:
                continue
        
        # Sort by start time (newest first)
        sessions.sort(key=lambda x: x.get("start_time", ""), reverse=True)
        
        return jsonify({"sessions": sessions}), 200
        
    except Exception as e:
        return jsonify({
            "success": False,
            "error": f"Failed to list sessions: {str(e)}"
        }), 500


if __name__ == '__main__':
    print("🚀 Starting Auto-Deployment API Server...")
    print("📝 API Endpoints:")
    print("  POST /deploy - Deploy application (synchronous)")
    print("  POST /deploy/async - Deploy application (asynchronous)")
    print("  GET /deploy/status/<task_id> - Get async deployment status")
    print("  GET /logs/<session_id> - Get deployment logs")
    print("  GET /sessions - List all deployment sessions")
    print("  GET /health - Health check")
    print()
    
    app.run(host='0.0.0.0', port=8080, debug=True)
