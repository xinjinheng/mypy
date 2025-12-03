"""Runtime type information collector.

This module provides functionality to collect runtime type information
from functions by instrumenting them and analyzing their execution.
"""

import sys
import inspect
import types
from typing import Dict, List, Any, Optional, Callable, Tuple
from dataclasses import dataclass, field


@dataclass
class TypeInfo:
    """Represents collected type information for a function."""
    module_name: str
    function_name: str
    call_count: int = 0
    param_types: Dict[str, List[type]] = field(default_factory=dict)
    return_types: List[type] = field(default_factory=list)
    exceptions: List[type] = field(default_factory=list)


class TypeCollector:
    """Collects runtime type information from functions."""
    
    def __init__(self):
        """Initialize the type collector."""
        self._type_info: Dict[str, TypeInfo] = {}
        self._original_functions: Dict[str, Callable] = {}
    
    def _get_function_key(self, module_name: str, function_name: str) -> str:
        """Generate a unique key for a function."""
        return f"{module_name}.{function_name}"
    
    def _wrap_function(self, module_name: str, function_name: str, func: Callable) -> Callable:
        """Wrap a function to collect type information during execution."""
        key = self._get_function_key(module_name, function_name)
        
        def wrapped(*args, **kwargs):
            """Wrapped function that collects type information."""
            # Get function signature
            sig = inspect.signature(func)
            bound_args = sig.bind(*args, **kwargs)
            bound_args.apply_defaults()
            
            # Collect parameter types
            param_types = {}
            for name, value in bound_args.arguments.items():
                param_types[name] = type(value)
            
            try:
                # Execute the original function
                result = func(*args, **kwargs)
                
                # Collect return type
                return_type = type(result)
                
                # Update type information
                if key not in self._type_info:
                    self._type_info[key] = TypeInfo(module_name, function_name)
                
                info = self._type_info[key]
                info.call_count += 1
                
                # Update parameter types
                for name, param_type in param_types.items():
                    if name not in info.param_types:
                        info.param_types[name] = []
                    if param_type not in info.param_types[name]:
                        info.param_types[name].append(param_type)
                
                # Update return types
                if return_type not in info.return_types:
                    info.return_types.append(return_type)
                
                return result
            except Exception as e:
                # Collect exception type
                exception_type = type(e)
                
                # Update type information
                if key not in self._type_info:
                    self._type_info[key] = TypeInfo(module_name, function_name)
                
                info = self._type_info[key]
                info.call_count += 1
                
                # Update parameter types
                for name, param_type in param_types.items():
                    if name not in info.param_types:
                        info.param_types[name] = []
                    if param_type not in info.param_types[name]:
                        info.param_types[name].append(param_type)
                
                # Update exceptions
                if exception_type not in info.exceptions:
                    info.exceptions.append(exception_type)
                
                raise
        
        # Preserve function metadata
        wrapped.__name__ = func.__name__
        wrapped.__doc__ = func.__doc__
        wrapped.__module__ = func.__module__
        
        return wrapped
    
    def instrument_function(self, module_name: str, function_name: str) -> bool:
        """Instrument a function to collect type information.
        
        Args:
            module_name: Name of the module containing the function
            function_name: Name of the function to instrument
            
        Returns:
            True if the function was successfully instrumented, False otherwise
        """
        try:
            # Import the module
            module = sys.modules.get(module_name)
            if module is None:
                module = __import__(module_name, fromlist=[function_name])
            
            # Get the function
            func = getattr(module, function_name)
            
            # Check if it's a function and not already instrumented
            if not inspect.isfunction(func) or hasattr(func, "__wrapped__"):
                return False
            
            # Store original function
            key = self._get_function_key(module_name, function_name)
            self._original_functions[key] = func
            
            # Replace with wrapped function
            wrapped_func = self._wrap_function(module_name, function_name, func)
            setattr(module, function_name, wrapped_func)
            
            return True
        except (ImportError, AttributeError, TypeError):
            return False
    
    def instrument_module(self, module_name: str, exclude: Optional[List[str]] = None) -> Tuple[int, int]:
        """Instrument all functions in a module to collect type information.
        
        Args:
            module_name: Name of the module to instrument
            exclude: List of function names to exclude from instrumentation
            
        Returns:
            Tuple containing (number of functions found, number of functions instrumented)
        """
        try:
            # Import the module
            module = sys.modules.get(module_name)
            if module is None:
                module = __import__(module_name, fromlist=["*"])
            
            exclude = exclude or []
            function_count = 0
            instrumented_count = 0
            
            # Iterate through all attributes in the module
            for attr_name in dir(module):
                if attr_name.startswith("_") or attr_name in exclude:
                    continue
                
                attr = getattr(module, attr_name)
                
                # Check if it's a function defined in this module
                if inspect.isfunction(attr) and attr.__module__ == module_name:
                    function_count += 1
                    if self.instrument_function(module_name, attr_name):
                        instrumented_count += 1
            
            return (function_count, instrumented_count)
        except (ImportError, TypeError):
            return (0, 0)
    
    def uninstrument_function(self, module_name: str, function_name: str) -> bool:
        """Uninstrument a previously instrumented function.
        
        Args:
            module_name: Name of the module containing the function
            function_name: Name of the function to uninstrument
            
        Returns:
            True if the function was successfully uninstrumented, False otherwise
        """
        key = self._get_function_key(module_name, function_name)
        
        if key not in self._original_functions:
            return False
        
        try:
            # Get the module
            module = sys.modules[module_name]
            
            # Restore original function
            original_func = self._original_functions[key]
            setattr(module, function_name, original_func)
            
            # Remove from original functions dict
            del self._original_functions[key]
            
            return True
        except (KeyError, AttributeError):
            return False
    
    def uninstrument_module(self, module_name: str) -> int:
        """Uninstrument all previously instrumented functions in a module.
        
        Args:
            module_name: Name of the module to uninstrument
            
        Returns:
            Number of functions successfully uninstrumented
        """
        uninstrumented_count = 0
        
        # Find all instrumented functions in the module
        keys_to_remove = []
        for key, func in self._original_functions.items():
            if key.startswith(f"{module_name}."):
                module, func_name = key.rsplit(".", 1)
                if self.uninstrument_function(module, func_name):
                    uninstrumented_count += 1
                keys_to_remove.append(key)
        
        # Remove from original functions dict
        for key in keys_to_remove:
            del self._original_functions[key]
        
        return uninstrumented_count
    
    def get_type_info(self, module_name: str, function_name: str) -> Optional[TypeInfo]:
        """Get collected type information for a function.
        
        Args:
            module_name: Name of the module containing the function
            function_name: Name of the function
            
        Returns:
            TypeInfo object if available, None otherwise
        """
        key = self._get_function_key(module_name, function_name)
        return self._type_info.get(key)
    
    def get_all_type_info(self) -> List[TypeInfo]:
        """Get all collected type information.
        
        Returns:
            List of TypeInfo objects
        """
        return list(self._type_info.values())
    
    def clear_type_info(self, module_name: Optional[str] = None) -> int:
        """Clear collected type information.
        
        Args:
            module_name: If specified, only clear information for this module
            
        Returns:
            Number of type information entries cleared
        """
        if module_name is None:
            count = len(self._type_info)
            self._type_info.clear()
            return count
        
        count = 0
        keys_to_remove = []
        for key in self._type_info:
            if key.startswith(f"{module_name}."):
                keys_to_remove.append(key)
                count += 1
        
        for key in keys_to_remove:
            del self._type_info[key]
        
        return count
    
    def generate_signature(self, module_name: str, function_name: str) -> Optional[Dict[str, Any]]:
        """Generate a function signature from collected type information.
        
        Args:
            module_name: Name of the module containing the function
            function_name: Name of the function
            
        Returns:
            Dictionary representing the function signature if available, None otherwise
        """
        type_info = self.get_type_info(module_name, function_name)
        if not type_info:
            return None
        
        # Determine most common parameter types
        param_types = {}
        for name, types_list in type_info.param_types.items():
            if not types_list:
                param_types[name] = "Any"
                continue
            
            # Count type occurrences
            type_counts = {}
            for t in types_list:
                type_counts[t] = type_counts.get(t, 0) + 1
            
            # Get most common type
            most_common = max(type_counts.items(), key=lambda x: x[1])[0]
            param_types[name] = self._type_to_str(most_common)
        
        # Determine most common return type
        if not type_info.return_types:
            return_type = "Any"
        else:
            # Count type occurrences
            return_type_counts = {}
            for t in type_info.return_types:
                return_type_counts[t] = return_type_counts.get(t, 0) + 1
            
            # Get most common type
            most_common_return = max(return_type_counts.items(), key=lambda x: x[1])[0]
            return_type = self._type_to_str(most_common_return)
        
        return {
            "module_name": module_name,
            "function_name": function_name,
            "parameters": param_types,
            "return_type": return_type,
            "call_count": type_info.call_count,
            "param_type_variations": {name: [self._type_to_str(t) for t in types] 
                                      for name, types in type_info.param_types.items()},
            "return_type_variations": [self._type_to_str(t) for t in type_info.return_types],
            "exceptions": [self._type_to_str(t) for t in type_info.exceptions]
        }
    
    def _type_to_str(self, type_obj: type) -> str:
        """Convert a type object to a string representation.
        
        Args:
            type_obj: The type object to convert
            
        Returns:
            String representation of the type
        """
        # Handle built-in types
        if hasattr(type_obj, "__name__"):
            return type_obj.__name__
        
        # Handle generic types
        if hasattr(type_obj, "__origin__"):
            origin = type_obj.__origin__
            args = type_obj.__args__
            
            if origin is list:
                return f"List[{self._type_to_str(args[0])}]"
            elif origin is dict:
                return f"Dict[{self._type_to_str(args[0])}, {self._type_to_str(args[1])}]"
            elif origin is tuple:
                return f"Tuple[{', '.join(self._type_to_str(arg) for arg in args)}]"
            elif origin is set:
                return f"Set[{self._type_to_str(args[0])}]"
            elif origin is types.UnionType:
                return f"Union[{', '.join(self._type_to_str(arg) for arg in args)}]"
        
        # Fallback to string representation
        return str(type_obj)
    
    def __del__(self):
        """Uninstrument all functions when the collector is destroyed."""
        # Uninstrument all functions
        for key in list(self._original_functions.keys()):
            module, func_name = key.rsplit(".", 1)
            self.uninstrument_function(module, func_name)