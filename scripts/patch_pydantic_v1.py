"""Patch for Pydantic v1 compatibility with Python 3.12+

This patches the pydantic.v1.typing.evaluate_forwardref function to work with
Python 3.12's changed ForwardRef._evaluate() signature.
"""

import sys

def patch_pydantic_v1():
    """Apply the patch to pydantic.v1.typing module."""
    try:
        import pydantic.v1.typing as pydantic_typing
        from typing import ForwardRef, Any, cast

        # Store original function
        original_evaluate = pydantic_typing.evaluate_forwardref

        def patched_evaluate_forwardref(type_, globalns, localns):
            """Patched version that works with Python 3.12+"""
            if isinstance(type_, ForwardRef):
                # Python 3.12+ requires recursive_guard parameter
                if sys.version_info >= (3, 12):
                    try:
                        # Try new signature first (Python 3.12+)
                        return cast(Any, type_)._evaluate(globalns, localns, set(), recursive_guard=frozenset())
                    except TypeError:
                        # Fall back to old signature
                        return cast(Any, type_)._evaluate(globalns, localns, set())
                else:
                    # Python < 3.12 uses old signature
                    return cast(Any, type_)._evaluate(globalns, localns, set())
            return type_

        # Apply patch
        pydantic_typing.evaluate_forwardref = patched_evaluate_forwardref

        print("✓ Successfully patched pydantic.v1.typing for Python 3.12+ compatibility")
        return True

    except ImportError:
        print("! pydantic.v1 not found - patch not needed")
        return False
    except Exception as e:
        print(f"✗ Failed to patch pydantic.v1: {e}")
        return False


if __name__ == "__main__":
    patch_pydantic_v1()
