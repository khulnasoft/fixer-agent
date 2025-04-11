from typing import Any


def test(x: Any) -> Any:
    return x


y: Any = None
if y is not None:
    print(y.lower())
