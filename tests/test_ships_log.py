import pytest
import os
from pathlib import Path
from straw_hats.core.agent import AgentRole
from straw_hats.features.ships_log import ShipsLog, LogEntry

def test_ships_log_append(tmp_path: Path):
    log_file = tmp_path / "SHIP_LOG.md"
    s_log = ShipsLog(log_path=log_file)
    
    entry = LogEntry(
        event_type="architecture_decision",
        agent=AgentRole.NAVIGATOR,
        title="Use PostgreSQL",
        content="PostgreSQL is better for relational data."
    )
    
    s_log.append(entry)
    
    entries = s_log.get_entries()
    assert len(entries) == 1
    assert entries[0].title == "Use PostgreSQL"
    assert entries[0].agent == AgentRole.NAVIGATOR
    
    assert log_file.exists()
    content = log_file.read_text(encoding="utf-8")
    assert "Use PostgreSQL" in content
    assert "Navigator" in content
    assert "PostgreSQL is better for relational data." in content

def test_ships_log_get_entries_filtering(tmp_path: Path):
    log_file = tmp_path / "SHIP_LOG.md"
    s_log = ShipsLog(log_path=log_file)
    
    entry1 = LogEntry(
        event_type="architecture_decision",
        agent=AgentRole.NAVIGATOR,
        title="PostgreSQL",
        content="SQL"
    )
    entry2 = LogEntry(
        event_type="bounty_completed",
        agent=AgentRole.BOSUN,
        title="API Done",
        content="Finished API"
    )
    s_log.append(entry1)
    s_log.append(entry2)
    
    bosun_entries = s_log.get_entries(agent=AgentRole.BOSUN)
    assert len(bosun_entries) == 1
    assert bosun_entries[0].title == "API Done"
