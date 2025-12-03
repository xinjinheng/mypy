"""Automatic stub generation and caching for untyped third-party libraries.

This module provides functionality to automatically generate type stubs for
third-party libraries that don't have type annotations. It uses runtime
inspection and type inference to collect type information and caches the
results for future use.
"""

import os
import json
import hashlib
import datetime
import importlib
import inspect
from typing import Dict, List, Optional, Tuple, Any, Set
from dataclasses import dataclass, asdict


@dataclass
class FunctionSignature:
    """Represents a function's type signature."""
    module_name: str
    function_name: str
    parameters: Dict[str, str]
    return_type: str
    docstring: Optional[str] = None
    source_code: Optional[str] = None


@dataclass
class CacheEntry:
    """Represents a cached stub entry."""
    signature: FunctionSignature
    hash: str
    timestamp: str
    last_used: str


class StubCache:
    """Manages caching and retrieval of automatically generated stubs."""
    
    def __init__(self, cache_dir: Optional[str] = None, expire_days: int = 7):
        """Initialize the stub cache.
        
        Args:
            cache_dir: Directory to store cache files (default: ~/.mypy/stub_cache)
            expire_days: Number of days to keep cached entries before they expire
        """
        if cache_dir is None:
            cache_dir = os.path.expanduser("~/.mypy/stub_cache")
        self.cache_dir = cache_dir
        self.expire_days = expire_days
        
        # Create cache directory if it doesn't exist
        os.makedirs(self.cache_dir, exist_ok=True)
        
        # Load existing cache
        self._cache: Dict[str, CacheEntry] = self._load_cache()
        
        # Clean up expired entries
        self._clean_expired_entries()
    
    def _get_cache_file_path(self) -> str:
        """Get the path to the cache file."""
        return os.path.join(self.cache_dir, "stub_cache.json")
    
    def _load_cache(self) -> Dict[str, CacheEntry]:
        """Load cache from disk."""
        cache_file = self._get_cache_file_path()
        if not os.path.exists(cache_file):
            return {}
        
        try:
            with open(cache_file, "r", encoding="utf-8") as f:
                data = json.load(f)
            
            # Convert to CacheEntry objects
            cache = {}
            for key, entry_data in data.items():
                signature_data = entry_data.pop("signature")
                signature = FunctionSignature(**signature_data)
                cache[key] = CacheEntry(signature=signature, **entry_data)
            
            return cache
        except (json.JSONDecodeError, KeyError, TypeError):
            # If cache is corrupted, return empty cache
            return {}
    
    def _save_cache(self) -> None:
        """Save cache to disk."""
        cache_file = self._get_cache_file_path()
        
        # Convert CacheEntry objects to dictionaries
        data = {}
        for key, entry in self._cache.items():
            entry_dict = asdict(entry)
            # Convert signature to dict separately
            entry_dict["signature"] = asdict(entry.signature)
            data[key] = entry_dict
        
        with open(cache_file, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, default=str)
    
    def _generate_hash(self, signature: FunctionSignature) -> str:
        """Generate a hash for a function signature."""
        hash_input = f"{signature.module_name}.{signature.function_name}"
        hash_input += str(signature.parameters)
        hash_input += signature.return_type
        
        return hashlib.md5(hash_input.encode("utf-8")).hexdigest()
    
    def _is_expired(self, entry: CacheEntry) -> bool:
        """Check if a cache entry has expired."""
        try:
            timestamp = datetime.datetime.fromisoformat(entry.timestamp)
            expire_date = timestamp + datetime.timedelta(days=self.expire_days)
            return datetime.datetime.now() > expire_date
        except (ValueError, TypeError):
            # If timestamp is invalid, consider it expired
            return True
    
    def _clean_expired_entries(self) -> None:
        """Remove expired entries from the cache."""
        expired_keys = [key for key, entry in self._cache.items() if self._is_expired(entry)]
        for key in expired_keys:
            del self._cache[key]
        
        if expired_keys:
            self._save_cache()
    
    def _get_cache_key(self, module_name: str, function_name: str) -> str:
        """Generate a cache key for a function."""
        return f"{module_name}.{function_name}"
    
    def add_signature(self, signature: FunctionSignature) -> None:
        """Add a function signature to the cache.
        
        Args:
            signature: The function signature to add
        """
        key = self._get_cache_key(signature.module_name, signature.function_name)
        
        # Update last used timestamp if entry exists
        if key in self._cache:
            self._cache[key].last_used = datetime.datetime.now().isoformat()
            self._save_cache()
            return
        
        # Create new cache entry
        entry = CacheEntry(
            signature=signature,
            hash=self._generate_hash(signature),
            timestamp=datetime.datetime.now().isoformat(),
            last_used=datetime.datetime.now().isoformat()
        )
        
        self._cache[key] = entry
        self._save_cache()
    
    def get_signature(self, module_name: str, function_name: str) -> Optional[FunctionSignature]:
        """Get a function signature from the cache.
        
        Args:
            module_name: Name of the module
            function_name: Name of the function
            
        Returns:
            The function signature if found, None otherwise
        """
        key = self._get_cache_key(module_name, function_name)
        
        if key not in self._cache:
            return None
        
        entry = self._cache[key]
        
        # Check if entry has expired
        if self._is_expired(entry):
            del self._cache[key]
            self._save_cache()
            return None
        
        # Update last used timestamp
        entry.last_used = datetime.datetime.now().isoformat()
        self._save_cache()
        
        return entry.signature
    
    def remove_signature(self, module_name: str, function_name: str) -> bool:
        """Remove a function signature from the cache.
        
        Args:
            module_name: Name of the module
            function_name: Name of the function
            
        Returns:
            True if the signature was removed, False otherwise
        """
        key = self._get_cache_key(module_name, function_name)
        
        if key in self._cache:
            del self._cache[key]
            self._save_cache()
            return True
        
        return False
    
    def clear_module(self, module_name: str) -> int:
        """Clear all signatures for a specific module.
        
        Args:
            module_name: Name of the module
            
        Returns:
            Number of signatures removed
        """
        keys_to_remove = [key for key in self._cache if key.startswith(f"{module_name}.")]
        
        for key in keys_to_remove:
            del self._cache[key]
        
        if keys_to_remove:
            self._save_cache()
        
        return len(keys_to_remove)
    
    def clear_all(self) -> int:
        """Clear all cached signatures.
        
        Returns:
            Number of signatures removed
        """
        count = len(self._cache)
        self._cache.clear()
        self._save_cache()
        return count
    
    def get_all_signatures(self, module_name: Optional[str] = None) -> List[FunctionSignature]:
        """Get all signatures in the cache.
        
        Args:
            module_name: If specified, only return signatures for this module
            
        Returns:
            List of function signatures
        """
        signatures = []
        for entry in self._cache.values():
            if module_name is None or entry.signature.module_name == module_name:
                signatures.append(entry.signature)
        
        return signatures
    
    def get_cache_info(self) -> Dict[str, Any]:
        """Get cache statistics.
        
        Returns:
            Dictionary with cache statistics
        """
        total_entries = len(self._cache)
        
        # Calculate age distribution
        now = datetime.datetime.now()
        age_distribution = {
            "0-1 days": 0,
            "1-3 days": 0,
            "3-7 days": 0,
            ">7 days": 0
        }
        
        for entry in self._cache.values():
            try:
                timestamp = datetime.datetime.fromisoformat(entry.timestamp)
                age = (now - timestamp).days
                
                if age < 1:
                    age_distribution["0-1 days"] += 1
                elif age < 3:
                    age_distribution["1-3 days"] += 1
                elif age < 7:
                    age_distribution["3-7 days"] += 1
                else:
                    age_distribution[">7 days"] += 1
            except (ValueError, TypeError):
                age_distribution[">7 days"] += 1
        
        return {
            "total_entries": total_entries,
            "age_distribution": age_distribution,
            "cache_dir": self.cache_dir,
            "expire_days": self.expire_days
        }
    
    def verify_signature(self, signature: FunctionSignature) -> bool:
        """Verify that a signature matches the cached version.
        
        Args:
            signature: The signature to verify
            
        Returns:
            True if the signature matches the cached version, False otherwise
        """
        key = self._get_cache_key(signature.module_name, signature.function_name)
        
        if key not in self._cache:
            return False
        
        entry = self._cache[key]
        return entry.hash == self._generate_hash(signature)


