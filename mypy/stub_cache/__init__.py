"""Stub cache module for mypy.

This module provides functionality to automatically infer and cache type annotations
for third-party libraries that lack them. It includes:
- Dynamic type inference engine
- Local cache management
- Serialization and deserialization of type information
- Cache expiration and cleanup
- Library version and signature validation
"""

from __future__ import annotations

import os
import sys
import json
import hashlib
import platform
import pkg_resources
from typing import Any, Dict, List, Optional, Tuple, Set, Union
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta

from mypy.types import Type, FunctionLike, Instance, AnyType
from mypy.nodes import SymbolNode


@dataclass
class FunctionSignature:
    """Represents a function's signature for caching purposes."""
    name: str
    module: str
    args: List[Tuple[str, str]]  # (param_name, type_str)
    return_type: str
    is_async: bool = False
    is_generator: bool = False
    decorators: List[str] = None

    def __post_init__(self):
        if self.decorators is None:
            self.decorators = []


@dataclass
class ClassInfo:
    """Represents a class's information for caching purposes."""
    name: str
    module: str
    bases: List[str]
    attributes: Dict[str, str]  # (attr_name, type_str)
    methods: List[FunctionSignature]


@dataclass
class CacheEntry:
    """Represents a single entry in the stub cache."""
    signature: Union[FunctionSignature, ClassInfo]
    library_version: str
    signature_hash: str
    timestamp: float
    source: str  # 'inferred' or 'user_provided'


