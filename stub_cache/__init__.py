"""Module for automatic stub generation and caching for third-party libraries."""

import os
import json
import hashlib
import time
from typing import Dict, Any, Optional, Set
from dataclasses import dataclass, asdict


@dataclass
class FunctionSignature:
    """Represents a function signature with type information."""
    name: str
    module: str
    parameters: Dict[str, str]
    return_type: str
    docstring: Optional[str] = None
    version: str = "unknown"


@dataclass
class CacheEntry:
    """Represents a cached type information entry."""
    signature: FunctionSignature
    timestamp: float
    hash: str
    source: str  # 'runtime' or 'manual'


class StubCache:
    """Manages caching of inferred type information for third-party libraries."""
    
    def __init__(self, cache_dir: str = None, expire_days: int = 7):
        if cache_dir is None:
            self.cache_dir = os.path.expanduser("~/.mypy/stub_cache")
        else:
            self.cache_dir = cache_dir
        
        self.expire_days = expire_days
        self._cache: Dict[str, CacheEntry] = {}
        self._load_cache()
    
    def _get_cache_file_path(self, module_name: str) -> str:
        """Get the cache file path for a given module."""
        safe_module = module_name.replace(".", "_")
        return os.path.join(self.cache_dir, f"{safe_module}.json")
    
    def _generate_hash(self, signature: FunctionSignature) -> str:
        """Generate a unique hash for a function signature."""
        data = f"{signature.module}|{signature.name}|{json.dumps(signature.parameters)}|{signature.return_type}|{signature.version}"
        return hashlib.md5(data.encode()).hexdigest()
    
    def _load_cache(self) -> None:
        """Load cache from disk if it exists."""
        if not os.path.exists(self.cache_dir):
            os.makedirs(self.cache_dir, exist_ok=True)
            return
        
        for filename in os.listdir(self.cache_dir):
            if not filename.endswith(".json"):
                continue
            
            file_path = os.path.join(self.cache_dir, filename)
            try:
                with open(file_path, "r") as f:
                    data = json.load(f)
                    for entry_data in data.values():
                        signature = FunctionSignature(**entry_data["signature"])
                        entry = CacheEntry(
                            signature=signature,
                            timestamp=entry_data["timestamp"],
                            hash=entry_data["hash"],
                            source=entry_data["source"]
                        )
                        key = f"{signature.module}.{signature.name}"
                        self._cache[key] = entry
            except (json.JSONDecodeError, KeyError, TypeError) as e:
                # Skip invalid cache files
                continue
    
    def _save_cache(self, module_name: str) -> None:
        """Save cache for a specific module to disk."""
        os.makedirs(self.cache_dir, exist_ok=True)
        file_path = self._get_cache_file_path(module_name)
        
        # Collect all entries for this module
        module_entries = {}
        for key, entry in self._cache.items():
            if entry.signature.module == module_name:
                module_entries[key] = asdict(entry)
        
        if module_entries:
            with open(file_path, "w") as f:
                json.dump(module_entries, f, indent=2)
    
    def is_expired(self, entry: CacheEntry) -> bool:
        """Check if a cache entry is expired."""
        expire_seconds = self.expire_days * 24 * 60 * 60
        return time.time() - entry.timestamp > expire_seconds
    
    def get_signature(self, module_name: str, function_name: str) -> Optional[FunctionSignature]:
        """Get a function signature from cache if it exists and is not expired."""
        key = f"{module_name}.{function_name}"
        entry = self._cache.get(key)
        
        if entry and not self.is_expired(entry):
            return entry.signature
        
        return None
    
    def add_signature(self, signature: FunctionSignature, source: str = "runtime") -> None:
        """Add a function signature to the cache."""
        key = f"{signature.module}.{signature.name}"
        entry = CacheEntry(
            signature=signature,
            timestamp=time.time(),
            hash=self._generate_hash(signature),
            source=source
        )
        self._cache[key] = entry
        self._save_cache(signature.module)
    
    def remove_signature(self, module_name: str, function_name: str) -> bool:
        """Remove a function signature from the cache."""
        key = f"{module_name}.{function_name}"
        if key in self._cache:
            del self._cache[key]
            self._save_cache(module_name)
            return True
        return False
    
    def clear_module(self, module_name: str) -> None:
        """Clear all cached signatures for a module."""
        keys_to_remove = [key for key, entry in self._cache.items() 
                         if entry.signature.module == module_name]
        for key in keys_to_remove:
            del self._cache[key]
        
        file_path = self._get_cache_file_path(module_name)
        if os.path.exists(file_path):
            os.remove(file_path)
    
    def clear_expired(self) -> int:
        """Clear all expired cache entries."""
        expired_keys = [key for key, entry in self._cache.items() 
                       if self.is_expired(entry)]
        
        # Group expired entries by module for efficient saving
        modules_to_update = set()
        for key in expired_keys:
            entry = self._cache[key]
            modules_to_update.add(entry.signature.module)
            del self._cache[key]
        
        # Update affected module cache files
        for module in modules_to_update:
            self._save_cache(module)
        
        return len(expired_keys)
    
    def clear_all(self) -> None:
        """Clear all cache entries."""
        self._cache.clear()
        
        if os.path.exists(self.cache_dir):
            for filename in os.listdir(self.cache_dir):
                if filename.endswith(".json"):
                    os.remove(os.path.join(self.cache_dir, filename))
    
    def get_all_signatures(self, module_name: Optional[str] = None) -> Set[FunctionSignature]:
        """Get all signatures in the cache, optionally filtered by module."""
        signatures = set()
        for entry in self._cache.values():
            if module_name is None or entry.signature.module == module_name:
                signatures.add(entry.signature)
        return signatures
    
    def verify_signature(self, signature: FunctionSignature) -> bool:
        """Verify if a signature matches the cached version."""
        key = f"{signature.module}.{signature.name}"
        entry = self._cache.get(key)
        
        if not entry:
            return False
        
        return entry.hash == self._generate_hash(signature)