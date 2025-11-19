import sys
sys.path.insert(0, '.')

print("Testing import...")

# Try importing the module in a try-except block
try:
    from mypy import symbolic_execution
    print("Successfully imported symbolic_execution!")
    
    # Try to use a class from the module
    from mypy.binder import ConditionalTypeBinder
    engine = symbolic_execution.SymbolicExecutionEngine(ConditionalTypeBinder())
    print("Successfully created SymbolicExecutionEngine instance!")
    
except Exception as e:
    print(f"Error: {type(e).__name__}: {e}")
    import traceback
    traceback.print_exc()