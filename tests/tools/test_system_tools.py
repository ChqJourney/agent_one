from tools.system_tools import load_skill, read_resource, run_script


def test_load_skill_not_found():
    result = load_skill.invoke({"skill_name": "nonexistent"})
    assert "not found" in result


def test_read_resource_not_found():
    result = read_resource.invoke({
        "skill_name": "test",
        "resource_path": "missing.md"
    })
    assert "not found" in result
