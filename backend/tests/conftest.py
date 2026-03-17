import pytest
from unittest.mock import MagicMock, patch
from dataclasses import dataclass
from vector_store import SearchResults
from search_tools import CourseSearchTool, ToolManager
from rag_system import RAGSystem


@dataclass
class MockConfig:
    ANTHROPIC_API_KEY: str = "fake-api-key-for-testing"
    ANTHROPIC_MODEL: str = "claude-sonnet-4-20250514"
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"
    CHUNK_SIZE: int = 800
    CHUNK_OVERLAP: int = 100
    MAX_RESULTS: int = 5
    MAX_HISTORY: int = 2
    CHROMA_PATH: str = "/tmp/test_chroma_db"


@pytest.fixture
def mock_config():
    return MockConfig()


@pytest.fixture
def sample_search_results():
    return SearchResults(
        documents=[
            "Machine learning is a subset of artificial intelligence.",
            "Neural networks are inspired by biological neurons.",
        ],
        metadata=[
            {"course_title": "Intro to ML", "lesson_number": 1, "chunk_index": 0},
            {"course_title": "Intro to ML", "lesson_number": 2, "chunk_index": 3},
        ],
        distances=[0.25, 0.42],
    )


@pytest.fixture
def empty_search_results():
    return SearchResults(documents=[], metadata=[], distances=[])


@pytest.fixture
def error_search_results():
    return SearchResults.empty("Search error: connection refused")


@pytest.fixture
def mock_vector_store(sample_search_results):
    store = MagicMock(spec=["search", "get_lesson_link"])
    store.search.return_value = sample_search_results
    store.get_lesson_link.return_value = "https://example.com/lesson/1"
    return store


@pytest.fixture
def mock_anthropic_text_response():
    """Mock response where Claude returns text directly (no tool use)."""
    text_block = MagicMock()
    text_block.type = "text"
    text_block.text = "Here is the answer"

    response = MagicMock()
    response.stop_reason = "end_turn"
    response.content = [text_block]
    return response


@pytest.fixture
def mock_anthropic_tool_use_response():
    """Mock response where Claude wants to call a tool."""
    tool_block = MagicMock()
    tool_block.type = "tool_use"
    tool_block.name = "search_course_content"
    tool_block.id = "toolu_123"
    tool_block.input = {"query": "machine learning basics"}

    response = MagicMock()
    response.stop_reason = "tool_use"
    response.content = [tool_block]
    return response


@pytest.fixture
def course_search_tool(mock_vector_store):
    return CourseSearchTool(mock_vector_store)


@pytest.fixture
def tool_manager_with_search(course_search_tool):
    tm = ToolManager()
    tm.register_tool(course_search_tool)
    return tm


# ---------------------------------------------------------------------------
# Shared RAG system fixture (all internals mocked)
# ---------------------------------------------------------------------------

@pytest.fixture
def mock_rag_system():
    """RAGSystem with every internal component mocked out."""
    with patch("rag_system.DocumentProcessor"), \
         patch("rag_system.VectorStore"), \
         patch("rag_system.AIGenerator"), \
         patch("rag_system.SessionManager"), \
         patch("rag_system.ToolManager"), \
         patch("rag_system.CourseSearchTool"):

        cfg = MockConfig()
        rag = RAGSystem(cfg)
        # Sensible defaults — tests can override
        rag.ai_generator.generate_response.return_value = "default answer"
        rag.tool_manager.get_last_sources.return_value = []
        rag.tool_manager.get_tool_definitions.return_value = []
        yield rag