def collect_type_info(module_name: str, function_name: str) -> Optional[FunctionSignature]:
    """Collect type information for a function using runtime inspection.
    
    Args:
        module_name: Name of the module
        function_name: Name of the function
        
    Returns:
        Function signature with type information if successful, None otherwise
    """
    try:
        # Import the module
        module = importlib.import_module(module_name)
        
        # Get the function
        func = getattr(module, function_name)
        
        # Check if it's actually a function
        if not inspect.isfunction(func):
            return None
        
        # Get function signature
        sig = inspect.signature(func)
        
        # Collect parameter types
        parameters = {}
        for name, param in sig.parameters.items():
            # Try to get type from annotation
            if param.annotation is not param.empty:
                param_type = str(param.annotation)
            else:
                # If no annotation, use Any
                param_type = "Any"
            
            parameters[name] = param_type
        
        # Get return type
        if sig.return_annotation is not sig.empty:
            return_type = str(sig.return_annotation)
        else:
            return_type = "Any"
        
        # Get docstring
        docstring = inspect.getdoc(func)
        
        # Get source code
        try:
            source_code = inspect.getsource(func)
        except OSError:
            source_code = None
        
        return FunctionSignature(
            module_name=module_name,
            function_name=function_name,
            parameters=parameters,
            return_type=return_type,
            docstring=docstring,
            source_code=source_code
        )
    except (ImportError, AttributeError, TypeError, ValueError):
        # Failed to import module or get function
        return None

