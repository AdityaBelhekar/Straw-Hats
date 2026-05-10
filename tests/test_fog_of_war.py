import pytest
from pathlib import Path
from straw_hats.features.fog_of_war import FogOfWarEngine
from straw_hats.core.agent import AgentConfig, AgentRole

class MockAgent:
    def __init__(self, role: AgentRole, scope: list[str]):
        self.role = role
        self.config = AgentConfig(role=role, model="test", context_scope=scope)
        self.display_name = f"Test {role.value}"

@pytest.fixture
def mock_project(tmp_path):
    # Create some backend files
    (tmp_path / "backend" / "api").mkdir(parents=True)
    (tmp_path / "backend" / "api" / "routes.py").write_text("def get_routes(): pass")
    (tmp_path / "migrations").mkdir(parents=True)
    (tmp_path / "migrations" / "001_init.sql").write_text("CREATE TABLE users;")
    
    # Create some frontend files
    (tmp_path / "frontend" / "src").mkdir(parents=True)
    (tmp_path / "frontend" / "src" / "App.tsx").write_text("export default function App() {}")
    (tmp_path / "frontend" / "src" / "styles.css").write_text("body { color: red; }")
    
    # Create general files
    (tmp_path / "README.md").write_text("# Project")
    return tmp_path

def test_bosun_scope(mock_project):
    agent = MockAgent(AgentRole.BOSUN, ["backend/**", "api/**", "migrations/**", "**/*.py"])
    engine = FogOfWarEngine()
    
    files = engine.get_context_for_agent(agent, mock_project)
    paths = {f.path.replace("\\", "/") for f in files}
    
    assert "backend/api/routes.py" in paths
    assert "migrations/001_init.sql" in paths
    assert "frontend/src/App.tsx" not in paths
    assert "frontend/src/styles.css" not in paths

def test_engineer_scope(mock_project):
    agent = MockAgent(AgentRole.ENGINEER, ["frontend/**", "**/*.tsx", "**/*.css"])
    engine = FogOfWarEngine()
    
    files = engine.get_context_for_agent(agent, mock_project)
    paths = {f.path.replace("\\", "/") for f in files}
    
    assert "frontend/src/App.tsx" in paths
    assert "frontend/src/styles.css" in paths
    assert "backend/api/routes.py" not in paths
    assert "migrations/001_init.sql" not in paths

def test_captain_scope(mock_project):
    agent = MockAgent(AgentRole.CAPTAIN, ["**"])
    engine = FogOfWarEngine()
    
    files = engine.get_context_for_agent(agent, mock_project)
    paths = {f.path.replace("\\", "/") for f in files}
    
    assert "backend/api/routes.py" in paths
    assert "frontend/src/App.tsx" in paths
    assert "README.md" in paths

def test_fog_disabled(mock_project):
    agent = MockAgent(AgentRole.ENGINEER, ["frontend/**"])
    engine = FogOfWarEngine(enabled=False)
    
    files = engine.get_context_for_agent(agent, mock_project)
    paths = {f.path.replace("\\", "/") for f in files}
    
    assert "backend/api/routes.py" in paths
    assert "frontend/src/App.tsx" in paths

def test_max_files_and_bytes(tmp_path):
    agent = MockAgent(AgentRole.CAPTAIN, ["**"])
    engine = FogOfWarEngine()
    
    # Create 60 small files
    for i in range(60):
        (tmp_path / f"file_{i}.txt").write_text("a" * 1000)
    
    # Create 1 huge file (500KB + 1 byte)
    (tmp_path / "huge.txt").write_text("a" * 500_001)

    files = engine.get_context_for_agent(agent, tmp_path)
    
    # Limit max files
    assert len(files) == 50
    total_size = sum(f.size for f in files)
    assert total_size <= 100_000
    
    # Clear directory for next test
    for f in tmp_path.iterdir():
        f.unlink()

    # Create 4 large files (40KB each)
    for i in range(4):
        (tmp_path / f"large_{i}.txt").write_text("a" * 40_000)

    files2 = engine.get_context_for_agent(agent, tmp_path)
    total_size2 = sum(f.size for f in files2)
    assert total_size2 <= 100_000
    # 2 files of 40KB is 80KB. 3 files would be 120KB. So it should only have 2 files.
    assert len(files2) == 2
    assert not any("huge.txt" in f.path for f in files2)
