import inspect
from typing import get_type_hints, Callable

def python_to_json_type(python_type):
    type_mapping = {
        str: "string",
        int: "integer", 
        float: "number",
        bool: "boolean",
        list: "array",
        dict: "object"
    }
    
    if hasattr(python_type, '__origin__'):
        if python_type.__origin__ is type(None):
            return "string"  # Default for Optional types
    
    return type_mapping.get(python_type, "string")

def get_param_description(func, param_name):
    docstring = func.__doc__ or ""
    
    lines = docstring.split('\n')
    for line in lines:
        if f"{param_name}:" in line:
            return line.split(f"{param_name}:")[1].strip()
    
    # Default description
    return f"The {param_name} parameter"

def create_tool(desc: str) -> Callable:
    def tool_decor(func: Callable) -> tuple[any, Callable]:
        """Decorator to create a tool specification from a function."""

        sig = inspect.signature(func)
        parameters = sig.parameters
        
        # Get type hints
        type_hints = get_type_hints(func)
        properties = {}
        required = []
        
        for param_name, param in parameters.items():
            if param_name == 'self':
                continue
                
            param_type = type_hints.get(param_name, str)
            json_type = python_to_json_type(param_type)
            param_desc = get_param_description(func, param_name)
            
            properties[param_name] = {
                "type": json_type,
                "description": param_desc
            }
            
            if param.default == inspect.Parameter.empty:
                required.append(param_name)
        
        tool_spec = {
            "type": "function",
            "function": {
                "name": func.__name__,
                "description": desc,
                "parameters": {
                    "type": "object",
                    "properties": properties,
                    "required": required,
                    "additionalProperties": False
                }
            }
        }

        func.specs = tool_spec

        return func

    return tool_decor