# app/enhanced_deployment_strategies.py
from abc import ABC, abstractmethod
from typing import Dict, List, Optional, Tuple
from .schemas import RepoSpec, PlanSpec
from .readme_analyzer import ReadmeDeploymentMerger
import re
import os


class EnhancedDeploymentStrategy(ABC):
    """Enhanced deployment strategy base class"""
    
    @abstractmethod
    def detect_port(self, repo: RepoSpec) -> int:
        """Detect application port"""
        pass
    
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
    
    @abstractmethod
    def get_service_config(self, repo: RepoSpec, plan: PlanSpec) -> Dict[str, str]:
        """Get service configuration"""
        pass


class PythonDeploymentStrategy(EnhancedDeploymentStrategy):
    """Python application deployment strategy"""
    
    def detect_port(self, repo: RepoSpec) -> int:
        """Detect Python application port"""
        # Check port in environment variables or configuration files
        if repo.port:
            return repo.port
        
        # Common Python framework default ports
        port_mapping = {
            "flask": 5000,
            "fastapi": 8000,
            "django": 8000,
            "tornado": 8888,
            "bottle": 8080,
        }
        
        if repo.framework in port_mapping:
            return port_mapping[repo.framework]
        
        return 8000  # Default port
    
    def get_install_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        commands = [
            "# Install Python and pip",
            "sudo apt-get update && sudo apt-get install -y python3 python3-pip",
            "python3 -m pip install --upgrade pip",
        ]
        
        # Install specific dependencies based on framework
        if repo.framework == "flask":
            commands.extend([
                "pip3 install flask gunicorn",
                "pip3 install flask-cors flask-restful" if "api" in repo.start_module.lower() else ""
            ])
        elif repo.framework == "fastapi":
            commands.extend([
                "pip3 install fastapi uvicorn",
                "pip3 install pydantic python-multipart"
            ])
        elif repo.framework == "django":
            commands.extend([
                "pip3 install django gunicorn",
                "pip3 install django-cors-headers django-rest-framework" if "api" in repo.start_module.lower() else ""
            ])
        elif repo.framework == "tornado":
            commands.extend([
                "pip3 install tornado"
            ])
        elif repo.framework == "bottle":
            commands.extend([
                "pip3 install bottle"
            ])
        else:
            commands.append("pip3 install gunicorn")
        
        # Install project dependencies
        if repo.dependencies:
            commands.append("pip3 install -r requirements.txt")
        else:
            # Try to install common dependencies
            commands.extend([
                "pip3 install requests",
                "pip3 install python-dotenv"
            ])
        
        return [cmd for cmd in commands if cmd]  # Filter empty strings
    
    def get_start_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        commands = []
        
        if repo.framework == "flask":
            app_name = f"{repo.start_module}:{repo.start_app}" if repo.start_app else f"{repo.start_module}:app"
            commands.extend([
                f"nohup gunicorn {app_name} --bind 0.0.0.0:{plan.app_port} --workers 2 --timeout 120 --daemon",
                f"echo 'Flask app started on port {plan.app_port}'"
            ])
            
        elif repo.framework == "fastapi":
            app_name = f"{repo.start_module}:{repo.start_app}" if repo.start_app else f"{repo.start_module}:app"
            commands.extend([
                f"nohup uvicorn {app_name} --host 0.0.0.0 --port {plan.app_port} --workers 2 --daemon",
                f"echo 'FastAPI app started on port {plan.app_port}'"
            ])
            
        elif repo.framework == "django":
            commands.extend([
                "python3 manage.py collectstatic --noinput",
                "python3 manage.py migrate --noinput",
                f"nohup gunicorn {repo.start_module}.wsgi:application --bind 0.0.0.0:{plan.app_port} --workers 2 --timeout 120 --daemon",
                f"echo 'Django app started on port {plan.app_port}'"
            ])
            
        elif repo.framework == "tornado":
            commands.extend([
                f"nohup python3 {repo.start_module}.py --port={plan.app_port} > server.log 2>&1 &",
                f"echo 'Tornado app started on port {plan.app_port}'"
            ])
            
        elif repo.framework == "bottle":
            commands.extend([
                f"nohup python3 {repo.start_module}.py --port={plan.app_port} > server.log 2>&1 &",
                f"echo 'Bottle app started on port {plan.app_port}'"
            ])
        else:
            # Generic Python application
            if repo.start_module and repo.start_app:
                commands.extend([
                    f"nohup python3 -m {repo.start_module}.{repo.start_app} --port {plan.app_port} > server.log 2>&1 &",
                    f"echo 'Python app started on port {plan.app_port}'"
                ])
            elif repo.start_module:
                commands.extend([
                    f"nohup python3 {repo.start_module}.py --port {plan.app_port} > server.log 2>&1 &",
                    f"echo 'Python app started on port {plan.app_port}'"
                ])
            else:
                commands.extend([
                    f"nohup python3 -m http.server {plan.app_port} > server.log 2>&1 &",
                    f"echo 'HTTP server started on port {plan.app_port}'"
                ])
        
        return commands
    
    def get_health_check_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        health_paths = ["/health", "/healthz", "/ping", "/status", "/"]
        
        commands = []
        for path in health_paths:
            commands.append(f"curl -f http://localhost:{plan.app_port}{path} || echo 'Health check failed for {path}'")
        
        return commands
    
    def get_service_config(self, repo: RepoSpec, plan: PlanSpec) -> Dict[str, str]:
        return {
            "service_type": "python",
            "framework": repo.framework or "generic",
            "port": str(plan.app_port),
            "start_module": repo.start_module or "app",
            "start_app": repo.start_app or "app"
        }


