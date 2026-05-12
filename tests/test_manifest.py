import pytest
from pathlib import Path
from straw_hats.core.agent import AgentRole
from straw_hats.features.manifest import CargoManifest, ManifestEntry
from straw_hats.tools.filesystem import FileWriteTool, FileEditTool
import pytest_asyncio

@pytest.fixture
def temp_project(tmp_path):
    # Setup mock project dir
    return tmp_path

@pytest.fixture
def manifest(temp_project):
    return CargoManifest(temp_project)

def test_manifest_record(manifest, temp_project):
    entry = ManifestEntry(
        file_path="src/main.py",
        agent=AgentRole.BOSUN,
        action="created",
        summary="Initial commit",
        reasoning="Starting project"
    )
    manifest.record(entry)
    
    # Check if file exists and has content
    manifest_file = temp_project / "MANIFEST.md"
    assert manifest_file.exists()
    content = manifest_file.read_text(encoding="utf-8")
    assert "## src/main.py" in content
    assert "Bosun" in content
    assert "Initial commit" in content
    
    # Test filtering
    assert len(manifest.get_file_history("src/main.py")) == 1
    assert len(manifest.get_agent_history(AgentRole.BOSUN)) == 1
    assert len(manifest.get_agent_history(AgentRole.ENGINEER)) == 0

@pytest.mark.asyncio
async def test_file_write_tool_manifest(manifest, temp_project):
    tool = FileWriteTool(
        project_root=temp_project,
        manifest=manifest,
        agent_role=AgentRole.BOSUN
    )
    
    result = await tool.execute(
        path="tests.py",
        content="print('test')",
        summary="Added tests",
        reasoning="To ensure quality"
    )
    
    assert result.success
    entries = manifest.get_file_history("tests.py")
    assert len(entries) == 1
    assert entries[0].agent == AgentRole.BOSUN
    assert entries[0].action == "created"
    assert entries[0].summary == "Added tests"

@pytest.mark.asyncio
async def test_file_edit_tool_manifest(manifest, temp_project):
    # Setup initial file
    test_file = temp_project / "tests.py"
    test_file.write_text("print('test')", encoding="utf-8")
    
    tool = FileEditTool(
        project_root=temp_project,
        manifest=manifest,
        agent_role=AgentRole.ENGINEER
    )
    
    result = await tool.execute(
        path="tests.py",
        old_text="test",
        new_text="hello",
        summary="Changed text",
        reasoning="Better message"
    )
    
    assert result.success
    entries = manifest.get_file_history("tests.py")
    assert len(entries) == 1
    assert entries[0].agent == AgentRole.ENGINEER
    assert entries[0].action == "modified"
    assert entries[0].summary == "Changed text"
