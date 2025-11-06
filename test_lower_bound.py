from typing import TypeVar, Generic

# Define a TypeVar with both upper and lower bounds
T = TypeVar('T', bound=(int, str), covariant=True)
U = TypeVar('U', bound=float, contravariant=True)

# Define a generic class
class Box(Generic[T]):
    def __init__(self, value: T):
        self.value = value

# Define a function that uses the TypeVar
def get_value(box: Box[T]) -> T:
    return box.value

# Test with int
int_box = Box(42)
int_value = get_value(int_box)
print(f"Int value: {int_value}")

# Test with str
str_box = Box("hello")
str_value = get_value(str_box)
print(f"Str value: {str_value}")

# Test with float (should fail)
float_box = Box(3.14)
float_value = get_value(float_box)
print(f"Float value: {float_value}")