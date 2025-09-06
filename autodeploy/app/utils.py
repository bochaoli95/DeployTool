# app/utils.py
import re
import requests
import json
from typing import Optional, Dict, Any


def check_repo_url(repo_url: str) -> bool:
    """Check if repository URL is accessible"""
    try:
        if "github.com" in repo_url:
            url = repo_url[:-4] if repo_url.endswith(".git") else repo_url
            zip_url = url.rstrip("/") + "/archive/refs/heads/master.zip"
            r = requests.get(zip_url, stream=True, timeout=10, allow_redirects=True)
            return r.status_code == 200
        else:
            r = requests.head(repo_url, timeout=5, allow_redirects=True)
            return r.status_code == 200
    except Exception:
        return False


def extract_repo_url(text: str) -> Optional[str]:
    """Extract the first http/https URL from text"""
    match = re.search(r"(https?://[^\s]+)", text)
    if match:
        return match.group(1).rstrip(".,;")
    return None


def clean_text_after_url(text: str, url: str) -> str:
    """Remove URL from text, return remaining text"""
    cleaned = text.replace(url, "").strip()
    return cleaned if cleaned else text


def clean_ai_json_response(content: str) -> str:
    """Clean AI returned JSON content, remove markdown code blocks"""
    content = content.strip()
    
    # Remove possible markdown code block markers
    if content.startswith("```json"):
        content = content[7:]  # Remove ```json
    if content.startswith("```"):
        content = content[3:]   # Remove ```
    if content.endswith("```"):
        content = content[:-3]  # Remove ending ```
    
    return content.strip()


def parse_ai_json_response(content: str) -> Dict[str, Any]:
    """Parse AI returned JSON response, automatically clean markdown format"""
    cleaned_content = clean_ai_json_response(content)
    
    try:
        return json.loads(cleaned_content)
    except json.JSONDecodeError as e:
        raise ValueError(f"Failed to parse JSON: {str(e)}, content: {content}")
