"""
Configuration loader utility.
"""

import yaml
from pathlib import Path

def load_config(config_path: str = "configs/default.yaml") -> dict:
    """Load YAML configuration."""
    with open(config_path, 'r') as f:
        config = yaml.safe_load(f)
    return config

def save_config(config: dict, config_path: str):
    """Save configuration to YAML."""
    with open(config_path, 'w') as f:
        yaml.dump(config, f, default_flow_style=False)

if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument('--config', default='configs/default.yaml', help='Config file path')
    parser.add_argument('--validate', action='store_true', help='Validate and print config')
    args = parser.parse_args()
    
    config = load_config(args.config)
    if args.validate:
        print("Loaded config:")
        for k, v in config.items():
            print(f"  {k}: {v}")
