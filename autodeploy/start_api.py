#!/usr/bin/env python3
"""
Start the Auto-Deployment API Server
"""
import sys
import os

# Add the current directory to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app.api_service import app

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
    print("🌐 Server will be available at: http://localhost:8080")
    print("📖 API Documentation:")
    print("  Example request:")
    print('  curl -X POST http://localhost:8080/deploy \\')
    print('    -H "Content-Type: application/json" \\')
    print('    -d \'{"input": "https://github.com/Arvo-AI/hello_world azure"}\'')
    print()
    
    app.run(host='0.0.0.0', port=8080, debug=True)
