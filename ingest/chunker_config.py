"""Load and validate config.yaml"""

import yaml
from pathlib import Path
from typing import Dict, Any
import re


class Config:
    """Configuration management."""
    
    def __init__(self, config_path: str = None):
        """Load config from YAML file."""
        if config_path is None:
            # Use default config in same dir
            config_path = Path(__file__).parent / "chunker_config.yaml"
        
        with open(config_path, 'r', encoding='utf-8') as f:
            self.data = yaml.safe_load(f)
        
        self._validate()
        self._compile_patterns()
    
    def _validate(self):
        """Validate required config fields."""
        required = ['tokenizer', 'max_tokens', 'min_tokens', 'title_max_tokens']
        for key in required:
            if key not in self.data:
                raise ValueError(f"Missing required config key: {key}")
        
        if self.data['max_tokens'] < self.data['min_tokens']:
            raise ValueError("max_tokens must be >= min_tokens")
    
    def _compile_patterns(self):
        """Compile regex patterns."""
        heading = self.data.get('heading', {})
        self.patterns = {
            'title': re.compile(heading.get('title', '')),
            'article': re.compile(heading.get('article', '')),
            'number': re.compile(heading.get('number', '')),
            'letter': re.compile(heading.get('letter', '')),
        }
    
    def __getitem__(self, key: str) -> Any:
        """Access config values."""
        return self.data[key]
    
    def get(self, key: str, default: Any = None) -> Any:
        """Get config value with default."""
        return self.data.get(key, default)


def load_config(config_path: str = None) -> Config:
    """Load configuration."""
    return Config(config_path)
