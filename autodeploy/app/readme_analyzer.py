#!/usr/bin/env python3
"""
README analyzer - Extract deployment-related information from README files
"""

import re
import os
from typing import Dict, List, Optional, Any
from dataclasses import dataclass
from .config import Config
from .utils import parse_ai_json_response

@dataclass
class ReadmeDeploymentInfo:
    """Deployment information extracted from README"""
    install_commands: List[str] = None
    start_commands: List[str] = None
    dependencies: List[str] = None
    environment_variables: Dict[str, str] = None
    ports: List[int] = None
    health_check_endpoints: List[str] = None
    build_commands: List[str] = None
    docker_info: Dict[str, Any] = None
    deployment_notes: str = None

class ReadmeAnalyzer:
    """README file analyzer"""
    
    def __init__(self):
        self.config = Config()
    
    def analyze_readme(self, repo_path: str) -> ReadmeDeploymentInfo:
        """Analyze README file and extract deployment information"""
        readme_path = self._find_readme_file(repo_path)
        if not readme_path:
            return ReadmeDeploymentInfo()
        
        readme_content = self._read_readme_content(readme_path)
        if not readme_content:
            return ReadmeDeploymentInfo()
        
        # Use AI to analyze README content
        deployment_info = self._ai_analyze_readme(readme_content)
        
        # Combine with regex to extract specific information
        deployment_info = self._extract_specific_info(readme_content, deployment_info)
        
        return deployment_info
    
    def _find_readme_file(self, repo_path: str) -> Optional[str]:
        """Find README file"""
        readme_files = [
            "README.md",
            "README.rst", 
            "README.txt",
            "README",
            "readme.md",
            "readme.rst",
            "readme.txt",
            "readme"
        ]
        
        for readme_file in readme_files:
            readme_path = os.path.join(repo_path, readme_file)
            if os.path.exists(readme_path):
                return readme_path
        
        return None
    
    def _read_readme_content(self, readme_path: str) -> Optional[str]:
        """Read README file content"""
        try:
            with open(readme_path, 'r', encoding='utf-8') as f:
                return f.read()
        except UnicodeDecodeError:
            try:
                with open(readme_path, 'r', encoding='gbk') as f:
                    return f.read()
            except:
                return None
        except Exception:
            return None
    
    def _ai_analyze_readme(self, readme_content: str) -> ReadmeDeploymentInfo:
        """Use AI to analyze README content"""
        prompt = f"""
Please analyze the following README file content and extract deployment-related information. Please return the result in JSON format:

README Content:
{readme_content[:4000]}  # Limit length to avoid too many tokens

Please extract the following information:
1. install_commands: List of commands to install dependencies
2. start_commands: List of commands to start the application  
3. dependencies: List of dependency packages
4. environment_variables: Dictionary of environment variables
5. ports: List of ports used by the application
6. health_check_endpoints: List of health check endpoints
7. build_commands: List of build commands
8. docker_info: Docker-related information (if any)
9. deployment_notes: Deployment notes

Return format:
{{
    "install_commands": ["command1", "command2"],
    "start_commands": ["command1", "command2"],
    "dependencies": ["package1", "package2"],
    "environment_variables": {{"VAR1": "value1"}},
    "ports": [3000, 8080],
    "health_check_endpoints": ["/health", "/status"],
    "build_commands": ["npm run build"],
    "docker_info": {{"has_dockerfile": true, "docker_compose": false}},
    "deployment_notes": "Need to set up database connection"
}}
"""
        
        try:
            if self.config.llm is None:
                print("⚠️  LLM configuration incomplete, skipping AI analysis")
                return ReadmeDeploymentInfo()
            
            response = self.config.llm.invoke(prompt)
            result = parse_ai_json_response(response.content)
            
            return ReadmeDeploymentInfo(
                install_commands=result.get('install_commands', []),
                start_commands=result.get('start_commands', []),
                dependencies=result.get('dependencies', []),
                environment_variables=result.get('environment_variables', {}),
                ports=result.get('ports', []),
                health_check_endpoints=result.get('health_check_endpoints', []),
                build_commands=result.get('build_commands', []),
                docker_info=result.get('docker_info', {}),
                deployment_notes=result.get('deployment_notes', '')
            )
        except Exception as e:
            print(f"AI analysis of README failed: {e}")
            return ReadmeDeploymentInfo()
    
    def _extract_specific_info(self, content: str, deployment_info: ReadmeDeploymentInfo) -> ReadmeDeploymentInfo:
        """Use regex to extract specific information"""
        
        # Extract port information
        port_patterns = [
            r'port[:\s]*(\d+)',
            r':(\d+)/',
            r'localhost:(\d+)',
            r'--port[=\s]*(\d+)',
            r'PORT[=\s]*(\d+)'
        ]
        
        ports = set()
        for pattern in port_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches:
                try:
                    ports.add(int(match))
                except ValueError:
                    pass
        
        if ports:
            deployment_info.ports = list(ports)
        
        # Extract environment variables
        env_patterns = [
            r'export\s+(\w+)=(.+)',
            r'(\w+)=(.+)',
            r'ENV\s+(\w+)\s+(.+)'
        ]
        
        env_vars = {}
        for pattern in env_patterns:
            matches = re.findall(pattern, content, re.IGNORECASE)
            for match in matches:
                env_vars[match[0]] = match[1].strip()
        
        if env_vars:
            deployment_info.environment_variables = env_vars
        
        # Extract Docker information
        docker_info = {}
        if 'dockerfile' in content.lower() or 'docker file' in content.lower():
            docker_info['has_dockerfile'] = True
        if 'docker-compose' in content.lower() or 'docker compose' in content.lower():
            docker_info['docker_compose'] = True
        
        if docker_info:
            deployment_info.docker_info = docker_info
        
        return deployment_info