class NodeJSDeploymentStrategy(EnhancedDeploymentStrategy):
    """Node.js application deployment strategy"""
    
    def detect_port(self, repo: RepoSpec) -> int:
        """Detect Node.js application port"""
        if repo.port:
            return repo.port
        
        # Common Node.js framework default ports
        port_mapping = {
            "express": 3000,
            "koa": 3000,
            "hapi": 3000,
            "fastify": 3000,
            "next": 3000,
            "nuxt": 3000,
            "sails": 1337,
        }
        
        if repo.framework in port_mapping:
            return port_mapping[repo.framework]
        
        return 3000  # Default port
    
    def get_install_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        commands = [
            "# Install Node.js",
            "curl -fsSL https://deb.nodesource.com/setup_18.x | sudo -E bash -",
            "sudo apt-get install -y nodejs",
            "npm install -g pm2",  # Process manager
        ]
        
        # Install specific dependencies based on framework
        if repo.framework == "express":
            commands.append("npm install express")
        elif repo.framework == "koa":
            commands.append("npm install koa")
        elif repo.framework == "hapi":
            commands.append("npm install @hapi/hapi")
        elif repo.framework == "fastify":
            commands.append("npm install fastify")
        elif repo.framework == "next":
            commands.append("npm install next react react-dom")
        elif repo.framework == "nuxt":
            commands.append("npm install nuxt")
        elif repo.framework == "sails":
            commands.append("npm install sails")
        
        # Install project dependencies
        if repo.dependencies:
            commands.append("npm install")
        else:
            commands.append("npm install")  # Try to install dependencies from package.json
        
        return commands
    
    def get_start_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        commands = []
        
        if repo.framework == "next":
            commands.extend([
                "npm run build",
                f"nohup npm start > server.log 2>&1 &",
                f"echo 'Next.js app started on port {plan.app_port}'"
            ])
        elif repo.framework == "nuxt":
            commands.extend([
                "npm run build",
                f"nohup npm start > server.log 2>&1 &",
                f"echo 'Nuxt.js app started on port {plan.app_port}'"
            ])
        else:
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
                "fi",
                f"echo 'Node.js app started on port {plan.app_port}'"
            ])
        
        return commands
    
    def get_health_check_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        health_paths = ["/health", "/healthz", "/ping", "/status", "/"]
        
        commands = []
        for path in health_paths:
            commands.append(f"curl -f http://localhost:{plan.app_port}{path} || echo 'Health check failed for {path}'")
        
        return commands
    
    def get_service_config(self, repo: RepoSpec, plan: PlanSpec) -> Dict[str, str]:
        return {
            "service_type": "nodejs",
            "framework": repo.framework or "express",
            "port": str(plan.app_port),
            "start_module": repo.start_module or "app",
            "start_app": repo.start_app or "app"
        }


