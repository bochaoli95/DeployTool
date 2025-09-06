# app/deployment_strategies.py
from abc import ABC, abstractmethod
from typing import Dict, List, Optional
from .schemas import RepoSpec, PlanSpec


class DeploymentStrategy(ABC):
    """Deployment strategy base class"""
    
    @abstractmethod
    def get_install_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        """Get commands to install dependencies"""
        pass
    
    @abstractmethod
    def get_start_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        """Get commands to start the application"""
        pass
    
    @abstractmethod
    def get_health_check_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        """Get health check commands"""
        pass


class PythonDeploymentStrategy(DeploymentStrategy):
    """Python application deployment strategy"""
    
    def get_install_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        commands = [
            "python3 -m pip install --upgrade pip",
        ]
        
        if repo.dependencies:
            # If there is requirements.txt, install dependencies
            commands.append("pip3 install -r requirements.txt")
            commands.append("pip3 install gunicorn")  # Production WSGI server
        else:
            # Install basic dependencies based on framework
            if repo.framework == "flask":
                commands.extend(["pip3 install flask gunicorn"])
            elif repo.framework == "fastapi":
                commands.extend(["pip3 install fastapi uvicorn"])
            elif repo.framework == "django":
                commands.extend(["pip3 install django gunicorn"])
            else:
                commands.append("pip3 install gunicorn")
        
        return commands
    
    def get_start_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        commands = []
        
        if repo.framework == "flask":
            # Flask application
            app_name = f"{repo.start_module}:{repo.start_app}" if repo.start_app else f"{repo.start_module}:app"
            commands.append(f"nohup gunicorn {app_name} --bind 0.0.0.0:{plan.app_port} --workers 2 --daemon")
            
        elif repo.framework == "fastapi":
            # FastAPI application
            app_name = f"{repo.start_module}:{repo.start_app}" if repo.start_app else f"{repo.start_module}:app"
            commands.append(f"nohup uvicorn {app_name} --host 0.0.0.0 --port {plan.app_port} --daemon")
            
        elif repo.framework == "django":
            # Django application
            commands.extend([
                "python3 manage.py collectstatic --noinput",
                f"nohup gunicorn {repo.start_module}.wsgi:application --bind 0.0.0.0:{plan.app_port} --workers 2 --daemon"
            ])
        else:
            # Generic Python application
            if repo.start_module and repo.start_app:
                commands.append(f"nohup python3 -m {repo.start_module}.{repo.start_app} --port {plan.app_port} > server.log 2>&1 &")
            elif repo.start_module:
                commands.append(f"nohup python3 {repo.start_module}.py --port {plan.app_port} > server.log 2>&1 &")
            else:
                commands.append(f"nohup python3 -m http.server {plan.app_port} > server.log 2>&1 &")
        
        return commands
    
    def get_health_check_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        return [
            f"curl -f http://localhost:{plan.app_port}/health || curl -f http://localhost:{plan.app_port}/ || echo 'Health check failed'"
        ]


class NodeJSDeploymentStrategy(DeploymentStrategy):
    """Node.js application deployment strategy"""
    
    def get_install_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        commands = [
            "curl -fsSL https://rpm.nodesource.com/setup_18.x | bash -",
            "yum install -y nodejs",
            "npm install -g pm2",  # Process manager
        ]
        
        if repo.dependencies:
            commands.append("npm install")
        else:
            commands.append("npm install express")  # Install express by default
        
        return commands
    
    def get_start_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        commands = []
        
        # Check startup scripts in package.json
        commands.extend([
            "if [ -f package.json ]; then",
            "  if grep -q '\"start\"' package.json; then",
            f"    nohup npm start > server.log 2>&1 &",
            "  else",
            f"    nohup node {repo.start_module or 'app'}.js > server.log 2>&1 &",
            "  fi",
            "else",
            f"  nohup node {repo.start_module or 'app'}.js > server.log 2>&1 &",
            "fi"
        ])
        
        return commands
    
    def get_health_check_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        return [
            f"curl -f http://localhost:{plan.app_port}/health || curl -f http://localhost:{plan.app_port}/ || echo 'Health check failed'"
        ]


