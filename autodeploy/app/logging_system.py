# app/logging_system.py
import logging
import json
import os
import time
from datetime import datetime
from typing import Dict, Any, Optional
from pathlib import Path


class DeploymentLogger:
    """Deployment logging system for tracking user inputs and key steps"""
    
    def __init__(self, log_dir: str = "logs"):
        self.log_dir = Path(log_dir)
        self.log_dir.mkdir(exist_ok=True)
        
        # Create timestamp for this session
        self.session_id = datetime.now().strftime("%Y%m%d_%H%M%S")
        self.session_log_file = self.log_dir / f"deployment_session_{self.session_id}.log"
        
        # Setup logging configuration
        self._setup_logging()
        
        # Session data storage
        self.session_data = {
            "session_id": self.session_id,
            "start_time": datetime.now().isoformat(),
            "user_inputs": [],
            "key_steps": [],
            "deployment_result": None,
            "end_time": None
        }
    
    def _setup_logging(self):
        """Setup logging configuration"""
        # Create formatter
        formatter = logging.Formatter(
            '%(asctime)s - %(name)s - %(levelname)s - %(message)s'
        )
        
        # Setup file handler
        file_handler = logging.FileHandler(self.session_log_file, encoding='utf-8')
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)
        
        # Setup console handler
        console_handler = logging.StreamHandler()
        console_handler.setLevel(logging.INFO)
        console_handler.setFormatter(formatter)
        
        # Setup logger
        self.logger = logging.getLogger(f"deployment_{self.session_id}")
        self.logger.setLevel(logging.INFO)
        self.logger.addHandler(file_handler)
        self.logger.addHandler(console_handler)
        
        # Prevent duplicate logs
        self.logger.propagate = False
    
    def log_user_input(self, input_type: str, content: str, context: Optional[Dict] = None):
        """Log user input with context"""
        input_record = {
            "timestamp": datetime.now().isoformat(),
            "type": input_type,
            "content": content,
            "context": context or {}
        }
        
        self.session_data["user_inputs"].append(input_record)
        
        self.logger.info(f"USER_INPUT - {input_type}: {content}")
        if context:
            self.logger.info(f"USER_INPUT_CONTEXT: {json.dumps(context, ensure_ascii=False)}")
    
    def log_key_step(self, step_name: str, step_data: Dict[str, Any], status: str = "info"):
        """Log key deployment steps"""
        step_record = {
            "timestamp": datetime.now().isoformat(),
            "step_name": step_name,
            "status": status,
            "data": step_data
        }
        
        self.session_data["key_steps"].append(step_record)
        
        # Log based on status
        if status == "error":
            self.logger.error(f"STEP_ERROR - {step_name}: {json.dumps(step_data, ensure_ascii=False)}")
        elif status == "warning":
            self.logger.warning(f"STEP_WARNING - {step_name}: {json.dumps(step_data, ensure_ascii=False)}")
        else:
            self.logger.info(f"STEP_INFO - {step_name}: {json.dumps(step_data, ensure_ascii=False)}")
    
    def log_deployment_result(self, result: Dict[str, Any]):
        """Log final deployment result"""
        self.session_data["deployment_result"] = result
        self.session_data["end_time"] = datetime.now().isoformat()
        
        self.logger.info(f"DEPLOYMENT_RESULT: {json.dumps(result, ensure_ascii=False)}")
        
        # Save session summary
        self._save_session_summary()
    
    def log_error(self, error_type: str, error_message: str, error_details: Optional[Dict] = None):
        """Log errors with details"""
        error_record = {
            "timestamp": datetime.now().isoformat(),
            "error_type": error_type,
            "error_message": error_message,
            "error_details": error_details or {}
        }
        
        self.logger.error(f"ERROR - {error_type}: {error_message}")
        if error_details:
            self.logger.error(f"ERROR_DETAILS: {json.dumps(error_details, ensure_ascii=False)}")
    
    def log_performance(self, operation: str, duration: float, details: Optional[Dict] = None):
        """Log performance metrics"""
        perf_record = {
            "timestamp": datetime.now().isoformat(),
            "operation": operation,
            "duration_seconds": duration,
            "details": details or {}
        }
        
        self.logger.info(f"PERFORMANCE - {operation}: {duration:.2f}s")
        if details:
            self.logger.info(f"PERFORMANCE_DETAILS: {json.dumps(details, ensure_ascii=False)}")
    
    def _save_session_summary(self):
        """Save session summary to JSON file"""
        summary_file = self.log_dir / f"session_summary_{self.session_id}.json"
        with open(summary_file, 'w', encoding='utf-8') as f:
            json.dump(self.session_data, f, indent=2, ensure_ascii=False)
        
        self.logger.info(f"Session summary saved to: {summary_file}")
    
    def get_session_summary(self) -> Dict[str, Any]:
        """Get current session summary"""
        return self.session_data.copy()
    
    def close(self):
        """Close logging session"""
        if not self.session_data["end_time"]:
            self.session_data["end_time"] = datetime.now().isoformat()
            self._save_session_summary()
        
        # Close handlers
        for handler in self.logger.handlers:
            handler.close()
            self.logger.removeHandler(handler)


# Global logger instance
_deployment_logger: Optional[DeploymentLogger] = None


def get_logger() -> DeploymentLogger:
    """Get global deployment logger instance"""
    global _deployment_logger
    if _deployment_logger is None:
        _deployment_logger = DeploymentLogger()
    return _deployment_logger


def init_logging(log_dir: str = "logs") -> DeploymentLogger:
    """Initialize global deployment logger"""
    global _deployment_logger
    _deployment_logger = DeploymentLogger(log_dir)
    return _deployment_logger


def close_logging():
    """Close global deployment logger"""
    global _deployment_logger
    if _deployment_logger:
        _deployment_logger.close()
        _deployment_logger = None


# Context manager for logging
class LoggingContext:
    """Context manager for deployment logging"""
    
    def __init__(self, log_dir: str = "logs"):
        self.log_dir = log_dir
        self.logger = None
    
    def __enter__(self):
        self.logger = init_logging(self.log_dir)
        return self.logger
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type:
            self.logger.log_error(
                "context_exit_error",
                f"Exception in logging context: {exc_val}",
                {"exception_type": str(exc_type), "traceback": str(exc_tb)}
            )
        close_logging()
