"""Integration tests for the auto-stub generation feature."""

import os
import tempfile
import sys
import subprocess
from unittest.mock import patch, MagicMock


class TestAutoStubIntegration:
    """Integration tests for the auto-stub generation feature."""
    
    def setup_method(self):
        """Set up a temporary directory for test files."""
        self.temp_dir = tempfile.mkdtemp()
        self.test_file = os.path.join(self.temp_dir, "test_file.py")
    
    def teardown_method(self):
        """Clean up the temporary directory."""
        import shutil
        shutil.rmtree(self.temp_dir)
    
    def test_auto_stub_basic_functionality(self):
        """Test basic auto-stub functionality with a simple script."""
        # Create a test file that uses an untyped third-party library
        test_content = '''
# Test file using an untyped library
import requests

# Make a request to a test API
response = requests.get("https://jsonplaceholder.typicode.com/todos/1")

# Print the result
print(response.json())
'''
        
        with open(self.test_file, "w") as f:
            f.write(test_content)
        
        # Run mypy with auto-stub enabled
        result = subprocess.run(
            [sys.executable, "-m", "mypy", "--auto-stub", self.test_file],
            capture_output=True,
            text=True
        )
        
        # Check that mypy ran without errors (it should use auto-stub for requests)
        # Note: This test assumes that the requests library is installed
        # We're checking that it doesn't fail due to missing stubs
        assert "error: Cannot find implementation or library stub for module named 'requests'" not in result.stderr
    
    def test_auto_stub_with_cache(self):
        """Test that auto-stub uses the cache after initial generation."""
        # Create a test file that uses a simple function
        test_content = '''
# Test file using a simple function
from my_test_module import add_numbers

result = add_numbers(1, 2)
print(result)
'''
        
        with open(self.test_file, "w") as f:
            f.write(test_content)
        
        # Create a simple test module without type annotations
        test_module = os.path.join(self.temp_dir, "my_test_module.py")
        module_content = '''
def add_numbers(a, b):
    return a + b
'''
        
        with open(test_module, "w") as f:
            f.write(module_content)
        
        # Add the temp dir to Python path
        sys.path.insert(0, self.temp_dir)
        
        try:
            # First run - should generate cache
            result1 = subprocess.run(
                [sys.executable, "-m", "mypy", "--auto-stub", self.test_file],
                capture_output=True,
                text=True
            )
            
            # Second run - should use cache
            result2 = subprocess.run(
                [sys.executable, "-m", "mypy", "--auto-stub", self.test_file],
                capture_output=True,
                text=True
            )
            
            # Both runs should complete without errors about missing stubs
            assert "error: Cannot find implementation or library stub for module named 'my_test_module'" not in result1.stderr
            assert "error: Cannot find implementation or library stub for module named 'my_test_module'" not in result2.stderr
            
        finally:
            # Remove temp dir from Python path
            sys.path.pop(0)
    
    def test_auto_stub_with_stub_cache_expire(self):
        """Test that auto-stub respects the cache expiration setting."""
        # Create a test file
        test_content = '''
from time import sleep

sleep(1)
'''
        
        with open(self.test_file, "w") as f:
            f.write(test_content)
        
        # Run mypy with a very short cache expiration
        result = subprocess.run(
            [sys.executable, "-m", "mypy", "--auto-stub", "--stub-cache-expire", "0", self.test_file],
            capture_output=True,
            text=True
        )
        
        # Check that it completes without errors
        assert "error:" not in result.stderr or "Cannot find implementation or library stub" not in result.stderr
    
    def test_clear_stub_cache_command(self):
        """Test the --clear-stub-cache command line option."""
        # Run the clear cache command
        result = subprocess.run(
            [sys.executable, "-m", "mypy", "--clear-stub-cache"],
            capture_output=True,
            text=True
        )
        
        # Check that it completes successfully
        assert result.returncode == 0
        assert "Stub cache cleared successfully." in result.stdout
    
    def test_auto_stub_with_multiple_modules(self):
        """Test auto-stub with multiple untyped modules."""
        # Create test files
        test_content = '''
from module1 import func1
from module2 import func2

result1 = func1("hello")
result2 = func2(123)

print(result1, result2)
'''
        
        with open(self.test_file, "w") as f:
            f.write(test_content)
        
        # Create module1
        module1 = os.path.join(self.temp_dir, "module1.py")
        module1_content = '''
def func1(s):
    return s.upper()
'''
        
        with open(module1, "w") as f:
            f.write(module1_content)
        
        # Create module2
        module2 = os.path.join(self.temp_dir, "module2.py")
        module2_content = '''
def func2(n):
    return n * 2
'''
        
        with open(module2, "w") as f:
            f.write(module2_content)
        
        # Add temp dir to Python path
        sys.path.insert(0, self.temp_dir)
        
        try:
            # Run mypy with auto-stub
            result = subprocess.run(
                [sys.executable, "-m", "mypy", "--auto-stub", self.test_file],
                capture_output=True,
                text=True
            )
            
            # Check that it handles both modules without errors
            assert "error: Cannot find implementation or library stub for module named 'module1'" not in result.stderr
            assert "error: Cannot find implementation or library stub for module named 'module2'" not in result.stderr
            
        finally:
            sys.path.pop(0)