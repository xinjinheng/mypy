# Auto-Stub Generation for Mypy

This module provides automatic stub generation and caching for third-party libraries without type annotations, reducing the effort required to use mypy with untyped codebases.

## Features

- **Dynamic Type Inference**: Automatically infers type information from runtime function calls
- **Local Type Cache**: Stores inferred type information in `~/.mypy/stub_cache` for future use
- **Incremental Updates**: Only updates cache entries when function signatures change
- **Cache Expiration**: Configurable cache expiration period to keep types up-to-date
- **Command Line Integration**: Seamless integration with mypy's existing command line interface

## Usage

### Basic Usage

To enable automatic stub generation, simply run mypy with the `--auto-stub` flag:

```bash
mypy --auto-stub your_script.py
```

### Configuration Options

#### Cache Expiration

You can configure how long cached stubs are kept before they expire using the `--stub-cache-expire` flag:

```bash
mypy --auto-stub --stub-cache-expire 14 your_script.py
```

This will keep cached stubs for 14 days instead of the default 7 days.

#### Clearing the Cache

To clear all cached stubs, use the `--clear-stub-cache` command:

```bash
mypy --clear-stub-cache
```

## How It Works

1. **Type Collection**: When a function from an untyped third-party library is called, the system collects type information about the arguments and return value
2. **Signature Generation**: A function signature is generated from the collected type information
3. **Cache Storage**: The signature is stored in a local cache directory (`~/.mypy/stub_cache`)
4. **Cache Lookup**: On subsequent runs, mypy will first check the cache for existing type information before attempting to infer types again

## Cache Structure

The cache is stored in `~/.mypy/stub_cache` and organized by module name. Each module has its own JSON cache file containing function signatures:

```
~/.mypy/stub_cache/
├── requests.json
├── numpy.json
└── pandas.json
```

Each cache file contains entries like this:

```json
{
  "requests.get": {
    "signature": {
      "name": "get",
      "module": "requests",
      "parameters": {
        "url": "str",
        "params": "Optional[Dict[str, Any]]",
        "headers": "Optional[Dict[str, Any]]"
      },
      "return_type": "requests.Response",
      "docstring": "Sends a GET request.",
      "version": "2.25.1"
    },
    "timestamp": 1620000000.0,
    "hash": "a1b2c3d4e5f6",
    "source": "runtime"
  }
}
```

## Compatibility

- **Python Versions**: Python 3.6 and above
- **Mypy Versions**: Compatible with mypy 0.900 and above
- **Operating Systems**: Windows, macOS, and Linux

## Limitations

1. **Runtime Overhead**: The first run with `--auto-stub` enabled will have some runtime overhead as types are collected
2. **Dynamic Functions**: Functions with highly dynamic behavior may have less accurate type inference
3. **Side Effects**: Functions with side effects may behave differently when instrumented for type collection
4. **Type Complexity**: Complex generic types may not be inferred accurately

## Advanced Usage

### Programmatically Using the Stub Cache

You can also use the stub cache programmatically:

```python
from mypy.stub_cache import StubCache
from mypy.stub_cache.type_collector import TypeCollector

# Create a cache instance
cache = StubCache(expire_days=7)

# Create a type collector
collector = TypeCollector(cache)

# Instrument a module for type collection
collector.instrument_module("requests")

# Use the module as usual
import requests
response = requests.get("https://example.com")

# The type information is now in the cache
signature = cache.get_signature("requests", "get")
print(signature)
```

### Generating Stub Files

You can generate actual stub files from the cache:

```python
from mypy.stub_cache import StubCache
from mypy.stub_cache.type_collector import TypeCollector

# Create a cache instance
cache = StubCache()

# Generate stub code for a module
collector = TypeCollector(cache)
stub_code = collector.generate_stub_code("requests")

# Save the stub code to a file
collector.save_stub("requests", output_dir="./stubs")
```

## Contributing

Contributions are welcome! Please see the main mypy CONTRIBUTING.md file for guidelines.

## License

This module is part of mypy and is licensed under the MIT License.