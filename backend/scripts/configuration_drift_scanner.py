#!/usr/bin/env python3
"""
Kilo Upgrade #27: Configuration Drift Scanner
Detects environment configuration inconsistencies.
"""

from __future__ import annotations

import json
import os
import sys
from pathlib import Path
from typing import Dict, List, Set

BACKEND_DIR = Path(__file__).parent.parent


def load_env_file(file_path: Path) -> Dict[str, str]:
    """Load key-value pairs from .env file."""
    config = {}
    try:
        content = file_path.read_text()
        for line in content.splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                key, value = line.split("=", 1)
                config[key.strip()] = value.strip()
    except Exception:
        pass
    return config


def find_config_files() -> List[Path]:
    """Find all configuration files."""
    configs = []
    patterns = [
        ".env*",
        "docker-compose*.yml",
        "docker-compose*.yaml",
        "*.ini",
        "*.toml",
        "pyproject.toml",
        "setup.cfg",
        "pytest.ini",
    ]
    for pattern in patterns:
        configs.extend(BACKEND_DIR.rglob(pattern))
    return list(set(configs))


def extract_config_keys(file_path: Path) -> Dict[str, str]:
    """Extract configuration keys from various file types."""
    keys = {}
    try:
        if file_path.suffix in (".env",) or ".env" in file_path.name:
            keys = load_env_file(file_path)
        elif file_path.suffix in (".yml", ".yaml") and "docker-compose" in file_path.name:
            import yaml
            content = yaml.safe_load(file_path.read_text())
            if content and "services" in content:
                for service_name, service_config in content["services"].items():
                    if "environment" in service_config:
                        env = service_config["environment"]
                        if isinstance(env, dict):
                            keys.update(env)
                        elif isinstance(env, list):
                            for item in env:
                                if "=" in item:
                                    k, v = item.split("=", 1)
                                    keys[k.strip()] = v.strip()
        elif file_path.name == "pyproject.toml":
            import tomli
            content = tomli.loads(file_path.read_text())
            # Extract tool configurations
            if "tool" in content:
                for tool, config in content["tool"].items():
                    if isinstance(config, dict):
                        for k, v in config.items():
                            keys[f"{tool}.{k}"] = str(v)
    except Exception:
        pass
    return keys


def compare_configs(configs: Dict[str, Dict[str, str]]) -> List[Dict]:
    """Compare configurations across files for drift."""
    drifts = []
    
    # Get all unique keys
    all_keys = set()
    for config in configs.values():
        all_keys.update(config.keys())
    
    for key in all_keys:
        values = {}
        for file_name, config in configs.items():
            if key in config:
                values[file_name] = config[key]
        
        if len(values) > 1:
            # Check if values differ
            unique_values = set(values.values())
            if len(unique_values) > 1:
                drifts.append({
                    "key": key,
                    "values": values,
                    "drift_type": "VALUE_MISMATCH",
                    "severity": "HIGH" if any("secret" in key.lower() or "password" in key.lower() or "key" in key.lower() for key in values) else "MEDIUM"
                })
    
    return drifts


def main() -> int:
    print("Running Configuration Drift Scanner...")
    
    config_files = find_config_files()
    print(f"Found {len(config_files)} config files")
    
    configs = {}
    for cf in config_files:
        rel_path = cf.relative_to(BACKEND_DIR)
        keys = extract_config_keys(cf)
        if keys:
            configs[str(rel_path)] = keys
            print(f"  {rel_path}: {len(keys)} keys")
    
    drifts = compare_configs(configs)
    
    report = {
        "timestamp": datetime.now().isoformat(),
        "config_files_scanned": len(config_files),
        "config_files_with_keys": len(configs),
        "drift_count": len(drifts),
        "drifts": drifts
    }
    
    # Save report
    report_path = BACKEND_DIR / "config_drift_report.json"
    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)
    
    print(f"Config drift report saved to: {report_path}")
    print(f"Drifts detected: {len(drifts)}")
    print(json.dumps(report))
    
    return 0


if __name__ == "__main__":
    from datetime import datetime
    sys.exit(main())