class ReadmeDeploymentMerger:
    """README deployment information merger"""
    
    def __init__(self):
        self.analyzer = ReadmeAnalyzer()
    
    def merge_with_template(self, repo_path: str, repo_spec, plan_spec) -> Dict[str, Any]:
        """Merge README information with existing template"""
        
        # Analyze README
        readme_info = self.analyzer.analyze_readme(repo_path)
        
        # Merge information
        merged_info = {
            'install_commands': self._merge_install_commands(repo_spec, readme_info),
            'start_commands': self._merge_start_commands(repo_spec, readme_info),
            'dependencies': self._merge_dependencies(repo_spec, readme_info),
            'environment_variables': self._merge_env_vars(plan_spec, readme_info),
            'ports': self._merge_ports(plan_spec, readme_info),
            'health_check_endpoints': self._merge_health_checks(readme_info),
            'build_commands': self._merge_build_commands(repo_spec, readme_info),
            'docker_info': readme_info.docker_info or {},
            'deployment_notes': readme_info.deployment_notes or ''
        }
        
        return merged_info
    
    def _merge_install_commands(self, repo_spec, readme_info: ReadmeDeploymentInfo) -> List[str]:
        """Merge installation commands"""
        commands = []
        
        # Add installation commands from README and adapt to environment
        if readme_info.install_commands:
            for cmd in readme_info.install_commands:
                # Adapt commands to target environment
                adapted_cmd = self._adapt_command_for_environment(cmd, repo_spec.language)
                commands.append(adapted_cmd)
        
        # Add language-based default commands
        if repo_spec.language == "python":
            if not any('pip' in cmd for cmd in commands):
                commands.append("pip3 install -r requirements.txt")
        elif repo_spec.language == "node":
            if not any('npm' in cmd for cmd in commands):
                commands.append("npm install")
        elif repo_spec.language == "java":
            if not any('mvn' in cmd for cmd in commands):
                commands.append("mvn clean install -DskipTests")
        
        return commands
    
    def _adapt_command_for_environment(self, cmd: str, language: str) -> str:
        """Adapt commands to target environment"""
        # Python command adaptation
        if language == "python":
            # pip -> pip3
            if cmd.startswith("pip ") and not cmd.startswith("pip3 "):
                cmd = cmd.replace("pip ", "pip3 ", 1)
            # python -> python3
            if cmd.startswith("python ") and not cmd.startswith("python3 "):
                cmd = cmd.replace("python ", "python3 ", 1)
            
            # Flask application special handling: convert python app.py to gunicorn startup
            if "python" in cmd and "app.py" in cmd and "gunicorn" not in cmd:
                # Extract application name
                if "app.py" in cmd:
                    cmd = "nohup gunicorn app:app --bind 0.0.0.0:5000 --workers 2 --timeout 120 --daemon > server.log 2>&1 &"
        
        # Node.js command adaptation
        elif language == "node":
            # Ensure using correct node version
            if "node " in cmd and "nodejs " not in cmd:
                cmd = cmd.replace("node ", "nodejs ", 1)
        
        # Java command adaptation
        elif language == "java":
            # Ensure using correct java version
            if "java " in cmd and "java-11" not in cmd:
                # Add JAVA_HOME setting
                if "JAVA_HOME" not in cmd:
                    cmd = f"export JAVA_HOME=/usr/lib/jvm/java-11-openjdk-amd64 && {cmd}"
        
        return cmd
    
    def _merge_start_commands(self, repo_spec, readme_info: ReadmeDeploymentInfo) -> List[str]:
        """Merge startup commands"""
        commands = []
        
        # Prioritize startup commands from README and adapt to environment
        if readme_info.start_commands:
            for cmd in readme_info.start_commands:
                # Adapt commands to target environment
                adapted_cmd = self._adapt_command_for_environment(cmd, repo_spec.language)
                commands.append(adapted_cmd)
        else:
            # Use default startup commands
            if repo_spec.language == "python":
                if repo_spec.framework == "flask":
                    commands.append("nohup gunicorn app:app --bind 0.0.0.0:5000 --workers 2 --timeout 120 --daemon > server.log 2>&1 &")
                else:
                    commands.append("python3 app.py")
            elif repo_spec.language == "node":
                commands.append("npm start")
            elif repo_spec.language == "java":
                commands.append("java -jar target/*.jar")
        
        return commands
    
    def _merge_dependencies(self, repo_spec, readme_info: ReadmeDeploymentInfo) -> List[str]:
        """Merge dependency information"""
        deps = set()
        
        # Add dependencies from README
        if readme_info.dependencies:
            deps.update(readme_info.dependencies)
        
        # Add framework-based default dependencies
        if repo_spec.language == "python":
            if repo_spec.framework == "flask":
                deps.update(["flask", "gunicorn"])
            elif repo_spec.framework == "django":
                deps.update(["django", "gunicorn"])
        elif repo_spec.language == "node":
            deps.add("nodejs")
        elif repo_spec.language == "java":
            deps.update(["openjdk-11-jdk", "maven"])
        
        return list(deps)
    
    def _merge_env_vars(self, plan_spec, readme_info: ReadmeDeploymentInfo) -> Dict[str, str]:
        """Merge environment variables"""
        env_vars = {}
        
        # Add environment variables from README
        if readme_info.environment_variables:
            env_vars.update(readme_info.environment_variables)
        
        # Add environment variables from plan
        if plan_spec.env_vars:
            env_vars.update(plan_spec.env_vars)
        
        return env_vars
    
    def _merge_ports(self, plan_spec, readme_info: ReadmeDeploymentInfo) -> List[int]:
        """Merge port information"""
        ports = set()
        
        # Add ports from README
        if readme_info.ports:
            ports.update(readme_info.ports)
        
        # Add ports from plan
        ports.add(plan_spec.app_port)
        
        return list(ports)
    
    def _merge_health_checks(self, readme_info: ReadmeDeploymentInfo) -> List[str]:
        """Merge health check endpoints"""
        endpoints = ["/", "/health", "/status"]
        
        # Add health check endpoints from README
        if readme_info.health_check_endpoints:
            endpoints.extend(readme_info.health_check_endpoints)
        
        return list(set(endpoints))  # Remove duplicates
    
    def _merge_build_commands(self, repo_spec, readme_info: ReadmeDeploymentInfo) -> List[str]:
        """Merge build commands"""
        commands = []
        
        # Add build commands from README
        if readme_info.build_commands:
            commands.extend(readme_info.build_commands)
        
        # Add language-based default build commands
        if repo_spec.language == "node":
            if not any('build' in cmd for cmd in commands):
                commands.append("npm run build")
        elif repo_spec.language == "java":
            if not any('package' in cmd for cmd in commands):
                commands.append("mvn clean package -DskipTests")
        
        return commands
