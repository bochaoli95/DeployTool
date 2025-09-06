# app/deployment_diagnostics.py
import os
import json
from typing import Dict, List, Optional
from .schemas import RepoSpec, PlanSpec


class DeploymentDiagnostics:
    """Deployment diagnostics tool"""
    
    @classmethod
    def analyze_deployment_script(cls, script_path: str) -> Dict[str, any]:
        """Analyze deployment script"""
        if not os.path.exists(script_path):
            return {"error": "Script file not found"}
        
        with open(script_path, 'r', encoding='utf-8') as f:
            script_content = f.read()
        
        analysis = {
            "script_exists": True,
            "script_size": len(script_content),
            "lines_count": len(script_content.split('\n')),
            "issues": [],
            "recommendations": []
        }
        
        # Check common issues
        issues = []
        recommendations = []
        
        # Check user directory
        if "/home/ec2-user" in script_content:
            issues.append("Using wrong user directory /home/ec2-user, should be /home/azureuser")
            recommendations.append("Change /home/ec2-user to /home/azureuser")
        
        # Check Java startup commands
        if "java -jar target/*.jar" in script_content:
            issues.append("JAR file path uses wildcard, may not find file")
            recommendations.append("Use find command to dynamically locate JAR file")
        
        # Check auto-start on boot
        if "python3 -m http.server" in script_content and "java" in script_content:
            issues.append("Auto-start command does not match service type")
            recommendations.append("Set correct auto-start command based on service type")
        
        # Check port configuration
        if "--server.port=" in script_content:
            port_line = [line for line in script_content.split('\n') if '--server.port=' in line]
            if port_line:
                analysis["detected_port"] = port_line[0].split('--server.port=')[1].split()[0]
        
        # Check health checks
        health_checks = [line for line in script_content.split('\n') if 'curl -f' in line]
        analysis["health_checks_count"] = len(health_checks)
        
        analysis["issues"] = issues
        analysis["recommendations"] = recommendations
        
        return analysis
    
    @classmethod
    def generate_deployment_report(cls, repo: RepoSpec, plan: PlanSpec, script_path: str) -> str:
        """Generate deployment report"""
        script_analysis = cls.analyze_deployment_script(script_path)
        
        report = f"""
# Deployment Diagnostics Report

## Basic Information
- **Language**: {repo.language}
- **Framework**: {repo.framework}
- **Port**: {plan.app_port}
- **Deployment Type**: {plan.deployment_type}
- **Cloud Platform**: {plan.cloud}

## Script Analysis
- **Script Exists**: {script_analysis.get('script_exists', False)}
- **Script Size**: {script_analysis.get('script_size', 0)} bytes
- **Lines**: {script_analysis.get('lines_count', 0)}
- **Health Checks Count**: {script_analysis.get('health_checks_count', 0)}

## Detected Issues
"""
        
        if script_analysis.get('issues'):
            for issue in script_analysis['issues']:
                report += f"- ❌ {issue}\n"
        else:
            report += "- ✅ No obvious issues found\n"
        
        report += "\n## Recommendations\n"
        if script_analysis.get('recommendations'):
            for rec in script_analysis['recommendations']:
                report += f"- 💡 {rec}\n"
        else:
            report += "- ✅ Script configuration is good\n"
        
        report += f"""
## Deployment Strategy
- **Strategy Type**: {plan.deployment_type}
- **Instance Type**: {plan.instance_type}
- **Replica Count**: {plan.replicas}
- **Resource Group**: {plan.resource_group_name}

## Next Steps
1. Check if virtual machine was created successfully
2. Verify SSH connection
3. Check deployment script execution logs
4. Check if application started normally
5. Verify health check endpoints
"""
        
        return report
    
    @classmethod
    def check_deployment_status(cls, public_ip: str, port: int) -> Dict[str, any]:
        """Check deployment status"""
        import requests
        import socket
        
        status = {
            "public_ip": public_ip,
            "port": port,
            "ssh_accessible": False,
            "app_accessible": False,
            "health_endpoints": {}
        }
        
        # Check SSH port
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            result = sock.connect_ex((public_ip, 22))
            sock.close()
            status["ssh_accessible"] = result == 0
        except:
            status["ssh_accessible"] = False
        
        # Check application port
        try:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(5)
            result = sock.connect_ex((public_ip, port))
            sock.close()
            status["app_accessible"] = result == 0
        except:
            status["app_accessible"] = False
        
        # Check health check endpoints
        health_endpoints = ["/", "/health", "/actuator/health", "/ping", "/status"]
        for endpoint in health_endpoints:
            try:
                url = f"http://{public_ip}:{port}{endpoint}"
                response = requests.get(url, timeout=10)
                status["health_endpoints"][endpoint] = {
                    "status_code": response.status_code,
                    "accessible": True
                }
            except:
                status["health_endpoints"][endpoint] = {
                    "status_code": None,
                    "accessible": False
                }
        
        return status
