"""Unit tests for the stub_cache module."""

import os
import tempfile
import time
import json
from unittest.mock import patch
from mypy.stub_cache import StubCache, FunctionSignature, CacheEntry


class TestStubCache:
    """Tests for the StubCache class."""
    
    def setup_method(self):
        """Set up a temporary directory for cache tests."""
        self.temp_dir = tempfile.mkdtemp()
        self.cache = StubCache(cache_dir=self.temp_dir, expire_days=1)
        
        # Create a test signature
        self.test_signature = FunctionSignature(
            name="test_function",
            module="test_module",
            parameters={"arg1": "int", "arg2": "str"},
            return_type="bool",
            docstring="Test function",
            version="1.0.0"
        )
    
    def teardown_method(self):
        """Clean up the temporary directory."""
        import shutil
        shutil.rmtree(self.temp_dir)
    
    def test_add_and_get_signature(self):
        """Test adding and retrieving a signature from the cache."""
        # Add signature to cache
        self.cache.add_signature(self.test_signature)
        
        # Retrieve signature from cache
        retrieved = self.cache.get_signature("test_module", "test_function")
        
        # Verify the retrieved signature matches the original
        assert retrieved is not None
        assert retrieved.name == self.test_signature.name
        assert retrieved.module == self.test_signature.module
        assert retrieved.parameters == self.test_signature.parameters
        assert retrieved.return_type == self.test_signature.return_type
    
    def test_remove_signature(self):
        """Test removing a signature from the cache."""
        # Add signature to cache
        self.cache.add_signature(self.test_signature)
        
        # Remove signature from cache
        result = self.cache.remove_signature("test_module", "test_function")
        
        # Verify the signature was removed
        assert result is True
        assert self.cache.get_signature("test_module", "test_function") is None
    
    def test_remove_nonexistent_signature(self):
        """Test removing a signature that doesn't exist."""
        # Try to remove a non-existent signature
        result = self.cache.remove_signature("test_module", "nonexistent_function")
        
        # Verify the operation returns False
        assert result is False
    
    def test_clear_module(self):
        """Test clearing all signatures for a module."""
        # Add multiple signatures for the same module
        self.cache.add_signature(self.test_signature)
        
        another_signature = FunctionSignature(
            name="another_function",
            module="test_module",
            parameters={"arg": "float"},
            return_type="str",
            version="1.0.0"
        )
        self.cache.add_signature(another_signature)
        
        # Clear the module
        self.cache.clear_module("test_module")
        
        # Verify all signatures for the module were removed
        assert self.cache.get_signature("test_module", "test_function") is None
        assert self.cache.get_signature("test_module", "another_function") is None
    
    def test_cache_expiration(self):
        """Test that cache entries expire after the specified time."""
        # Create a cache with a very short expiration time
        cache = StubCache(cache_dir=self.temp_dir, expire_days=0.00001)  # ~86 seconds
        
        # Add signature to cache
        cache.add_signature(self.test_signature)
        
        # Verify the signature is initially present
        assert cache.get_signature("test_module", "test_function") is not None
        
        # Wait for the cache to expire
        time.sleep(0.1)
        
        # Verify the signature is no longer present
        assert cache.get_signature("test_module", "test_function") is None
    
    def test_clear_expired(self):
        """Test clearing expired cache entries."""
        # Add a valid signature
        self.cache.add_signature(self.test_signature)
        
        # Add an expired signature by manually setting the timestamp
        expired_signature = FunctionSignature(
            name="expired_function",
            module="test_module",
            parameters={}, 
            return_type="None",
            version="1.0.0"
        )
        
        expired_entry = CacheEntry(
            signature=expired_signature,
            timestamp=time.time() - (2 * 24 * 60 * 60),  # 2 days ago
            hash=self.cache._generate_hash(expired_signature),
            source="runtime"
        )
        
        key = f"{expired_signature.module}.{expired_signature.name}"
        self.cache._cache[key] = expired_entry
        
        # Clear expired entries
        cleared_count = self.cache.clear_expired()
        
        # Verify only the expired entry was cleared
        assert cleared_count == 1
        assert self.cache.get_signature("test_module", "test_function") is not None
        assert self.cache.get_signature("test_module", "expired_function") is None
    
    def test_clear_all(self):
        """Test clearing all cache entries."""
        # Add multiple signatures
        self.cache.add_signature(self.test_signature)
        
        another_signature = FunctionSignature(
            name="another_function",
            module="another_module",
            parameters={"arg": "list[int]"},
            return_type="dict[str, int]",
            version="2.0.0"
        )
        self.cache.add_signature(another_signature)
        
        # Clear all entries
        self.cache.clear_all()
        
        # Verify all entries were cleared
        assert not self.cache._cache
        assert len(os.listdir(self.temp_dir)) == 0
    
    def test_get_all_signatures(self):
        """Test getting all signatures in the cache."""
        # Add multiple signatures
        self.cache.add_signature(self.test_signature)
        
        another_signature = FunctionSignature(
            name="another_function",
            module="another_module",
            parameters={"arg": "list[int]"},
            return_type="dict[str, int]",
            version="2.0.0"
        )
        self.cache.add_signature(another_signature)
        
        # Get all signatures
        all_signatures = self.cache.get_all_signatures()
        
        # Verify all signatures are returned
        assert len(all_signatures) == 2
        
        # Get signatures for a specific module
        module_signatures = self.cache.get_all_signatures("test_module")
        assert len(module_signatures) == 1
        assert next(iter(module_signatures)).name == "test_function"
    
    def test_verify_signature(self):
        """Test verifying a signature against the cache."""
        # Add signature to cache
        self.cache.add_signature(self.test_signature)
        
        # Verify the signature matches
        assert self.cache.verify_signature(self.test_signature) is True
        
        # Modify the signature
        modified_signature = FunctionSignature(
            name="test_function",
            module="test_module",
            parameters={"arg1": "int", "arg2": "str", "arg3": "bool"},  # Added parameter
            return_type="bool",
            docstring="Test function",
            version="1.0.0"
        )
        
        # Verify the modified signature doesn't match
        assert self.cache.verify_signature(modified_signature) is False
    
    def test_cache_persistence(self):
        """Test that cache entries are persisted to disk."""
        # Add signature to cache
        self.cache.add_signature(self.test_signature)
        
        # Create a new cache instance pointing to the same directory
        new_cache = StubCache(cache_dir=self.temp_dir, expire_days=1)
        
        # Verify the signature is loaded from disk
        retrieved = new_cache.get_signature("test_module", "test_function")
        assert retrieved is not None
        assert retrieved.name == self.test_signature.name