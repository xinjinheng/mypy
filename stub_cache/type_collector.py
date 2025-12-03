"""Module for runtime type collection from third-party library calls."""

import inspect
import sys
import traceback
from typing import Dict, Any, Optional, Type, Callable
from dataclasses import dataclass

from mypy.stub_cache import FunctionSignature, StubCache


@dataclass
class CallInfo:
    """Represents information about a function call."""
    module_name: str
    function_name: str
    args: tuple
    kwargs: Dict[str, Any]
    return_value: Any
    exception: Optional[Exception] = None


class TypeCollector:
    """Collects type information from function calls at runtime."""
    
    def __init__(self, cache: StubCache):
        self.cache = cache
        self._original_functions: Dict[str, Callable] = {}
    
    def _get_qualified_name(self, obj: Any) -> str:
        """Get the fully qualified name of an object."""
        if hasattr(obj, "__module__") and hasattr(obj, "__qualname__"):
            return f"{obj.__module__}.{obj.__qualname__}"
        return str(obj)
    
    def _infer_type(self, value: Any) -> str:
        """Infer the type of a value as a string."""
        if value is None:
            return "None"
        
        if isinstance(value, type):
            return self._get_qualified_name(value)
        
        try:
            return self._get_qualified_name(type(value))
        except Exception:
            return str(type(value).__name__)
    
    def _wrap_function(self, module_name: str, function_name: str, func: Callable) -> Callable:
        """Wrap a function to collect type information when called."""
        def wrapped(*args: Any, **kwargs: Any) -> Any:
            try:
                result = func(*args, **kwargs)
                exception = None
            except Exception as e:
                result = None
                exception = e
            
            # Collect type information
            try:
                sig = inspect.signature(func)
                params = {}
                
                # Map args to parameters
                bound_args = sig.bind(*args, **kwargs)
                bound_args.apply_defaults()
                
                for name, value in bound_args.arguments.items():
                    params[name] = self._infer_type(value)
                
                return_type = self._infer_type(result)
                
                # Create signature and add to cache
                signature = FunctionSignature(
                    name=function_name,
                    module=module_name,
                    parameters=params,
                    return_type=return_type,
                    docstring=inspect.getdoc(func)
                )
                
                self.cache.add_signature(signature)
            except Exception:
                # Skip type collection if there's any error
                pass
            
            if exception:
                raise exception
            return result
        
        return wrapped
    
    def instrument_module(self, module_name: str) -> bool:
        """Instrument all functions in a module for type collection."""
        try:
            if module_name not in sys.modules:
                __import__(module_name)
            
            module = sys.modules[module_name]
            
            # Instrument all callable objects in the module
            for name, obj in inspect.getmembers(module):
                if callable(obj) and not inspect.isclass(obj):
                    qualified_name = f"{module_name}.{name}"
                    
                    # Skip if already wrapped
                    if qualified_name in self._original_functions:
                        continue
                    
                    # Store original function and wrap it
                    self._original_functions[qualified_name] = obj
                    setattr(module, name, self._wrap_function(module_name, name, obj))
            
            return True
        except Exception as e:
            traceback.print_exc()
            return False
    
    def instrument_function(self, module_name: str, function_name: str) -> bool:
        """Instrument a specific function for type collection."""
        try:
            if module_name not in sys.modules:
                __import__(module_name)
            
            module = sys.modules[module_name]
            func = getattr(module, function_name)
            
            if not callable(func) or inspect.isclass(func):
                return False
            
            qualified_name = f"{module_name}.{function_name}"
            
            # Skip if already wrapped
            if qualified_name in self._original_functions:
                return True
            
            # Store original function and wrap it
            self._original_functions[qualified_name] = func
            setattr(module, function_name, self._wrap_function(module_name, function_name, func))
            
            return True
        except Exception as e:
            traceback.print_exc()
            return False
    
    def restore_original(self, module_name: Optional[str] = None, 
                       function_name: Optional[str] = None) -> None:
        """Restore original functions from wrapped versions."""
        if module_name and function_name:
            # Restore specific function
            qualified_name = f"{module_name}.{function_name}"
            if qualified_name in self._original_functions:
                module = sys.modules.get(module_name)
                if module:
                    setattr(module, function_name, self._original_functions[qualified_name])
                    del self._original_functions[qualified_name]
        elif module_name:
            # Restore all functions in module
            keys_to_remove = []
            for qualified_name, original_func in self._original_functions.items():
                if qualified_name.startswith(f"{module_name}."):
                    mod_name, func_name = qualified_name.rsplit(".", 1)
                    module = sys.modules.get(mod_name)
                    if module:
                        setattr(module, func_name, original_func)
                    keys_to_remove.append(qualified_name)
            
            for key in keys_to_remove:
                del self._original_functions[key]
        else:
            # Restore all functions
            for qualified_name, original_func in self._original_functions.items():
                try:
                    mod_name, func_name = qualified_name.rsplit(".", 1)
                    module = sys.modules.get(mod_name)
                    if module:
                        setattr(module, func_name, original_func)
                except Exception:
                    continue
            
            self._original_functions.clear()
    
    def generate_stub_code(self, module_name: str) -> str:
        """Generate stub code for a module based on cached signatures."""
        signatures = self.cache.get_all_signatures(module_name)
        if not signatures:
            return f""""""Stub for module {module_name}"""

# No signatures available yet"""
        
        stub_lines = [f'"""Stub for module {module_name}"""', ""]
        
        for sig in signatures:
            # Generate parameter list
            param_list = []
            for name, type_str in sig.parameters.items():
                param_list.append(f"{name}: {type_str}")
            
            # Generate function definition
            params_str = ", ".join(param_list)
            stub_lines.append(f"def {sig.name}({params_str}) -> {sig.return_type}:")
            
            # Add docstring if available
            if sig.docstring:
                stub_lines.append(f"    \"\"\"{sig.docstring}\"\"\"")
            
            stub_lines.append("    ...")
            stub_lines.append("")
        
        return "\n".join(stub_lines)
    
    def save_stub(self, module_name: str, output_dir: str = ".") -> bool:
        """Save generated stub code to a file."""
        stub_code = self.generate_stub_code(module_name)
        
        # Create directory structure if needed
        os.makedirs(output_dir, exist_ok=True)
        
        # Generate stub file path
        stub_filename = f"{module_name.replace('.', '/')}_stub.py"
        stub_path = os.path.join(output_dir, stub_filename)
        
        try:
            with open(stub_path, "w") as f:
                f.write(stub_code)
            return True
        except Exception as e:
            traceback.print_exc()
            return False