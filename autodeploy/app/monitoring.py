# app/monitoring.py
import time
import requests
from typing import Dict, List, Optional
from .schemas import RepoSpec, PlanSpec


class HealthChecker:
    """Health checker"""
    
    def __init__(self, plan: PlanSpec, repo: RepoSpec, public_ip: str = None):
        self.plan = plan
        self.repo = repo
        # Use public IP instead of localhost
        if public_ip:
            self.base_url = f"http://{public_ip}:{plan.app_port}"
        else:
            self.base_url = f"http://localhost:{plan.app_port}"
    
    def check_application_health(self) -> Dict[str, any]:
        """Check application health status"""
        health_endpoints = [
            f"{self.base_url}/health",
            f"{self.base_url}/healthz", 
            f"{self.base_url}/",
            f"{self.base_url}/status"
        ]
        
        details = []
        for endpoint in health_endpoints:
            try:
                response = requests.get(endpoint, timeout=5)
                if response.status_code == 200:
                    details.append(f"✅ {endpoint} - Status: {response.status_code}")
                    return {
                        "status": "healthy",
                        "endpoint": endpoint,
                        "response_time": response.elapsed.total_seconds(),
                        "status_code": response.status_code,
                        "details": details
                    }
                else:
                    details.append(f"⚠️  {endpoint} - Status: {response.status_code}")
            except requests.exceptions.ConnectionError:
                details.append(f"❌ {endpoint} - Connection refused")
            except requests.exceptions.Timeout:
                details.append(f"⏰ {endpoint} - Timeout")
            except requests.RequestException as e:
                details.append(f"❌ {endpoint} - Error: {str(e)}")
        
        return {
            "status": "unhealthy",
            "message": "No healthy endpoints found",
            "checked_endpoints": health_endpoints,
            "details": details
        }
    
    def check_dependencies(self) -> Dict[str, any]:
        """Check dependency service status"""
        dependencies = []
        
        # Check database connection (if any)
        if self.plan.needs_db:
            db_status = self._check_database()
            dependencies.append({
                "name": "database",
                "type": self.plan.db_engine,
                "status": db_status
            })
        
        # Check storage service (if any)
        if self.plan.needs_storage:
            storage_status = self._check_storage()
            dependencies.append({
                "name": "storage",
                "type": self.plan.storage_type,
                "status": storage_status
            })
        
        return {
            "dependencies": dependencies,
            "overall_status": "healthy" if all(dep["status"] == "healthy" for dep in dependencies) else "unhealthy"
        }
    
    def _check_database(self) -> str:
        """Check database connection"""
        # Here you can implement check logic based on specific database type
        # Currently returns mock status
        return "healthy"
    
    def _check_storage(self) -> str:
        """Check storage service"""
        # Here you can implement check logic based on specific storage type
        # Currently returns mock status
        return "healthy"


class DeploymentMonitor:
    """Deployment monitor"""
    
    def __init__(self, plan: PlanSpec, repo: RepoSpec, public_ip: str = None):
        self.plan = plan
        self.repo = repo
        self.public_ip = public_ip
        self.health_checker = HealthChecker(plan, repo, public_ip)
    
    def wait_for_deployment(self, max_wait_time: int = 300, check_interval: int = 10) -> Dict[str, any]:
        """Wait for deployment completion"""
        start_time = time.time()
        print(f"\n🚀 Starting deployment monitoring...")
        print(f"⏱️  Max wait time: {max_wait_time}s, Check interval: {check_interval}s")
        print(f"🎯 Target: {self.repo.language} ({self.repo.framework}) on port {self.plan.app_port}")
        
        while time.time() - start_time < max_wait_time:
            elapsed = int(time.time() - start_time)
            health_status = self.health_checker.check_application_health()
            
            # Display detailed status
            print(f"\n⏰ [{elapsed}s] Checking deployment status...")
            print(f"   Health Status: {health_status.get('status', 'unknown')}")
            
            if health_status.get('details'):
                for detail in health_status['details']:
                    print(f"   - {detail}")
            
            if health_status["status"] == "healthy":
                print(f"\n✅ Deployment completed successfully in {elapsed}s!")
                return {
                    "status": "success",
                    "deployment_time": time.time() - start_time,
                    "health_status": health_status,
                    "dependencies": self.health_checker.check_dependencies()
                }
            
            # Display waiting information
            remaining = max_wait_time - elapsed
            print(f"   ⏳ Waiting... ({remaining}s remaining)")
            time.sleep(check_interval)
        
        print(f"\n⏰ Deployment monitoring timed out after {max_wait_time}s")
        return {
            "status": "timeout",
            "max_wait_time": max_wait_time,
            "final_health_status": health_status
        }
    
    def generate_deployment_report(self, deployment_result: Dict[str, any]) -> str:
        report = []
        report.append("="*80)
        report.append("📊 DEPLOYMENT REPORT")
        report.append("="*80)
        report.append(f"🎯 Application: {self.repo.language} ({self.repo.framework})")
        report.append(f"🌐 Port: {self.plan.app_port}")
        report.append(f"🌍 Region: {self.plan.region}")
        report.append(f"💻 Instance Type: {self.plan.instance_type}")
        report.append(f"⏱️  Deployment Time: {deployment_result.get('deployment_time', 'N/A')}s")
        report.append(f"📈 Status: {deployment_result.get('status', 'unknown')}")
        report.append("")
        
        if deployment_result["status"] == "success":
            report.append("✅ Deployment Status: SUCCESS")
            report.append(f"⏱️  Deployment Time: {deployment_result['deployment_time']:.2f} seconds")
            
            health = deployment_result["health_status"]
            report.append(f"🏥 Health Check: {health['status'].upper()}")
            report.append(f"🔗 Health Endpoint: {health['endpoint']}")
            report.append(f"⚡ Response Time: {health['response_time']:.3f}s")
            
            deps = deployment_result["dependencies"]
            if deps["dependencies"]:
                report.append("")
                report.append("📦 Dependencies:")
                for dep in deps["dependencies"]:
                    status_icon = "✅" if dep["status"] == "healthy" else "❌"
                    report.append(f"  {status_icon} {dep['name']} ({dep['type']}): {dep['status']}")
        else:
            report.append("❌ Deployment Status: FAILED")
            if deployment_result["status"] == "timeout":
                report.append(f"⏰ Timeout after {deployment_result['max_wait_time']} seconds")
            report.append(f"🏥 Final Health Status: {deployment_result['final_health_status']['status']}")
        
        return "\n".join(report)
