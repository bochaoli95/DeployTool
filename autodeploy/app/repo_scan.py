# app/repo_scan.py
import os
import re
import json
import tempfile
import requests
import zipfile
import io
from .schemas import RepoSpec
from .config import Config
from .utils import parse_ai_json_response
from .port_detector import PortDetector
from langchain.prompts import ChatPromptTemplate
from langchain_openai import AzureChatOpenAI 

def clone_or_download(repo_url: str) -> str:
    tmp_dir = tempfile.mkdtemp(prefix="repo_")

    # For GitHub
    if repo_url.endswith(".git"):
        zip_url = repo_url.replace(".git", "/archive/refs/heads/master.zip")
    elif "github.com" in repo_url:
        zip_url = repo_url.rstrip("/") + "/archive/refs/heads/master.zip"
    else:
        raise ValueError(f"Unsupported repo_url: {repo_url}")

    r = requests.get(zip_url)
    r.raise_for_status()

    with zipfile.ZipFile(io.BytesIO(r.content)) as zf:
        zf.extractall(tmp_dir)

    repo_root = next(os.scandir(tmp_dir)).path
    return repo_root


# ------------- Static scanning -------------
def scan_dependencies(repo_root: str) -> RepoSpec:
    """
    Roughly identify language based on dependency files & collect dependency list
    """
    spec = RepoSpec(language="unknown", dependencies=[])

    files = [os.path.join(dp, f) for dp, dn, fn in os.walk(repo_root) for f in fn]

    # Python
    if any(f.endswith("requirements.txt") for f in files):
        spec.language = "python"
        with open(next(f for f in files if f.endswith("requirements.txt")), encoding="utf-8") as fh:
            reqs = fh.read().lower()
            spec.dependencies = [line.strip() for line in reqs.splitlines() if line and not line.startswith("#")]

    # Node.js
    elif any(f.endswith("package.json") for f in files):
        spec.language = "node"
        with open(next(f for f in files if f.endswith("package.json")), encoding="utf-8") as fh:
            pkg = json.load(fh)
            spec.dependencies = list(pkg.get("dependencies", {}).keys())

    # Java
    elif any(f.endswith("pom.xml") for f in files):
        spec.language = "java"
        with open(next(f for f in files if f.endswith("pom.xml")), encoding="utf-8") as fh:
            pom = fh.read().lower()
            spec.dependencies = re.findall(r"<artifactId>(.*?)</artifactId>", pom)

    # Dockerfile
    if any("dockerfile" in os.path.basename(f).lower() for f in files):
        spec.dockerized = True

    return spec


# ------------- AI inference -------------
_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a deployment analyzer.
Given a repo's language and dependency list, infer:
- main framework (e.g., flask, fastapi, express, springboot, etc.)
- probable start module and app name
- default port (if known, else null)
Return JSON with keys: framework, start_module, start_app, port"""),
    ("user", "{input_json}")
])

_llm = AzureChatOpenAI(
    azure_deployment=Config.AZURE_OPENAI_DEPLOYMENT,
    azure_endpoint=Config.AZURE_OPENAI_ENDPOINT,
    api_version=Config.AZURE_OPENAI_API_VERSION,
    api_key=Config.AZURE_OPENAI_API_KEY,
    temperature=0,
)

def enrich_with_ai(spec: RepoSpec) -> RepoSpec:
    input_json = json.dumps({"language": spec.language, "dependencies": spec.dependencies})
    resp = (_prompt | _llm).invoke({"input_json": input_json})

    try:
        data = parse_ai_json_response(resp.content)
        spec.framework = data.get("framework")
        spec.start_module = data.get("start_module")
        spec.start_app = data.get("start_app")
        spec.port = data.get("port")
    except ValueError as e:
        print(f"[AI enrich error] {e}, raw: {resp.content}")
    return spec


# ------------- Main entry point -------------
def scan_repo(repo_url: str) -> RepoSpec:
    repo_root = clone_or_download(repo_url)
    spec = scan_dependencies(repo_root)
    spec = enrich_with_ai(spec)
    
    # Detect port
    detected_port = PortDetector.detect_port(spec, repo_root)
    spec.port = detected_port
    
    # Set repository path
    spec.repo_path = repo_root
    
    return spec
