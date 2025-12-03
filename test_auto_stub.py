#!/usr/bin/env python3
"""Test script for the auto-stub generation feature."""

import sys
import os
import subprocess
import tempfile


def test_basic_functionality():
    """Test basic auto-stub functionality."""
    print("Testing basic auto-stub functionality...")
    
    # Create a simple test file
    test_content = '''
# Test file for auto-stub feature
import requests

# Make a simple request
response = requests.get("https://example.com")
print(f"Status code: {response.status_code}")
'''
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
        f.write(test_content)
        test_file = f.name
    
    try:
        # Run mypy with auto-stub
        result = subprocess.run(
            [sys.executable, "-m", "mypy", "--auto-stub", test_file],
            capture_output=True,
            text=True
        )
        
        print(f"Return code: {result.returncode}")
        
        if result.returncode == 0:
            print("✓ Basic auto-stub functionality works!")
            return True
        else:
            print(f"✗ Error output:")
            print(result.stderr)
            return False
            
    finally:
        os.unlink(test_file)


def test_clear_cache():
    """Test clearing the stub cache."""
    print("\nTesting clear cache functionality...")
    
    # Run clear cache command
    result = subprocess.run(
        [sys.executable, "-m", "mypy", "--clear-stub-cache"],
        capture_output=True,
        text=True
    )
    
    if result.returncode == 0 and "Stub cache cleared successfully" in result.stdout:
        print("✓ Clear cache functionality works!")
        return True
    else:
        print(f"✗ Error: {result.stderr}")
        return False


def test_custom_module():
    """Test auto-stub with a custom untyped module."""
    print("\nTesting auto-stub with custom module...")
    
    # Create a custom untyped module
    module_content = '''
"""A custom untyped module."""

def add(a, b):
    """Add two numbers."""
    return a + b

def greet(name):
    """Greet someone."""
    return f"Hello, {name}!"
'''
    
    # Create test file
    test_content = '''
from custom_module import add, greet

result1 = add(1, 2)
result2 = greet("Alice")

print(f"Add result: {result1}")
print(f"Greet result: {result2}")
'''
    
    # Create files in a temporary directory
    with tempfile.TemporaryDirectory() as temp_dir:
        # Create module file
        module_file = os.path.join(temp_dir, "custom_module.py")
        with open(module_file, "w") as f:
            f.write(module_content)
        
        # Create test file
        test_file = os.path.join(temp_dir, "test_custom.py")
        with open(test_file, "w") as f:
            f.write(test_content)
        
        # Run mypy with auto-stub
        result = subprocess.run(
            [sys.executable, "-m", "mypy", "--auto-stub", test_file],
            capture_output=True,
            text=True,
            cwd=temp_dir
        )
        
        if result.returncode == 0:
            print("✓ Auto-stub with custom module works!")
            return True
        else:
            print(f"✗ Error: {result.stderr}")
            return False


def test_cache_expiration():
    """Test cache expiration setting."""
    print("\nTesting cache expiration...")
    
    # Create a simple test file
    test_content = '''
import time

time.sleep(0.1)
'''
    
    with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False) as f:
        f.write(test_content)
        test_file = f.name
    
    try:
        # Run mypy with short cache expiration
        result = subprocess.run(
            [sys.executable, "-m", "mypy", "--auto-stub", "--stub-cache-expire", "1", test_file],
            capture_output=True,
            text=True
        )
        
        if result.returncode == 0:
            print("✓ Cache expiration setting works!")
            return True
        else:
            print(f"✗ Error: {result.stderr}")
            return False
            
    finally:
        os.unlink(test_file)


def main():
    """Run all tests."""
    print("=" * 60)
    print("Testing Mypy Auto-Stub Generation Feature")
    print("=" * 60)
    
    tests = [
        test_basic_functionality,
        test_clear_cache,
        test_custom_module,
        test_cache_expiration
    ]
    
    passed = 0
    total = len(tests)
    
    for test in tests:
        try:
            if test():
                passed += 1
        except Exception as e:
            print(f"✗ Test failed with exception: {e}")
    
    print(f"\n{'=' * 60}")
    print(f"Test Results: {passed}/{total} passed")
    print(f"{'=' * 60}")
    
    if passed == total:
        print("\n🎉 All tests passed! The auto-stub feature is working correctly.")
        return 0
    else:
        print("\n❌ Some tests failed. Please check the output above.")
        return 1


if __name__ == "__main__":
    sys.exit(main())