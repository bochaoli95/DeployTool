# Auto-Deployment Tool

An intelligent auto-deployment system that can automatically deploy applications to cloud platforms (Azure, AWS) based on user input and repository analysis.

## Features

- 🤖 **AI-Powered Analysis**: Automatically analyzes repository structure, dependencies, and deployment requirements
- ☁️ **Multi-Cloud Support**: Supports Azure and AWS cloud platforms
- 🚀 **One-Click Deployment**: Deploy applications with a single command or API call
- 📊 **Comprehensive Logging**: Detailed logging system for tracking deployment processes
- 🔍 **Health Monitoring**: Automatic health checks and monitoring of deployed applications
- 🌐 **REST API**: Full REST API for integration with other systems

## Quick Start

### Prerequisites

- Python 3.8+
- Azure CLI (for Azure deployments)
- AWS CLI (for AWS deployments)
- Terraform

### Installation

1. Clone the repository:
```bash
git clone https://github.com/bochaoli95/DeployTool.git
cd DeployTool
```

2. Install dependencies:
```bash
pip install -r autodeploy/requirements.txt
```

3. Set up environment variables:
```bash
# For Azure
export ARM_CLIENT_ID="your-client-id"
export ARM_CLIENT_SECRET="your-client-secret"
export ARM_SUBSCRIPTION_ID="your-subscription-id"
export ARM_TENANT_ID="your-tenant-id"

# For OpenAI (optional, for enhanced analysis)
export OPENAI_API_KEY="your-openai-api-key"
```

### Usage

#### Command Line Interface

```bash
cd autodeploy
python -m app.main
```

Then provide input like:
```
https://github.com/Arvo-AI/hello_world azure
```

#### REST API

Start the API server:
```bash
cd autodeploy
python start_api.py
```

The API will be available at `http://localhost:8080`

**Deploy an application:**
```bash
curl -X POST http://localhost:8080/deploy \
  -H "Content-Type: application/json" \
  -d '{"input": "https://github.com/Arvo-AI/hello_world azure"}'
```

**Response:**
```json
{
  "success": true,
  "session_id": "20250906_134245",
  "deployment_url": "http://52.170.255.187:5000",
  "deployment_result": {
    "status": "success",
    "total_duration_seconds": 310.65,
    "repo_url": "https://github.com/Arvo-AI/hello_world",
    "intent": {
      "cloud": "azure",
      "region": "eastus"
    },
    "deployment_url": "http://52.170.255.187:5000"
  }
}
```

## API Endpoints

- `POST /deploy` - Deploy application (synchronous)
- `POST /deploy/async` - Deploy application (asynchronous)
- `GET /deploy/status/<task_id>` - Get async deployment status
- `GET /logs/<session_id>` - Get deployment logs
- `GET /sessions` - List all deployment sessions
- `GET /health` - Health check

## Supported Technologies

### Languages & Frameworks
- **Python**: Flask, Django, FastAPI
- **Node.js**: Express, Next.js
- **Java**: Spring Boot, Maven, Gradle
- **Go**: Gin, Echo
- **PHP**: Laravel, Symfony

### Cloud Platforms
- **Azure**: Virtual Machines, App Service, Container Instances
- **AWS**: EC2, ECS, Lambda

### Deployment Types
- **Virtual Machines**: Full control, custom configurations
- **Containers**: Docker-based deployments
- **Serverless**: Function-based deployments

## Architecture

The system consists of several key components:

1. **Repository Analysis**: Scans and analyzes source code structure
2. **Intent Analysis**: Uses AI to understand deployment requirements
3. **Deployment Planning**: Generates optimal deployment configurations
4. **Infrastructure Provisioning**: Uses Terraform for cloud resource creation
5. **Application Deployment**: Automatically deploys and configures applications
6. **Health Monitoring**: Monitors deployment status and application health
7. **Logging System**: Comprehensive logging for debugging and auditing

## Configuration

### Environment Variables

- `ARM_CLIENT_ID`: Azure service principal client ID
- `ARM_CLIENT_SECRET`: Azure service principal client secret
- `ARM_SUBSCRIPTION_ID`: Azure subscription ID
- `ARM_TENANT_ID`: Azure tenant ID
- `OPENAI_API_KEY`: OpenAI API key for enhanced analysis
- `AWS_ACCESS_KEY_ID`: AWS access key ID
- `AWS_SECRET_ACCESS_KEY`: AWS secret access key
- `AWS_DEFAULT_REGION`: AWS default region

### Customization

You can customize deployment strategies by modifying the files in:
- `autodeploy/app/deployment_strategies.py`
- `autodeploy/app/enhanced_deployment_strategies.py`
- `autodeploy/tf_templates/` (Terraform templates)

## Logging

The system provides comprehensive logging:

- **Session Logs**: Detailed logs for each deployment session
- **Performance Metrics**: Timing information for each step
- **Error Tracking**: Detailed error information and stack traces
- **Audit Trail**: Complete record of all deployment activities

Logs are stored in the `logs/` directory with the following structure:
- `deployment_session_<timestamp>.log` - Detailed session logs
- `session_summary_<timestamp>.json` - Session summary in JSON format

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Add tests if applicable
5. Submit a pull request

## License

This project is licensed under the MIT License - see the LICENSE file for details.

## Support

For support and questions:
- Create an issue on GitHub
- Check the logs in the `logs/` directory for debugging information
- Review the API documentation for integration help

## Recent Updates

- ✅ **API Integration**: Full REST API with synchronous and asynchronous deployment
- ✅ **URL Extraction**: Fixed deployment URL extraction from Terraform outputs
- ✅ **Enhanced Logging**: Comprehensive logging system with session tracking
- ✅ **Health Monitoring**: Real-time health checks and monitoring
- ✅ **Multi-Cloud Support**: Azure and AWS deployment support
