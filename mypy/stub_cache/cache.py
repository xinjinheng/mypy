"""Cache management for inferred stubs."""

import os
import json
import hashlib
import time
from typing import Any, Dict, List, Optional, Tuple
from dataclasses import dataclass, asdict


@dataclass
class CacheEntry:
    """Represents a single entry in the stub cache."""
    # Basic information
    module_name: str
    function_name: str
    # Type information
    signature: Dict[str, Any]
    return_type: Dict[str, Any]
    # Validation information
    library_version: str
    signature_hash: str
    # Cache management information
    created_at: float
    last_used_at: float


class StubCache:
    """Manages the storage and retrieval of inferred stub information."""

    def __init__(self, cache_dir: Optional[str] = None, expire_seconds: int = 86400 * 7) -> None:
        """Initialize the stub cache.

        Args:
            cache_dir: The directory where cache files are stored.
                       If not provided, defaults to ~/.mypy/stub_cache.
            expire_seconds: The number of seconds after which a cache entry expires.
                            Defaults to 7 days.
        """
        if cache_dir is None:
            cache_dir = os.path.join(os.path.expanduser("~"), ".mypy", "stub_cache")
        self.cache_dir = cache_dir
        self.expire_seconds = expire_seconds

        # Ensure the cache directory exists
        os.makedirs(self.cache_dir, exist_ok=True)

    def get(self, module_name: str, function_name: str, library_version: str, signature: Dict[str, Any]) -> Optional[CacheEntry]:
        """Retrieve a cache entry for the specified function.

        Args:
            module_name: The name of the module containing the function.
            function_name: The name of the function.
            library_version: The version of the library containing the function.
            signature: The signature of the function (used to compute the hash).

        Returns:
            The cache entry if it exists and is valid, otherwise None.
        """
        # Compute the signature hash
        signature_hash = self.compute_signature_hash(signature)

        # Get the cache file path
        cache_file = self.get_cache_file_path(module_name, function_name)

        # Check if the cache file exists
        if not os.path.exists(cache_file):
            return None

        try:
            # Read the cache file
            with open(cache_file, 'r') as f:
                data = json.load(f)

            # Convert the JSON data to a CacheEntry object
            entry = CacheEntry(**data)

            # Check if the entry is valid
            if self.is_entry_valid(entry, library_version, signature_hash):
                # Update the last used time
                entry.last_used_at = time.time()
                self.save(entry)
                return entry
            else:
                # The entry is invalid, delete it
                self.delete(module_name, function_name)
                return None

        except (json.JSONDecodeError, KeyError, TypeError):
            # If there's any error reading or parsing the cache file, delete it
            self.delete(module_name, function_name)
            return None

    def save(self, entry: CacheEntry) -> None:
        """Save a cache entry to the cache.

        Args:
            entry: The cache entry to save.
        """
        # Get the cache file path
        cache_file = self.get_cache_file_path(entry.module_name, entry.function_name)

        # Convert the CacheEntry object to JSON
        data = asdict(entry)

        # Write the data to the cache file
        with open(cache_file, 'w') as f:
            json.dump(data, f, indent=2)

    def delete(self, module_name: str, function_name: str) -> None:
        """Delete a cache entry from the cache.

        Args:
            module_name: The name of the module containing the function.
            function_name: The name of the function.
        """
        # Get the cache file path
        cache_file = self.get_cache_file_path(module_name, function_name)

        # Check if the cache file exists and delete it
        if os.path.exists(cache_file):
            os.remove(cache_file)

    def cleanup(self) -> int:
        """Clean up expired cache entries.

        Returns:
            The number of expired entries that were deleted.
        """
        deleted_count = 0

        # Iterate through all files in the cache directory
        for filename in os.listdir(self.cache_dir):
            file_path = os.path.join(self.cache_dir, filename)

            # Check if the file is a cache file
            if os.path.isfile(file_path) and filename.endswith('.json'):
                try:
                    # Read the cache file
                    with open(file_path, 'r') as f:
                        data = json.load(f)

                    # Convert the JSON data to a CacheEntry object
                    entry = CacheEntry(**data)

                    # Check if the entry has expired
                    if self.is_entry_expired(entry):
                        # Delete the expired entry
                        os.remove(file_path)
                        deleted_count += 1

                except (json.JSONDecodeError, KeyError, TypeError):
                    # If there's any error reading or parsing the cache file, delete it
                    os.remove(file_path)
                    deleted_count += 1

        return deleted_count

    def clear_all(self) -> int:
        """Clear all cache entries.

        Returns:
            The number of cache entries that were deleted.
        """
        deleted_count = 0

        # Iterate through all files in the cache directory
        for filename in os.listdir(self.cache_dir):
            file_path = os.path.join(self.cache_dir, filename)

            # Check if the file is a cache file
            if os.path.isfile(file_path) and filename.endswith('.json'):
                # Delete the cache file
                os.remove(file_path)
                deleted_count += 1

        return deleted_count

    def get_cache_file_path(self, module_name: str, function_name: str) -> str:
        """Get the path to the cache file for the specified function.

        Args:
            module_name: The name of the module containing the function.
            function_name: The name of the function.

        Returns:
            The path to the cache file.
        """
        # Replace dots in the module name with underscores to create a valid filename
        safe_module_name = module_name.replace('.', '_')
        # Create the filename
        filename = f"{safe_module_name}_{function_name}.json"
        # Return the full path to the cache file
        return os.path.join(self.cache_dir, filename)

    def compute_signature_hash(self, signature: Dict[str, Any]) -> str:
        """Compute a hash of the function signature.

        Args:
            signature: The signature of the function.

        Returns:
            A hash of the function signature.
        """
        # Convert the signature to a JSON string
        signature_str = json.dumps(signature, sort_keys=True)
        # Compute the SHA256 hash of the signature string
        hash_obj = hashlib.sha256(signature_str.encode('utf-8'))
        # Return the hash as a hexadecimal string
        return hash_obj.hexdigest()

    def is_entry_valid(self, entry: CacheEntry, library_version: str, signature_hash: str) -> bool:
        """Check if a cache entry is valid.

        Args:
            entry: The cache entry to check.
            library_version: The current version of the library containing the function.
            signature_hash: The hash of the current function signature.

        Returns:
            True if the entry is valid, otherwise False.
        """
        # Check if the library version matches
        if entry.library_version != library_version:
            return False

        # Check if the signature hash matches
        if entry.signature_hash != signature_hash:
            return False

        # Check if the entry has expired
        if self.is_entry_expired(entry):
            return False

        # If all checks pass, the entry is valid
        return True

    def is_entry_expired(self, entry: CacheEntry) -> bool:
        """Check if a cache entry has expired.

        Args:
            entry: The cache entry to check.

        Returns:
            True if the entry has expired, otherwise False.
        """
        # Calculate the expiration time
        expiration_time = entry.created_at + self.expire_seconds

        # Check if the current time is greater than the expiration time
        return time.time() > expiration_time


