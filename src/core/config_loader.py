"""Configuration loader that merges split config files.

Loads configuration from multiple YAML files in the config/ directory
and merges them into a single configuration dictionary.
"""
import yaml
from pathlib import Path
from typing import Dict, Any


_CONFIG_CACHE: Dict[str, Any] = {}


def load_config() -> Dict[str, Any]:
    """Load and merge all configuration files.

    Loads from:
    - config/databases.yaml
    - config/users.yaml
    - config/llm.yaml
    - config/visualization.yaml

    Also falls back to config/config.yaml if it exists (for backwards compatibility).

    Returns:
        Merged configuration dictionary
    """
    global _CONFIG_CACHE

    # Return cached config if already loaded
    if _CONFIG_CACHE:
        return _CONFIG_CACHE

    config = {}
    base_dir = Path("config")

    # List of config files to load (in order)
    config_files = [
        "databases.yaml",
        "users.yaml",
        "llm.yaml",
        "visualization.yaml"
    ]

    # Load each config file
    for filename in config_files:
        filepath = base_dir / filename
        if filepath.exists():
            with open(filepath, 'r') as f:
                file_config = yaml.safe_load(f)
                if file_config:
                    config.update(file_config)

    # Fallback: load config/config.yaml if split configs don't exist
    if not config:
        fallback_path = Path("config/config.yaml")
        if fallback_path.exists():
            with open(fallback_path, 'r') as f:
                config = yaml.safe_load(f)

    # Cache the config
    _CONFIG_CACHE = config
    return config


def get_config() -> Dict[str, Any]:
    """Get the current configuration.

    Alias for load_config() for convenience.

    Returns:
        Configuration dictionary
    """
    return load_config()
