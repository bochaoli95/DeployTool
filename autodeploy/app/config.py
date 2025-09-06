# app/config.py
import os
from typing import Optional
from dotenv import load_dotenv
from langchain_openai import AzureChatOpenAI

load_dotenv()


class Config:
    """Unified configuration management class"""
    
    # Azure OpenAI configuration
    AZURE_OPENAI_API_KEY: Optional[str] = os.getenv("AZURE_OPENAI_API_KEY")
    AZURE_OPENAI_ENDPOINT: Optional[str] = os.getenv("AZURE_OPENAI_ENDPOINT")
    AZURE_OPENAI_DEPLOYMENT: Optional[str] = os.getenv("AZURE_OPENAI_DEPLOYMENT")
    AZURE_OPENAI_API_VERSION: str = os.getenv("AZURE_OPENAI_API_VERSION", "2024-06-01")
    
    # Default configuration
    DEFAULT_REGIONS = {
        "aws": "us-east-1",
        "azure": "eastus", 
        "gcp": "us-central1",
    }
    
    @classmethod
    def validate_azure_config(cls) -> None:
        """Validate if Azure OpenAI configuration is complete"""
        missing = []
        if not cls.AZURE_OPENAI_API_KEY:
            missing.append("AZURE_OPENAI_API_KEY")
        if not cls.AZURE_OPENAI_ENDPOINT:
            missing.append("AZURE_OPENAI_ENDPOINT")
        if not cls.AZURE_OPENAI_DEPLOYMENT:
            missing.append("AZURE_OPENAI_DEPLOYMENT")
            
        if missing:
            raise RuntimeError(f"Missing configuration: {', '.join(missing)}, please set in .env file.")
    
    @classmethod
    def get_default_region(cls, cloud: str) -> str:
        """Get default region for cloud provider"""
        return cls.DEFAULT_REGIONS.get(cloud, "us-east-1")
    
    @property
    def llm(self):
        """Get LLM instance"""
        try:
            self.validate_azure_config()
            return AzureChatOpenAI(
                azure_deployment=self.AZURE_OPENAI_DEPLOYMENT,
                azure_endpoint=self.AZURE_OPENAI_ENDPOINT,
                api_key=self.AZURE_OPENAI_API_KEY,
                api_version=self.AZURE_OPENAI_API_VERSION,
                temperature=0.1
            )
        except RuntimeError:
            # If configuration is incomplete, return None
            return None
