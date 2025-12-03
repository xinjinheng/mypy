#!/usr/bin/env python3
"""Example showing how to use the auto-stub generation feature in mypy."""

# This example demonstrates how mypy can automatically infer types for
# third-party libraries without type annotations using the --auto-stub flag.

# First, let's import some modules that typically don't have type annotations
import requests
import json
import urllib.parse
from datetime import datetime


# Example 1: Using requests library
print("Example 1: Using requests library")
print("=" * 50)

try:
    # Make a GET request to a JSON API
    response = requests.get("https://jsonplaceholder.typicode.com/todos/1")
    
    # Check if the request was successful
    if response.status_code == 200:
        # Parse the JSON response
        todo = response.json()
        
        # Print the result
        print(f"Todo ID: {todo['id']}")
        print(f"Title: {todo['title']}")
        print(f"Completed: {todo['completed']}")
        
        # Access response headers
        content_type = response.headers.get('content-type')
        print(f"Content-Type: {content_type}")
        
except requests.exceptions.RequestException as e:
    print(f"Error: {e}")

print()


# Example 2: Using urllib.parse
print("Example 2: Using urllib.parse")
print("=" * 50)

# URL encoding example
url = "https://example.com/search?q=python mypy"
encoded_url = urllib.parse.quote(url)
print(f"Original URL: {url}")
print(f"Encoded URL: {encoded_url}")

# URL parsing example
parsed_url = urllib.parse.urlparse(url)
print(f"Scheme: {parsed_url.scheme}")
print(f"Netloc: {parsed_url.netloc}")
print(f"Path: {parsed_url.path}")
print(f"Query: {parsed_url.query}")

# Parse query parameters
query_params = urllib.parse.parse_qs(parsed_url.query)
print(f"Query parameters: {query_params}")

print()


# Example 3: Using json module with custom data
print("Example 3: Using json module")
print("=" * 50)

# Create some data
user_data = {
    "name": "Alice",
    "age": 30,
    "is_active": True,
    "roles": ["admin", "user"],
    "created_at": datetime.now().isoformat(),
    "address": {
        "street": "123 Main St",
        "city": "Anytown",
        "zipcode": "12345"
    }
}

# Convert to JSON string
json_str = json.dumps(user_data, indent=2)
print("JSON string:")
print(json_str)

# Parse back from JSON
parsed_data = json.loads(json_str)
print("\nParsed data:")
print(f"Name: {parsed_data['name']}")
print(f"Age: {parsed_data['age']}")
print(f"Roles: {parsed_data['roles']}")

print()


# Example 4: Using a custom untyped module
print("Example 4: Using a custom untyped module")
print("=" * 50)

# Let's create a simple untyped module on the fly
import tempfile
import os
import sys

# Create a temporary module file
module_code = '''
"""An untyped module example."""

def greet(name):
    """Greet a person by name."""
    return f"Hello, {name}!"

def calculate_area(width, height):
    """Calculate the area of a rectangle."""
    return width * height

def process_data(data_list):
    """Process a list of data."""
    return [item * 2 for item in data_list]

def get_user_info(user_id):
    """Get user information by ID."""
    users = {
        1: {"name": "Bob", "age": 25},
        2: {"name": "Charlie", "age": 35},
        3: {"name": "David", "age": 45}
    }
    return users.get(user_id, {"error": "User not found"})
'''

# Write to a temporary file
with tempfile.NamedTemporaryFile(mode='w', suffix='.py', delete=False, dir='.') as f:
    f.write(module_code)
    temp_module_path = f.name

# Import the temporary module
temp_module_name = os.path.splitext(os.path.basename(temp_module_path))[0]
sys.path.insert(0, '.')

# Try to import the module
try:
    import importlib.util
    spec = importlib.util.spec_from_file_location(temp_module_name, temp_module_path)
    if spec and spec.loader:
        untyped_module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(untyped_module)
        
        # Use the untyped module functions
        print(f"Greeting: {untyped_module.greet('Alice')}")
        print(f"Area: {untyped_module.calculate_area(5, 10)}")
        print(f"Processed data: {untyped_module.process_data([1, 2, 3, 4])}")
        print(f"User info: {untyped_module.get_user_info(2)}")
        
except ImportError as e:
    print(f"Error importing temporary module: {e}")

# Clean up
os.unlink(temp_module_path)
if '.' in sys.path:
    sys.path.remove('.')

print()
print("=" * 50)
print("Example completed!")
print()
print("To run this with mypy and auto-stub generation:")
print(f"mypy --auto-stub {__file__}")
print()
print("To see the generated cache:")
print("ls ~/.mypy/stub_cache/")