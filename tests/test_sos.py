import pytest
from straw_hats.features.sos import SOSDetector, SOSContext

def test_sos_error_detection():
    detector = SOSDetector(stuck_threshold=3)
    
    # Same error 3 times should trigger SOS
    assert not detector.record_error("Connection timed out")
    assert not detector.record_error("Connection timed out")
    assert detector.record_error("Connection timed out")

def test_sos_tool_loop_detection():
    detector = SOSDetector(loop_threshold=5)
    
    # Same tool 5 times should trigger SOS
    for i in range(4):
        assert not detector.record_tool_call("ShellExecuteTool")
        
    assert detector.record_tool_call("ShellExecuteTool")

def test_sos_tool_no_loop():
    detector = SOSDetector(loop_threshold=5)
    
    # Alternate tools should not trigger SOS
    for i in range(3):
        assert not detector.record_tool_call("ShellExecuteTool")
        assert not detector.record_tool_call("FileReadTool")

def test_sos_format_message():
    detector = SOSDetector()
    context = SOSContext(
        mission="Build auth system",
        stuck_on="#047 - Implement /register endpoint",
        attempts=["Tried jwt library", "Tried PyJWT"],
        errors=["Missing required claim"],
        suggestion="Check JWT_SECRET"
    )
    
    msg = detector.format_sos_message(context)
    assert "🆘 SOS FROM THE SHIP" in msg
    assert "Mission: Build auth system" in msg
    assert "Tried jwt library" in msg