class StubCache:
    """Main class for managing the stub cache."""

    def __init__(self, cache_dir: Optional[str] = None, expire_days: int = 30):
        """Initialize the stub cache.

        Args:
            cache_dir: Directory to store cache files. Defaults to ~/.mypy/stub_cache
            expire_days: Number of days after which cache entries expire
        """
        self.cache_dir = cache_dir or self._get_default_cache_dir()
        self.expire_days = expire_days
        self._cache: Dict[str, CacheEntry] = {}
        self._load_cache()

    def _get_default_cache_dir(self) -> str:
        """Get the default cache directory."""
        home = os.path.expanduser("~")
        return os.path.join(home, ".mypy", "stub_cache")

    def _get_cache_file_path(self, module_name: str) -> str:
        """Get the cache file path for a given module."""
        # Create a hash of the module name to use as filename
        module_hash = hashlib.md5(module_name.encode('utf-8')).hexdigest()
        return os.path.join(self.cache_dir, f"{module_hash}.json")

    def _ensure_cache_dir_exists(self) -> None:
        """Ensure the cache directory exists."""
        os.makedirs(self.cache_dir, exist_ok=True)

    def _load_cache(self) -> None:
        """Load cache from disk."""
        self._ensure_cache_dir_exists()
        # Clean up expired entries first
        self._cleanup_expired()

    def _cleanup_expired(self) -> None:
        """Remove expired cache entries."""
        now = datetime.now().timestamp()
        expired_files = []

        for filename in os.listdir(self.cache_dir):
            if filename.endswith('.json'):
                file_path = os.path.join(self.cache_dir, filename)
                try:
                    with open(file_path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                        timestamp = data.get('timestamp', 0)
                        if now - timestamp > self.expire_days * 86400:
                            expired_files.append(file_path)
                except (json.JSONDecodeError, IOError):
                    # Remove corrupted files
                    expired_files.append(file_path)

        for file_path in expired_files:
            try:
                os.remove(file_path)
            except OSError:
                pass

    def _save_cache(self, module_name: str, entry: CacheEntry) -> None:
        """Save a cache entry to disk."""
        self._ensure_cache_dir_exists()
        file_path = self._get_cache_file_path(module_name)

        try:
            with open(file_path, 'w', encoding='utf-8') as f:
                json.dump(asdict(entry), f, indent=2, default=str)
        except IOError:
            # Silently fail if we can't write to cache
            pass

    def _get_library_version(self, module_name: str) -> str:
        """Get the version of a library from its module name."""
        try:
            # Try to get distribution from module name
            dist = pkg_resources.get_distribution(module_name.split('.')[0])
            return dist.version
        except pkg_resources.DistributionNotFound:
            # If not found, try to get from __version__ attribute
            try:
                module = __import__(module_name)
                return getattr(module, '__version__', 'unknown')
            except (ImportError, AttributeError):
                return 'unknown'

    def _compute_signature_hash(self, signature: Union[FunctionSignature, ClassInfo]) -> str:
        """Compute a hash of the signature for validation."""
        signature_str = json.dumps(asdict(signature), sort_keys=True, default=str)
        return hashlib.sha256(signature_str.encode('utf-8')).hexdigest()

    def get(self, module_name: str, symbol_name: str) -> Optional[Union[FunctionSignature, ClassInfo]]:
        """Get a cached signature for a symbol in a module."""
        file_path = self._get_cache_file_path(module_name)

        if not os.path.exists(file_path):
            return None

        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                data = json.load(f)

            # Check if entry is still valid
            current_version = self._get_library_version(module_name)
            if data.get('library_version') != current_version:
                # Library version changed, invalidate cache
                os.remove(file_path)
                return None

            # Verify signature hash
            if data.get('signature_hash') != self._compute_signature_hash(data.get('signature', {})):
                # Signature changed, invalidate cache
                os.remove(file_path)
                return None

            # Reconstruct the signature object
            signature_data = data.get('signature', {})
            if 'args' in signature_data:
                return FunctionSignature(**signature_data)
            elif 'methods' in signature_data:
                return ClassInfo(**signature_data)

            return None
        except (json.JSONDecodeError, IOError, KeyError):
            # Remove corrupted cache files
            try:
                os.remove(file_path)
            except OSError:
                pass
            return None

    def set(self, module_name: str, symbol_name: str, 
            signature: Union[FunctionSignature, ClassInfo], source: str = 'inferred') -> None:
        """Set a cached signature for a symbol in a module."""
        library_version = self._get_library_version(module_name)
        signature_hash = self._compute_signature_hash(signature)
        timestamp = datetime.now().timestamp()

        entry = CacheEntry(
            signature=signature,
            library_version=library_version,
            signature_hash=signature_hash,
            timestamp=timestamp,
            source=source
        )

        self._save_cache(module_name, entry)

    def clear(self, module_name: Optional[str] = None) -> None:
        """Clear cache entries.

        Args:
            module_name: If provided, clear only entries for this module. Otherwise clear all.
        """
        if module_name:
            file_path = self._get_cache_file_path(module_name)
            if os.path.exists(file_path):
                try:
                    os.remove(file_path)
                except OSError:
                    pass
        else:
            # Clear all cache files
            for filename in os.listdir(self.cache_dir):
                if filename.endswith('.json'):
                    file_path = os.path.join(self.cache_dir, filename)
                    try:
                        os.remove(file_path)
                    except OSError:
                        pass

    def infer_type(self, module_name: str, symbol_name: str) -> Optional[Union[FunctionSignature, ClassInfo]]:
        """Infer type signature for a symbol in a module.

        This implementation performs static analysis of the module's source code
        to infer type signatures.
        """
        try:
            # Import the module to get its source code
            module = __import__(module_name, fromlist=[symbol_name])
            symbol = getattr(module, symbol_name, None)
            
            if symbol is None:
                return None
            
            # If it's a function, infer its signature
            if callable(symbol):
                return self._infer_function_signature(symbol)
            
            # If it's a class, infer its structure
            elif isinstance(symbol, type):
                return self._infer_class_info(symbol)
            
        except Exception:
            # If any error occurs during inference, return None
            pass
        
        return None
    
    def _infer_function_signature(self, func: callable) -> Optional[FunctionSignature]:
        """Infer type signature for a function."""
        import inspect
        import ast
        
        try:
            # Get the source code of the function
            source = inspect.getsource(func)
            tree = ast.parse(source)
            
            if not tree.body or not isinstance(tree.body[0], ast.FunctionDef):
                return None
            
            func_def = tree.body[0]
            
            # Extract parameter information
            params = []
            for param in func_def.args.args:
                param_name = param.arg
                # TODO: Infer parameter types from annotations or usage
                param_type = 'Any'
                params.append((param_name, param_type))
            
            # Extract return type
            return_type = 'Any'
            if func_def.returns:
                return_type = ast.unparse(func_def.returns)
            
            return FunctionSignature(
                name=func.__name__,
                parameters=params,
                return_type=return_type
            )
            
        except Exception:
            return None
    
    def _infer_class_info(self, cls: type) -> Optional[ClassInfo]:
        """Infer information about a class."""
        import inspect
        
        try:
            # Extract class attributes and methods
            attributes = []
            methods = []
            
            for name, member in inspect.getmembers(cls):
                if name.startswith('_'):
                    continue  # Skip private members
                
                if inspect.isfunction(member) or inspect.ismethod(member):
                    # It's a method, infer its signature
                    sig = self._infer_function_signature(member)
                    if sig:
                        methods.append(sig)
                else:
                    # It's an attribute, infer its type
                    # TODO: Infer attribute type from usage or annotations
                    attributes.append((name, 'Any'))
            
            return ClassInfo(
                name=cls.__name__,
                attributes=attributes,
                methods=methods
            )
            
        except Exception:
            return None


# Global cache instance
_cache_instance: Optional[StubCache] = None


def get_cache() -> StubCache:
    """Get the global stub cache instance."""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = StubCache()
    return _cache_instance


def set_cache(cache: StubCache) -> None:
    """Set the global stub cache instance."""
    global _cache_instance
    _cache_instance = cache


def clear_cache(module_name: Optional[str] = None) -> None:
    """Clear the stub cache."""
    get_cache().clear(module_name)
