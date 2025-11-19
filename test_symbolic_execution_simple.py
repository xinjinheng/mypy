# Test file for symbolic execution
def func(x):
    if isinstance(x, int):
        return x + 1
    else:
        return str(x)