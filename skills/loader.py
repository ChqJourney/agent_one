from pathlib import Path
import yaml
from config import settings


class SkillLoader:
    """Load and manage Skills."""
    
    def __init__(self):
        self.skills_dir = settings.skills_dir
        self.skill_cache: dict[str, dict] = {}
    
    def scan_skills(self) -> list[dict]:
        """Scan skills directory and return list of skill metadata."""
        skills = []
        
        if not self.skills_dir.exists():
            self.skills_dir.mkdir(parents=True, exist_ok=True)
            return skills
        
        for skill_dir in self.skills_dir.iterdir():
            if not skill_dir.is_dir():
                continue
            
            skill_md = skill_dir / "SKILL.md"
            if not skill_md.exists():
                continue
            
            content = skill_md.read_text(encoding="utf-8")
            metadata = self._parse_frontmatter(content)
            
            if metadata:
                skills.append({
                    "name": metadata.get("name", skill_dir.name),
                    "description": metadata.get("description", ""),
                    "version": metadata.get("version", "1.0.0"),
                    "path": str(skill_dir)
                })
        
        self.skill_cache = {s["name"]: s for s in skills}
        return skills
    
    def load_skill(self, skill_name: str) -> str:
        """Load full SOP for a skill."""
        skill_path = self.skills_dir / skill_name / "SKILL.md"
        
        if not skill_path.exists():
            return f"Error: Skill '{skill_name}' not found"
        
        content = skill_path.read_text(encoding="utf-8")
        return content
    
    def read_resource(self, skill_name: str, resource_path: str) -> str:
        """Read a resource file from a skill."""
        resource_full_path = self.skills_dir / skill_name / resource_path
        
        if not resource_full_path.exists():
            return f"Error: Resource '{resource_path}' not found in skill '{skill_name}'"
        
        return resource_full_path.read_text(encoding="utf-8")
    
    def _parse_frontmatter(self, content: str) -> dict:
        """Parse YAML frontmatter from Markdown."""
        if not content.startswith("---"):
            return {}
        
        parts = content.split("---", 2)
        if len(parts) < 3:
            return {}
        
        try:
            return yaml.safe_load(parts[1])
        except yaml.YAMLError:
            return {}


skill_loader = SkillLoader()
