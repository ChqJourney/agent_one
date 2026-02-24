from fastapi import APIRouter
from skills.loader import skill_loader

router = APIRouter(prefix="/api/skills", tags=["skills"])


@router.get("")
async def list_skills():
    """Get list of all available skills (metadata only)."""
    skills = skill_loader.scan_skills()
    return {"skills": skills}


@router.get("/{skill_name}")
async def get_skill(skill_name: str):
    """Get full skill details including SOP."""
    sop = skill_loader.load_skill(skill_name)
    return {"skill_name": skill_name, "sop": sop}


@router.post("/refresh-all")
async def refresh_skills():
    """Rescan all skills from directory."""
    skills = skill_loader.scan_skills()
    return {"skills": skills, "message": f"Loaded {len(skills)} skills"}
