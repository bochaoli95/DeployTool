# app/api_schemas.py
"""
API request and response schemas
"""
from typing import Optional, Dict, Any, List
from pydantic import BaseModel, Field


class DeployRequest(BaseModel):
    """Deployment request schema"""
    input: str = Field(..., description="User input for deployment (e.g., 'https://github.com/user/repo azure')")
    session_id: Optional[str] = Field(None, description="Optional session ID for tracking")


class DeployResponse(BaseModel):
    """Deployment response schema"""
    success: bool = Field(..., description="Whether the deployment was successful")
    session_id: str = Field(..., description="Session ID for this deployment")
    deployment_url: Optional[str] = Field(None, description="URL of the deployed application")
    deployment_result: Optional[Dict[str, Any]] = Field(None, description="Detailed deployment result")
    terraform_outputs: Optional[Dict[str, Any]] = Field(None, description="Terraform outputs")
    error: Optional[str] = Field(None, description="Error message if deployment failed")


class AsyncDeployResponse(BaseModel):
    """Asynchronous deployment response schema"""
    success: bool = Field(..., description="Whether the deployment request was accepted")
    task_id: str = Field(..., description="Task ID for tracking the deployment")
    status: str = Field(..., description="Current status of the deployment")
    message: str = Field(..., description="Status message")


class DeploymentStatusResponse(BaseModel):
    """Deployment status response schema"""
    success: bool = Field(..., description="Whether the status request was successful")
    task_id: Optional[str] = Field(None, description="Task ID")
    deployment_url: Optional[str] = Field(None, description="URL of the deployed application")
    deployment_result: Optional[Dict[str, Any]] = Field(None, description="Detailed deployment result")
    terraform_outputs: Optional[Dict[str, Any]] = Field(None, description="Terraform outputs")
    error: Optional[str] = Field(None, description="Error message if deployment failed")


class SessionInfo(BaseModel):
    """Session information schema"""
    session_id: str = Field(..., description="Session ID")
    start_time: str = Field(..., description="Session start time")
    end_time: Optional[str] = Field(None, description="Session end time")
    status: str = Field(..., description="Session status (running/completed)")


class SessionsResponse(BaseModel):
    """Sessions list response schema"""
    sessions: List[SessionInfo] = Field(..., description="List of deployment sessions")


class LogsResponse(BaseModel):
    """Logs response schema"""
    session_id: str = Field(..., description="Session ID")
    log_file_exists: bool = Field(..., description="Whether log file exists")
    summary_file_exists: bool = Field(..., description="Whether summary file exists")
    summary: Optional[Dict[str, Any]] = Field(None, description="Session summary")
    log_content: Optional[str] = Field(None, description="Log file content")


class HealthResponse(BaseModel):
    """Health check response schema"""
    status: str = Field(..., description="Service status")
    service: str = Field(..., description="Service name")
    timestamp: float = Field(..., description="Current timestamp")


class ErrorResponse(BaseModel):
    """Error response schema"""
    success: bool = Field(False, description="Always false for error responses")
    error: str = Field(..., description="Error message")
    session_id: Optional[str] = Field(None, description="Session ID if available")
