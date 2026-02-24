from langchain_core.tools import tool
from skills.loader import skill_loader


@tool
def load_skill(skill_name: str) -> str:
    """
    Load a skill's full SOP manual.
    
    Args:
        skill_name: Name of the skill to load
    """
    return skill_loader.load_skill(skill_name)


@tool
def read_resource(skill_name: str, resource_path: str) -> str:
    """
    Read a reference document from a skill.
    
    Args:
        skill_name: Name of the skill
        resource_path: Relative path to the resource
    """
    return skill_loader.read_resource(skill_name, resource_path)


@tool
def run_script(skill_name: str, script_name: str, args: dict | None = None) -> dict:
    """
    Run a script from a skill (requires HITL confirmation).
    
    Args:
        skill_name: Name of the skill
        script_name: Script filename (e.g., "scripts/extract.py")
        args: Arguments to pass to the script
    """
    from tools.code_executors import execute_python
    
    from config import settings
    script_path = settings.skills_dir / skill_name / script_name
    
    if not script_path.exists():
        return {"error": f"Script '{script_name}' not found in skill '{skill_name}'"}
    
    script_content = script_path.read_text(encoding="utf-8")
    
    if args:
        arg_injection = "\n".join([f"{k} = {repr(v)}" for k, v in args.items()])
        script_content = arg_injection + "\n\n" + script_content
    
    return execute_python.invoke({"code": script_content, "file_path": str(script_path)})
