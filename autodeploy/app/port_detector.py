# app/port_detector.py
import re
import os
from typing import Optional, List, Dict
from .schemas import RepoSpec


class PortDetector:
    """Intelligent port detector"""
    
    # Common framework default port mapping
    FRAMEWORK_PORTS = {
        # Python frameworks
        "flask": 5000,
        "fastapi": 8000,
        "django": 8000,
        "tornado": 8888,
        "bottle": 8080,
        
        # Node.js frameworks
        "express": 3000,
        "koa": 3000,
        "hapi": 3000,
        "fastify": 3000,
        "next": 3000,
        "nuxt": 3000,
        "sails": 1337,
        
        # Java frameworks
        "springboot": 8080,
        "spring": 8080,
        "tomcat": 8080,
        "jetty": 8080,
        "play": 9000,
        "vertx": 8080,
        
        # Others
        "rails": 3000,
        "sinatra": 4567,
        "gin": 8080,
        "echo": 8080,
    }
    
    @classmethod
    def detect_port_from_code(cls, repo_root: str, language: str) -> Optional[int]:
        """Detect port from code"""
        if not os.path.exists(repo_root):
            return None
        
        # Choose detection strategy based on language
        if language.lower() in ["python", "py"]:
            return cls._detect_python_port(repo_root)
        elif language.lower() in ["node", "nodejs", "javascript", "js"]:
            return cls._detect_nodejs_port(repo_root)
        elif language.lower() == "java":
            return cls._detect_java_port(repo_root)
        else:
            return cls._detect_generic_port(repo_root)
    
    @classmethod
    def _detect_python_port(cls, repo_root: str) -> Optional[int]:
        """Detect Python application port"""
        patterns = [
            r'app\.run\([^)]*port\s*=\s*(\d+)',
            r'run\([^)]*port\s*=\s*(\d+)',
            r'uvicorn\.run\([^)]*port\s*=\s*(\d+)',
            r'gunicorn.*--bind.*:(\d+)',
            r'PORT\s*=\s*(\d+)',
            r'port\s*=\s*(\d+)',
            r'listen\((\d+)\)',
        ]
        
        return cls._search_patterns(repo_root, patterns, ['.py', '.pyx', '.pyi'])
    
    @classmethod
    def _detect_nodejs_port(cls, repo_root: str) -> Optional[int]:
        """Detect Node.js application port"""
        patterns = [
            r'app\.listen\((\d+)',
            r'server\.listen\((\d+)',
            r'PORT\s*=\s*(\d+)',
            r'port\s*:\s*(\d+)',
            r'--port\s+(\d+)',
            r'listen\((\d+)\)',
        ]
        
        return cls._search_patterns(repo_root, patterns, ['.js', '.ts', '.jsx', '.tsx', '.json'])
    
    @classmethod
    def _detect_java_port(cls, repo_root: str) -> Optional[int]:
        """Detect Java application port"""
        patterns = [
            r'server\.port\s*=\s*(\d+)',
            r'@Value\(".*port.*(\d+)"\)',
            r'PORT\s*=\s*(\d+)',
            r'port\s*=\s*(\d+)',
            r'setPort\((\d+)\)',
        ]
        
        return cls._search_patterns(repo_root, patterns, ['.java', '.properties', '.yml', '.yaml'])
    
    @classmethod
    def _detect_generic_port(cls, repo_root: str) -> Optional[int]:
        """Generic port detection"""
        patterns = [
            r'PORT\s*=\s*(\d+)',
            r'port\s*=\s*(\d+)',
            r'listen\((\d+)\)',
            r':(\d+)/',
            r'--port\s+(\d+)',
        ]
        
        return cls._search_patterns(repo_root, patterns, ['.py', '.js', '.java', '.go', '.rb', '.php', '.cs'])
    
    @classmethod
    def _search_patterns(cls, repo_root: str, patterns: List[str], extensions: List[str]) -> Optional[int]:
        """Search for port patterns in files"""
        for root, dirs, files in os.walk(repo_root):
            # Skip hidden directories and common irrelevant directories
            dirs[:] = [d for d in dirs if not d.startswith('.') and d not in ['node_modules', 'venv', '__pycache__', 'target', 'build']]
            
            for file in files:
                if any(file.endswith(ext) for ext in extensions):
                    file_path = os.path.join(root, file)
                    try:
                        with open(file_path, 'r', encoding='utf-8', errors='ignore') as f:
                            content = f.read()
                            
                        for pattern in patterns:
                            matches = re.findall(pattern, content, re.IGNORECASE)
                            if matches:
                                # Return the first matching port
                                port = int(matches[0])
                                if 1 <= port <= 65535:
                                    return port
                    except (IOError, ValueError, UnicodeDecodeError):
                        continue
        
        return None
    
    @classmethod
    def detect_port_from_config(cls, repo_root: str) -> Optional[int]:
        """Detect port from configuration files"""
        config_files = [
            'package.json',
            'docker-compose.yml',
            'docker-compose.yaml',
            'Dockerfile',
            'requirements.txt',
            'pom.xml',
            'build.gradle',
            'application.properties',
            'application.yml',
            'application.yaml',
            'config.json',
            'settings.json',
        ]
        
        for config_file in config_files:
            config_path = os.path.join(repo_root, config_file)
            if os.path.exists(config_path):
                try:
                    with open(config_path, 'r', encoding='utf-8', errors='ignore') as f:
                        content = f.read()
                    
                    # Search for ports in configuration files
                    patterns = [
                        r'"port"\s*:\s*(\d+)',
                        r'PORT\s*=\s*(\d+)',
                        r'port\s*:\s*(\d+)',
                        r'--port\s+(\d+)',
                        r'EXPOSE\s+(\d+)',
                    ]
                    
                    for pattern in patterns:
                        matches = re.findall(pattern, content, re.IGNORECASE)
                        if matches:
                            port = int(matches[0])
                            if 1 <= port <= 65535:
                                return port
                except (IOError, ValueError, UnicodeDecodeError):
                    continue
        
        return None
    
    @classmethod
    def detect_port(cls, repo: RepoSpec, repo_root: str) -> int:
        """Comprehensive port detection"""
        # 1. If repo already has a port, use it directly
        if repo.port:
            return repo.port
        
        # 2. Detect from configuration files
        config_port = cls.detect_port_from_config(repo_root)
        if config_port:
            return config_port
        
        # 3. Detect from code
        if repo.language:
            code_port = cls.detect_port_from_code(repo_root, repo.language)
            if code_port:
                return code_port
        
        # 4. Use default port based on framework
        if repo.framework and repo.framework.lower() in cls.FRAMEWORK_PORTS:
            return cls.FRAMEWORK_PORTS[repo.framework.lower()]
        
        # 5. Use default port based on language
        language_defaults = {
            "python": 8000,
            "node": 3000,
            "java": 8080,
            "go": 8080,
            "ruby": 3000,
            "php": 8000,
        }
        
        if repo.language and repo.language.lower() in language_defaults:
            return language_defaults[repo.language.lower()]
        
        # 6. Final default port
        return 8080
    
    @classmethod
    def get_port_info(cls, repo: RepoSpec, repo_root: str) -> Dict[str, any]:
        """Get port information"""
        detected_port = cls.detect_port(repo, repo_root)
        
        return {
            "detected_port": detected_port,
            "framework_default": cls.FRAMEWORK_PORTS.get(repo.framework.lower()) if repo.framework else None,
            "language_default": {
                "python": 8000,
                "node": 3000,
                "java": 8080,
                "go": 8080,
                "ruby": 3000,
                "php": 8000,
            }.get(repo.language.lower()) if repo.language else None,
            "source": "repo_spec" if repo.port else "detected"
        }