class JavaDeploymentStrategy(DeploymentStrategy):
    """Java application deployment strategy"""
    
    def get_install_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        commands = [
            "yum install -y java-11-openjdk java-11-openjdk-devel maven",
        ]
        
        if repo.dependencies:
            commands.append("mvn clean install -DskipTests")
        else:
            commands.append("mvn clean package -DskipTests")
        
        return commands
    
    def get_start_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        return [
            f"nohup java -jar target/*.jar --server.port={plan.app_port} > server.log 2>&1 &"
        ]
    
    def get_health_check_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        return [
            f"curl -f http://localhost:{plan.app_port}/actuator/health || curl -f http://localhost:{plan.app_port}/ || echo 'Health check failed'"
        ]


class DockerDeploymentStrategy(DeploymentStrategy):
    """Docker deployment strategy"""
    
    def get_install_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        return [
            "yum install -y docker",
            "systemctl start docker",
            "systemctl enable docker",
            "usermod -a -G docker ec2-user",
        ]
    
    def get_start_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        commands = [
            "if [ -f Dockerfile ]; then",
            "  docker build -t app .",
            f"  docker run -d -p {plan.app_port}:{plan.app_port} --name app-container app",
            "else",
            "  echo 'No Dockerfile found, falling back to direct deployment'",
            "fi"
        ]
        return commands
    
    def get_health_check_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        return [
            "docker ps | grep app-container",
            f"curl -f http://localhost:{plan.app_port}/health || curl -f http://localhost:{plan.app_port}/ || echo 'Health check failed'"
        ]


class DeploymentStrategyFactory:
    """Deployment strategy factory"""
    
    _strategies = {
        "python": PythonDeploymentStrategy(),
        "node": NodeJSDeploymentStrategy(),
        "java": JavaDeploymentStrategy(),
        "docker": DockerDeploymentStrategy(),
    }
    
    @classmethod
    def get_strategy(cls, repo: RepoSpec, plan: PlanSpec) -> DeploymentStrategy:
        """Get appropriate deployment strategy based on repository information"""
        
        # If Dockerfile is detected, prioritize Docker strategy
        if repo.dockerized or repo.has_dockerfile:
            return cls._strategies["docker"]
        
        # Choose strategy based on language
        language = repo.language.lower() if repo.language else "python"
        
        if language in ["python", "py"]:
            return cls._strategies["python"]
        elif language in ["node", "nodejs", "javascript", "js"]:
            return cls._strategies["node"]
        elif language in ["java"]:
            return cls._strategies["java"]
        else:
            # Default to Python strategy
            return cls._strategies["python"]
    
    @classmethod
    def generate_deployment_script(cls, repo: RepoSpec, plan: PlanSpec) -> str:
        """Generate complete deployment script"""
        strategy = cls.get_strategy(repo, plan)
        
        script_lines = [
            "#!/bin/bash",
            "set -euo pipefail",
            "",
            "# System update and basic tool installation",
            "yum update -y",
            "yum install -y git curl wget",
            "",
            "# Get code",
            "cd /home/ec2-user",
            "if [ ! -d 'app' ]; then",
            f"  git clone '{plan.repo_url}' app",
            "else",
            "  cd app && git pull && cd ..",
            "fi",
            "cd app",
            "",
            "# Install dependencies",
        ]
        
        # Add installation commands
        for cmd in strategy.get_install_commands(repo, plan):
            script_lines.append(cmd)
        
        script_lines.extend([
            "",
            "# Start application",
        ])
        
        # Add startup commands
        for cmd in strategy.get_start_commands(repo, plan):
            script_lines.append(cmd)
        
        script_lines.extend([
            "",
            "# Wait for application startup",
            "sleep 10",
            "",
            "# Health check",
        ])
        
        # Add health check commands
        for cmd in strategy.get_health_check_commands(repo, plan):
            script_lines.append(cmd)
        
        script_lines.extend([
            "",
            "# Set auto-start on boot",
            "echo '@reboot cd /home/ec2-user/app && nohup python3 -m http.server 80 > server.log 2>&1 &' | crontab -",
            "",
            "echo 'Deployment completed successfully!'"
        ])
        
        return "\n".join(script_lines)