class JavaDeploymentStrategy(EnhancedDeploymentStrategy):
    """Java application deployment strategy"""
    
    def detect_port(self, repo: RepoSpec) -> int:
        """Detect Java application port"""
        if repo.port:
            return repo.port
        
        # Common Java framework default ports
        port_mapping = {
            "springboot": 8080,
            "spring": 8080,
            "tomcat": 8080,
            "jetty": 8080,
            "play": 9000,
            "vertx": 8080,
        }
        
        if repo.framework in port_mapping:
            return port_mapping[repo.framework]
        
        return 8080 
    
    def get_install_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        commands = [
            "# Install Java and Maven",
            "sudo apt-get update && sudo apt-get install -y openjdk-11-jdk maven",
            "export JAVA_HOME=/usr/lib/jvm/java-11-openjdk-amd64",
            "export PATH=$PATH:$JAVA_HOME/bin",
            "echo 'export JAVA_HOME=/usr/lib/jvm/java-11-openjdk-amd64' >> ~/.bashrc",
            "echo 'export PATH=$PATH:$JAVA_HOME/bin' >> ~/.bashrc",
        ]
        
        # Install specific dependencies based on framework
        if repo.framework == "springboot":
            commands.extend([
                "mvn clean install -DskipTests",
                "mvn clean package -DskipTests"
            ])
        elif repo.framework == "spring":
            commands.extend([
                "mvn clean install -DskipTests",
                "mvn clean package -DskipTests"
            ])
        elif repo.framework == "play":
            commands.extend([
                "curl -sSL https://downloads.lightbend.com/play/play-2.8.0.zip -o play.zip",
                "unzip play.zip",
                "export PATH=$PATH:$(pwd)/play-2.8.0/bin"
            ])
        else:
            commands.append("mvn clean package -DskipTests")
        
        return commands
    
    def get_start_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        commands = []
        
        if repo.framework == "springboot":
            commands.extend([
                "# Find and start Spring Boot application",
                "JAR_FILE=$(find target -name '*.jar' -type f | head -1)",
                "if [ -n \"$JAR_FILE\" ]; then",
                f"  nohup java -jar \"$JAR_FILE\" --server.port={plan.app_port} > server.log 2>&1 &",
                "  echo \"Spring Boot app started on port {plan.app_port} using $JAR_FILE\"",
                "else",
                "  echo \"No JAR file found in target directory\"",
                "  ls -la target/",
                "  exit 1",
                "fi"
            ])
        elif repo.framework == "spring":
            commands.extend([
                "# Find and start Spring application",
                "JAR_FILE=$(find target -name '*.jar' -type f | head -1)",
                "if [ -n \"$JAR_FILE\" ]; then",
                f"  nohup java -jar \"$JAR_FILE\" --server.port={plan.app_port} > server.log 2>&1 &",
                "  echo \"Spring app started on port {plan.app_port} using $JAR_FILE\"",
                "else",
                "  echo \"No JAR file found in target directory\"",
                "  ls -la target/",
                "  exit 1",
                "fi"
            ])
        elif repo.framework == "play":
            commands.extend([
                f"nohup play run -Dhttp.port={plan.app_port} > server.log 2>&1 &",
                f"echo 'Play app started on port {plan.app_port}'"
            ])
        else:
            commands.extend([
                "# Find and start Java application",
                "JAR_FILE=$(find target -name '*.jar' -type f | head -1)",
                "if [ -n \"$JAR_FILE\" ]; then",
                f"  nohup java -jar \"$JAR_FILE\" --server.port={plan.app_port} > server.log 2>&1 &",
                "  echo \"Java app started on port {plan.app_port} using $JAR_FILE\"",
                "else",
                "  echo \"No JAR file found in target directory\"",
                "  ls -la target/",
                "  exit 1",
                "fi"
            ])
        
        return commands
    
    def get_health_check_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        health_paths = ["/actuator/health", "/health", "/healthz", "/ping", "/status", "/"]
        
        commands = []
        for path in health_paths:
            commands.append(f"curl -f http://localhost:{plan.app_port}{path} || echo 'Health check failed for {path}'")
        
        return commands
    
    def get_service_config(self, repo: RepoSpec, plan: PlanSpec) -> Dict[str, str]:
        return {
            "service_type": "java",
            "framework": repo.framework or "springboot",
            "port": str(plan.app_port),
            "start_module": repo.start_module or "Application",
            "start_app": repo.start_app or "Application"
        }


