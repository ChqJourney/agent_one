from langchain_core.tools import tool
from datetime import datetime


@tool
def calculator(expression: str) -> str:
    """Safe mathematical calculation using AST parsing."""
    import ast
    import operator
    
    operators = {
        ast.Add: operator.add,
        ast.Sub: operator.sub,
        ast.Mult: operator.mul,
        ast.Div: operator.truediv,
        ast.Mod: operator.mod,
        ast.Pow: operator.pow,
    }
    
    def eval_expr(node):
        if isinstance(node, ast.Num):
            return node.n
        elif isinstance(node, ast.BinOp):
            left = eval_expr(node.left)
            right = eval_expr(node.right)
            return operators[type(node.op)](left, right)
        else:
            raise ValueError("Invalid expression")
    
    tree = ast.parse(expression, mode='eval')
    return str(eval_expr(tree.body))


@tool
def get_current_time() -> str:
    """Get current time."""
    return datetime.now().strftime("%H:%M:%S")


@tool
def get_current_date() -> str:
    """Get current date with weekday."""
    return datetime.now().strftime("%Y-%m-%d %A")
