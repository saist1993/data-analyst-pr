# Configuration Directory

This directory contains split configuration files for better organization and maintainability.

## Files

### databases.yaml
Database connections and metadata for all available databases.
- Connection strings (DSN)
- Company information and business context
- Table descriptions

### users.yaml
User permissions and access control.
- Which databases each user can access
- User roles

### llm.yaml
LLM and model configuration.
- Main LLM settings (model, temperature, max_tokens)
- SQL execution settings (auto-correction)
- Validation settings (retry logic, LLM-as-judge)

### visualization.yaml
Chart styling and branding configuration.
- Figure dimensions and DPI
- Colors and fonts
- Company branding options

## Usage

All configuration files are automatically loaded and merged by `src/core/config_loader.py`.

In your code:
```python
from src.core.config_loader import load_config

config = load_config()

# Access configuration
databases = config['databases']
llm_settings = config['llm']
viz_style = config['visualization']['style']
```

## Adding New Configuration

You can:
1. Add new sections to existing files
2. Create new YAML files in this directory (they'll be loaded automatically)
3. Override settings in the root `config.yaml` file (takes precedence)

## Benefits of Split Configuration

- ✅ Easier to navigate and edit
- ✅ Clear separation of concerns
- ✅ Reduced merge conflicts in version control
- ✅ Each file focuses on one aspect
- ✅ Better organization for large projects