class DockerDeploymentStrategy(EnhancedDeploymentStrategy):
    """Docker deployment strategy"""
    
    def detect_port(self, repo: RepoSpec) -> int:
        """Detect Docker application port"""
        if repo.port:
            return repo.port
        
        # Try to parse port from Dockerfile
        # More complex port detection logic can be added here
        return 8080  # Default port
    
    def get_install_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        return [
            "# Install Docker",
            "sudo apt-get update && sudo apt-get install -y docker.io",
            "systemctl start docker",
            "systemctl enable docker",
            "usermod -a -G docker ec2-user",
        ]
    
    def get_start_commands(self, repo: RepoSpec, plan: PlanSpec) -> List[str]:
        commands = [
            "if [ -f Dockerfile ]; then",
            "  docker build -t app .",
            f"  docker run -d -p {plan.app_port}:{plan.app_port} --name app-container app",
            "  echo 'Docker app started on port {plan.app_port}'",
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
    
    def get_service_config(self, repo: RepoSpec, plan: PlanSpec) -> Dict[str, str]:
        return {
            "service_type": "docker",
            "framework": "containerized",
            "port": str(plan.app_port),
            "start_module": "container",
            "start_app": "container"
        }


class EnhancedDeploymentStrategyFactory:
    """Enhanced deployment strategy factory"""
    
    _strategies = {
        "python": PythonDeploymentStrategy(),
        "node": NodeJSDeploymentStrategy(),
        "java": JavaDeploymentStrategy(),
        "docker": DockerDeploymentStrategy(),
    }
    
    @classmethod
    def get_strategy(cls, repo: RepoSpec, plan: PlanSpec) -> EnhancedDeploymentStrategy:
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
    def detect_and_set_port(cls, repo: RepoSpec, plan: PlanSpec) -> PlanSpec:
        """Detect and set application port"""
        strategy = cls.get_strategy(repo, plan)
        detected_port = strategy.detect_port(repo)
        
        # Update port in plan
        plan.app_port = detected_port
        plan.ports = [detected_port]
        
        return plan
    
    @classmethod
    def generate_enhanced_deployment_script(cls, repo: RepoSpec, plan: PlanSpec, repo_path: str = None) -> str:
        """Generate enhanced deployment script"""
        strategy = cls.get_strategy(repo, plan)
        
        # Detect and set port
        plan = cls.detect_and_set_port(repo, plan)
        
        # Analyze README file (if repo_path is provided)
        readme_info = {}
        if repo_path:
            try:
                merger = ReadmeDeploymentMerger()
                readme_info = merger.merge_with_template(repo_path, repo, plan)
                print(f"📖 README analysis completed, extracted {len(readme_info.get('install_commands', []))} installation commands")
            except Exception as e:
                print(f"⚠️  README analysis failed: {e}")
                readme_info = {}
        
        script_lines = [
            "#!/bin/bash",
            "set -euo pipefail",
            "",
            "# System update and basic tool installation",
            "sudo apt-get update -y",
            "sudo apt-get install -y git curl wget unzip python3-pip python3-venv",
            "# Create Python virtual environment",
            "python3 -m venv /home/azureuser/venv",
            "# Activate virtual environment and install basic packages",
            "source /home/azureuser/venv/bin/activate",
            "pip install --upgrade pip",
            "pip install gunicorn",
            "",
            "# Get code",
            "cd /home/azureuser",
            "if [ ! -d 'app' ]; then",
            f"  git clone '{plan.repo_url}' app",
            "else",
            "  cd app && git pull && cd ..",
            "fi",
            "cd app",
            "",
            "# Install dependencies",
            "# Activate virtual environment",
            "source /home/azureuser/venv/bin/activate",
        ]
        
        # Add installation commands (prioritize commands from README)
        install_commands = readme_info.get('install_commands', [])
        if install_commands:
            script_lines.append("# Use installation commands from README")
            for cmd in install_commands:
                script_lines.append(cmd)
        else:
            script_lines.append("# Use default installation commands")
            for cmd in strategy.get_install_commands(repo, plan):
                script_lines.append(cmd)
        
        # Add build commands (if any)
        build_commands = readme_info.get('build_commands', [])
        if build_commands:
            script_lines.extend([
                "",
                "# Build application",
            ])
            for cmd in build_commands:
                script_lines.append(cmd)
        
        script_lines.extend([
            "",
            "# Start application",
            "# Activate virtual environment",
            "source /home/azureuser/venv/bin/activate",
        ])
        
        # Add startup commands (prioritize commands from README)
        start_commands = readme_info.get('start_commands', [])
        if start_commands:
            script_lines.append("# Use startup commands from README")
            for cmd in start_commands:
                script_lines.append(cmd)
        else:
            script_lines.append("# Use default startup commands")
            for cmd in strategy.get_start_commands(repo, plan):
                script_lines.append(cmd)
        
        script_lines.extend([
            "",
            "# Wait for application startup",
            "sleep 15",
            "",
            "# Health check",
        ])
        
        # Add health check commands (prioritize endpoints from README)
        health_endpoints = readme_info.get('health_check_endpoints', [])
        if health_endpoints:
            script_lines.append("# Use health check endpoints from README")
            for endpoint in health_endpoints:
                script_lines.append(f"curl -f http://localhost:{plan.app_port}{endpoint} || echo 'Health check failed for {endpoint}'")
        else:
            script_lines.append("# Use default health check")
            for cmd in strategy.get_health_check_commands(repo, plan):
                script_lines.append(cmd)
        
        # Get service configuration
        service_config = strategy.get_service_config(repo, plan)
        
        # Set auto-start on boot based on service type
        if service_config['service_type'] == 'java':
            startup_cmd = f"@reboot cd /home/azureuser/app && JAR_FILE=$(find target -name '*.jar' -type f | head -1) && nohup java -jar \"$JAR_FILE\" --server.port={plan.app_port} > server.log 2>&1 &"
        elif service_config['service_type'] == 'python':
            if repo.framework == 'flask':
                startup_cmd = f"@reboot cd /home/azureuser/app/app && source /home/azureuser/venv/bin/activate && nohup gunicorn app:app --bind 0.0.0.0:{plan.app_port} --workers 2 --timeout 120 --daemon > server.log 2>&1 &"
            else:
                startup_cmd = f"@reboot cd /home/azureuser/app && source /home/azureuser/venv/bin/activate && nohup python3 -m http.server {plan.app_port} > server.log 2>&1 &"
        elif service_config['service_type'] == 'node':
            startup_cmd = f"@reboot cd /home/azureuser/app && nohup npm start > server.log 2>&1 &"
        else:
            startup_cmd = f"@reboot cd /home/azureuser/app && source /home/azureuser/venv/bin/activate && nohup python3 -m http.server {plan.app_port} > server.log 2>&1 &"
        
        script_lines.extend([
            "",
            "# Set auto-start on boot",
            f"echo '{startup_cmd}' | crontab -",
            "",
            "# Output service information",
            f"echo 'Service Type: {service_config['service_type']}'",
            f"echo 'Framework: {service_config['framework']}'",
            f"echo 'Port: {service_config['port']}'",
            f"echo 'Start Module: {service_config['start_module']}'",
            f"echo 'Start App: {service_config['start_app']}'",
            "",
            "echo 'Deployment completed successfully!'"
        ])
        
        return "\n".join(script_lines)