def generate_stub_code(signature: FunctionSignature) -> str:
    """Generate stub code for a function signature.
    
    Args:
        signature: The function signature
        
    Returns:
        String containing the stub code
    """
    # Start with docstring if available
    code = []
    if signature.docstring:
        # Escape quotes in docstring
        escaped_docstring = signature.docstring.replace('"""', '\\"""')
        code.append(f'"""{escaped_docstring}"""')
        code.append("")
    
    # Build parameter list
    param_list = []
    for name, param_type in signature.parameters.items():
        param_list.append(f"{name}: {param_type}")
    
    # Build function definition
    param_str = ", ".join(param_list)
    code.append(f"def {signature.function_name}({param_str}) -> {signature.return_type}:")
    code.append("    ...")
    code.append("")
    
    return "\n".join(code)

def generate_module_stub(module_name: str, cache: StubCache) -> str:
    """Generate stub code for an entire module.
    
    Args:
        module_name: Name of the module
        cache: Stub cache instance
        
    Returns:
        String containing the module stub code
    """
    # Get all signatures for the module
    signatures = cache.get_all_signatures(module_name)
    
    if not signatures:
        return ""
    
    # Generate stub code
    code = []
    code.append(f"""Type stubs for {module_name}"
""
Automatically generated by mypy's auto-stub feature.
Do not edit this file manually.
""")
    code.append("")
    
    # Add imports for common types
    used_types = set()
    for sig in signatures:
        # Check parameter types
        for param_type in sig.parameters.values():
            if param_type not in ("Any", "int", "float", "str", "bool", "None", "list", "dict", "tuple", "set"):
                used_types.add(param_type)
        
        # Check return type
        if sig.return_type not in ("Any", "int", "float", "str", "bool", "None", "list", "dict", "tuple", "set"):
            used_types.add(sig.return_type)
    
    # Add necessary imports
    if used_types:
        code.append("from typing import " + ", ".join(sorted(used_types)))
        code.append("")
    
    # Add function stubs
    for sig in signatures:
        code.append(generate_stub_code(sig))
    
    return "\n".join(code)


def get_or_generate_signature(module_name: str, function_name: str, cache: StubCache) -> Optional[FunctionSignature]:
    """Get a signature from cache or generate it if not available.
    
    Args:
        module_name: Name of the module
        function_name: Name of the function
        cache: Stub cache instance
        
    Returns:
        Function signature if successful, None otherwise
    """
    # Try to get from cache first
    signature = cache.get_signature(module_name, function_name)
    if signature:
        return signature
    
    # Generate new signature
    signature = collect_type_info(module_name, function_name)
    if signature:
        cache.add_signature(signature)
    
    return signature