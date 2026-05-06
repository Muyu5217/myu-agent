from pathlib import Path

from myu.skills import SkillRegistry


def test_loads_skills_from_directory(tmp_path: Path) -> None:
    skill_dir = tmp_path / "skills"
    (skill_dir / "foo").mkdir(parents=True)
    (skill_dir / "foo" / "SKILL.md").write_text(
        "---\nname: foo\ndescription: do foo things\n---\n\nbody content here",
        encoding="utf-8",
    )

    reg = SkillRegistry([skill_dir])
    skills = reg.all()
    assert len(skills) == 1
    assert skills[0].name == "foo"
    assert skills[0].description == "do foo things"
    assert "body content" in skills[0].body


def test_missing_fields_skipped(tmp_path: Path) -> None:
    skill_dir = tmp_path / "skills"
    (skill_dir / "broken").mkdir(parents=True)
    (skill_dir / "broken" / "SKILL.md").write_text("no frontmatter here", encoding="utf-8")

    reg = SkillRegistry([skill_dir])
    assert reg.all() == []
