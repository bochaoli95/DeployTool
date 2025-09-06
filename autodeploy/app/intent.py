# app/intent.py
import json
from typing import Union
from langchain_openai import AzureChatOpenAI
from langchain.prompts import ChatPromptTemplate
from .schemas import IntentSpec, DeploymentType, CloudProvider, ValidationResult
from .config import Config
from .utils import parse_ai_json_response

# Validate configuration
Config.validate_azure_config()
_prompt = ChatPromptTemplate.from_messages([
    ("system", """Extract deployment intent for a cloud provider.

Return **only** valid JSON, no markdown formatting, no code fences.

Rules:
- {{"cloud"}}: one of ["aws", "azure", "gcp"]. If the user does not clearly specify, leave null.
- {{"region"}}: cloud region string (aws: us-east-1, azure: eastus, gcp: us-central1).
  If not provided, use the default for the given cloud.
- {{"deployment_type"}}: one of ["auto", "vm", "container", "serverless", "static"]. 
  If not provided, leave null (can be asked later).
- {{"prefer_db"}}: "mysql", "postgres", "none", or null.

Examples:
{{"cloud":"aws","region":"us-east-1","deployment_type":"vm","prefer_db":"mysql"}}
{{"cloud":"azure","region":"eastus","deployment_type":"serverless","prefer_db":null}}
{{"cloud":null,"region":null,"deployment_type":null,"prefer_db":null}}
"""),
    ("user", "{user_input}")
])

_llm = AzureChatOpenAI(
    azure_deployment=Config.AZURE_OPENAI_DEPLOYMENT,
    azure_endpoint=Config.AZURE_OPENAI_ENDPOINT,
    api_version=Config.AZURE_OPENAI_API_VERSION,
    api_key=Config.AZURE_OPENAI_API_KEY,
    temperature=0,
)


def _normalize_cloud(raw: str) -> str | None:
    if not raw:
        return None
    raw = raw.strip().lower()
    if raw in {c.value for c in CloudProvider}:
        return raw
    return None


def _default_region(cloud: str) -> str:
    return Config.get_default_region(cloud)


def _normalize_deployment_type(raw: str) -> str | None:
    if not raw:
        return None
    raw = raw.strip().lower()
    if raw in {e.value for e in DeploymentType}:
        return raw
    return None


def analyze_intent(user_input: str) -> Union[IntentSpec, ValidationResult]:
    """Analyze user intent, return IntentSpec or ValidationResult"""
    resp = (_prompt | _llm).invoke({"user_input": user_input})
    
    try:
        data = parse_ai_json_response(resp.content)
    except ValueError as e:
        return ValidationResult(error=f"LLM output not valid JSON: {str(e)}", raw=resp.content)

    # cloud is required
    data["cloud"] = _normalize_cloud(data.get("cloud"))
    if data["cloud"] is None:
        return ValidationResult(need="cloud", message="Please specify cloud provider (aws, azure, gcp)")

    # region default value
    data["region"] = data.get("region") or _default_region(data["cloud"])

    # deployment_type can be null
    data["deployment_type"] = _normalize_deployment_type(data.get("deployment_type"))

    # prefer_db can be null, if not mysql/postgres/none → None
    if data.get("prefer_db") is not None:
        db = str(data["prefer_db"]).lower()
        if db not in {"mysql", "postgres", "none"}:
            data["prefer_db"] = None

    return IntentSpec(**data)
