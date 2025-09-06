from .schemas import IntentSpec, RepoSpec, PlanSpec, DeploymentType, CloudProvider


class DeploymentPlanner:
    """Deployment planner"""
    
    # Cloud provider default configuration
    CLOUD_DEFAULTS = {
        CloudProvider.aws: {
            "default_region": "us-east-1",
            "vm_instance_types": {
                "small": "t3.micro",
                "medium": "t3.small", 
                "large": "t3.medium"
            },
            "container_instance_types": {
                "small": "t3.small",
                "medium": "t3.medium",
                "large": "t3.large"
            }
        },
        CloudProvider.azure: {
            "default_region": "eastus",
            "vm_instance_types": {
                "small": "Standard_B1s",
                "medium": "Standard_B2s",
                "large": "Standard_B4ms"
            },
            "container_instance_types": {
                "small": "Standard_B2s",
                "medium": "Standard_B4ms", 
                "large": "Standard_B8ms"
            }
        },
        CloudProvider.gcp: {
            "default_region": "us-central1",
            "vm_instance_types": {
                "small": "e2-micro",
                "medium": "e2-small",
                "large": "e2-medium"
            },
            "container_instance_types": {
                "small": "e2-small",
                "medium": "e2-medium",
                "large": "e2-standard-2"
            }
        }
    }
    
    @classmethod
    def determine_deployment_type(cls, intent: IntentSpec, repo: RepoSpec) -> str:
        """Determine deployment type"""
        # If user explicitly specified deployment type, use user's choice
        if intent.deployment_type and intent.deployment_type != DeploymentType.auto:
            return intent.deployment_type.value
        
        # Automatically select deployment type
        if repo.dockerized or repo.has_dockerfile:
            return "container"
        elif repo.language in ["python", "node", "java"]:
            # Choose based on application complexity
            if len(repo.dependencies) > 10:  # Complex applications use containers
                return "container"
            else:  # Simple applications use VM
                return "vm"
        else:
            return "vm"  # Default to VM
    
    @classmethod
    def get_instance_type(cls, intent: IntentSpec, repo: RepoSpec, deployment_type: str) -> str:
        """Get instance type"""
        cloud_config = cls.CLOUD_DEFAULTS.get(intent.cloud, cls.CLOUD_DEFAULTS[CloudProvider.aws])
        
        # Determine instance size based on dependency count and language
        if len(repo.dependencies) > 15:
            size = "large"
        elif len(repo.dependencies) > 5:
            size = "medium"
        else:
            size = "small"
        
        if deployment_type == "container":
            return cloud_config["container_instance_types"][size]
        else:
            return cloud_config["vm_instance_types"][size]
    
    @classmethod
    def determine_database_requirements(cls, intent: IntentSpec, repo: RepoSpec) -> tuple[bool, str]:
        """Determine database requirements"""
        needs_db = False
        db_engine = None
        
        # Check user preferences
        if intent.prefer_db and intent.prefer_db != "none":
            needs_db = True
            db_engine = intent.prefer_db
        
        # Infer database requirements from dependencies
        if not needs_db:
            db_indicators = {
                "postgres": ["psycopg2", "postgresql", "pg", "sqlalchemy"],
                "mysql": ["mysql", "pymysql", "mysqlclient", "sqlalchemy"],
                "mongo": ["pymongo", "motor", "mongoengine"]
            }
            
            for engine, indicators in db_indicators.items():
                if any(indicator in dep.lower() for dep in repo.dependencies for indicator in indicators):
                    needs_db = True
                    db_engine = engine
                    break
        
        return needs_db, db_engine
    
    @classmethod
    def determine_storage_requirements(cls, repo: RepoSpec) -> tuple[bool, str]:
        """Determine storage requirements"""
        needs_storage = False
        storage_type = None
        
        # Infer storage requirements from dependencies
        storage_indicators = {
            "s3": ["boto3", "aws-sdk", "s3"],
            "blob": ["azure-storage", "azure-blob"]
        }
        
        for storage, indicators in storage_indicators.items():
            if any(indicator in dep.lower() for dep in repo.dependencies for indicator in indicators):
                needs_storage = True
                storage_type = storage
                break
        
        return needs_storage, storage_type
    
    @classmethod
    def determine_load_balancer_requirements(cls, repo: RepoSpec, deployment_type: str) -> bool:
        """Determine load balancer requirements"""
        # Container deployments usually need load balancer
        if deployment_type == "container":
            return True
        
        # Complex applications may need load balancer
        if len(repo.dependencies) > 10:
            return True
        
        return False


def make_plan(intent: IntentSpec, repo: RepoSpec, repo_url: str) -> PlanSpec:
    """Create deployment plan"""
    import time
    import hashlib
    
    planner = DeploymentPlanner()
    
    # Determine deployment type
    deployment_type = planner.determine_deployment_type(intent, repo)
    
    # Get instance type
    instance_type = planner.get_instance_type(intent, repo, deployment_type)
    
    # Determine database requirements
    needs_db, db_engine = planner.determine_database_requirements(intent, repo)
    
    # Determine storage requirements
    needs_storage, storage_type = planner.determine_storage_requirements(repo)
    
    # Determine load balancer requirements
    needs_lb = planner.determine_load_balancer_requirements(repo, deployment_type)
    
    # Determine port - use enhanced port detection
    from .enhanced_deployment_strategies import EnhancedDeploymentStrategyFactory
    strategy = EnhancedDeploymentStrategyFactory.get_strategy(repo, PlanSpec(repo_url=repo_url))
    app_port = strategy.detect_port(repo)
    
    # Determine replica count (based on deployment type)
    replicas = 1
    if deployment_type == "container":
        replicas = 2 if len(repo.dependencies) > 10 else 1
    
    # Generate unique resource group name
    timestamp = str(int(time.time()))
    repo_hash = hashlib.md5(repo_url.encode()).hexdigest()[:8]
    resource_group_name = f"autodeploy-{repo_hash}-{timestamp}"
    
    # Create deployment plan
    plan = PlanSpec(
        cloud=intent.cloud.value,
        region=intent.region,
        deployment_type=deployment_type,
        repo_url=repo_url,
        instance_type=instance_type,
        replicas=replicas,
        app_port=app_port,
        start_module=repo.start_module or "app",
        start_app=repo.start_app or "app",
        needs_db=needs_db,
        db_engine=db_engine,
        needs_storage=needs_storage,
        storage_type=storage_type,
        needs_lb=needs_lb,
        healthcheck_path="/health" if repo.framework in ["flask", "fastapi", "django"] else "/",
        healthcheck_timeout=60,
        resource_group_name=resource_group_name
    )
    
    return plan