# Example usage:
if __name__ == "__main__":
    # Create a cache instance with a 1-hour expiration
    cache = StubCache(expire_seconds=3600)

    # Create a sample cache entry
    entry = CacheEntry(
        module_name="requests",
        function_name="get",
        signature={
            "args": ["url", "params", "headers"],
            "kwargs": ["timeout", "verify"]
        },
        return_type={"type": "Response"},
        library_version="2.25.1",
        signature_hash=cache.compute_signature_hash({
            "args": ["url", "params", "headers"],
            "kwargs": ["timeout", "verify"]
        }),
        created_at=time.time(),
        last_used_at=time.time()
    )

    # Save the entry to the cache
    cache.save(entry)

    # Retrieve the entry from the cache
    retrieved_entry = cache.get(
        module_name="requests",
        function_name="get",
        library_version="2.25.1",
        signature={
            "args": ["url", "params", "headers"],
            "kwargs": ["timeout", "verify"]
        }
    )

    if retrieved_entry:
        print(f"Retrieved entry: {retrieved_entry}")
    else:
        print("Entry not found or invalid")

    # Clean up expired entries
    deleted_count = cache.cleanup()
    print(f"Deleted {deleted_count} expired entries")

    # Clear all entries
    clear_count = cache.clear_all()
    print(f"Cleared {clear_count} entries")