from pathlib import Path

from myu.memory import MemoryStore


def test_session_and_messages(tmp_path: Path) -> None:
    store = MemoryStore(tmp_path / "state.db")
    sid = store.new_session(title="hello", model="gpt-4o-mini")
    assert store.session_exists(sid)

    store.append_message(sid, "user", "hi")
    store.append_message(sid, "assistant", "hello back", tool_calls=[
        {"id": "c1", "type": "function", "function": {"name": "terminal", "arguments": "{}"}}
    ])
    store.append_message(sid, "tool", "result", tool_call_id="c1", name="terminal")

    msgs = store.load_session(sid)
    assert [m["role"] for m in msgs] == ["user", "assistant", "tool"]
    assert msgs[1]["tool_calls"][0]["function"]["name"] == "terminal"
    assert msgs[2]["tool_call_id"] == "c1"


def test_memories_add_search_recent(tmp_path: Path) -> None:
    store = MemoryStore(tmp_path / "state.db")
    mid = store.add_memory("user prefers pytest", tags=["prefs", "testing"])
    assert mid > 0
    store.add_memory("project uses Python 3.11", tags=["project"])

    hits = store.search_memories("pytest")
    assert len(hits) == 1
    assert "pytest" in hits[0].content
    assert "testing" in hits[0].tags

    recent = store.recent_memories(limit=5)
    assert len(recent) == 2


def test_list_sessions(tmp_path: Path) -> None:
    store = MemoryStore(tmp_path / "state.db")
    a = store.new_session(title="a")
    b = store.new_session(title="b")
    store.append_message(b, "user", "hi")
    sessions = store.list_sessions()
    assert {s.id for s in sessions} == {a, b}
