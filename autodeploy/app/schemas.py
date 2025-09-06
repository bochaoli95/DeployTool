# app/schemas.py
from pydantic import BaseModel, Field
from typing import Optional, Literal, List, Dict, Union
from enum import Enum


class DeploymentType(str, Enum):
    auto = "auto"
    vm = "vm"
    container = "container"
    serverless = "serverless"
    static = "static"


class CloudProvider(str, Enum):
    aws = "aws"
    azure = "azure"
    gcp = "gcp"


class IntentSpec(BaseModel):
    """User intent specification"""
    cloud: CloudProvider = Field(..., description="cloud is required")
    region: str = Field(..., description="region must have a value (default per cloud if not specified)")
    deployment_type: Optional[DeploymentType] = None
    prefer_db: Optional[str] = None


class RepoSpec(BaseModel):
    """Repository analysis specification"""
    language: Optional[str] = None
    framework: Optional[str] = None
    has_dockerfile: bool = False
    start_module: Optional[str] = None
    start_app: Optional[str] = None
    port: Optional[int] = None
    dependencies: List[str] = []
    dockerized: bool = False
    repo_path: Optional[str] = None  # Local repository path


class PlanSpec(BaseModel):
    """Deployment plan specification"""
    cloud: Literal["aws", "azure"] = "aws"
    region: str = "us-east-1"
    deployment_type: Literal["vm", "container", "serverless", "static"] = "vm"
    repo_url: str
    instance_type: Optional[str] = None
    replicas: int = 1
    app_port: int = 80
    start_module: str = "app"
    start_app: str = "app"
    env_vars: Dict[str, str] = {}
    user_data: Optional[str] = None
    ports: List[int] = [80]
    use_https: bool = False
    needs_db: bool = False
    db_engine: Optional[Literal["postgres", "mysql", "mongo"]] = None
    needs_storage: bool = False
    storage_type: Optional[Literal["s3", "blob"]] = None
    needs_lb: bool = False
    domain: Optional[str] = None
    healthcheck_path: str = "/"
    healthcheck_timeout: int = 60
    resource_group_name: Optional[str] = None  # For Azure resource group name


class WorkflowState(BaseModel):
    """Workflow state"""
    user_input: str = ""
    repo_url: str = ""
    intent: Dict = {}
    repo: Dict = {}
    plan: Dict = {}
    tf_dir: str = ""
    result: str = ""
    conversation: List[str] = []
    deployment_result: Optional[Dict] = None


class ValidationResult(BaseModel):
    """Validation result"""
    need: Optional[str] = None
    message: Optional[str] = None
    error: Optional[str] = None
    raw: Optional[str] = None

