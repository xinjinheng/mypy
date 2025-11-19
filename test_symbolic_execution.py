def test_symbolic_execution(x: int | str, y: bool):
    if y:
        # In this branch, x should still be int | str
        result = x
    else:
        # In this branch, if x is int, then result is int
        # if x is str, then result is str
        result = x
    return result

def test_loop_execution(n: int):
    result = []
    for i in range(n):
        result.append(i)
    return result
