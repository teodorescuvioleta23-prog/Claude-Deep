"""Tests for RAGSystem.query() — isolates the orchestration layer."""

import pytest
from unittest.mock import patch, MagicMock, PropertyMock
from rag_system import RAGSystem


@pytest.fixture
def rag_components():
    """Create a RAGSystem with all internal components mocked."""
    with (
        patch("rag_system.DocumentProcessor"),
        patch("rag_system.VectorStore"),
        patch("rag_system.AIGenerator") as MockAI,
        patch("rag_system.SessionManager") as MockSession,
        patch("rag_system.ToolManager") as MockToolMgr,
        patch("rag_system.CourseSearchTool"),
    ):

        mock_config = MagicMock()
        mock_config.CHUNK_SIZE = 800
        mock_config.CHUNK_OVERLAP = 100
        mock_config.CHROMA_PATH = "/tmp/test"
        mock_config.EMBEDDING_MODEL = "all-MiniLM-L6-v2"
        mock_config.MAX_RESULTS = 5
        mock_config.ANTHROPIC_API_KEY = "fake-key"
        mock_config.ANTHROPIC_MODEL = "claude-sonnet-4-20250514"
        mock_config.MAX_HISTORY = 2

        rag = RAGSystem(mock_config)
        yield rag


class TestQueryOrchestration:

    def test_query_calls_generate_response_correctly(self, rag_components):
        """Right args passed to AI?"""
        rag = rag_components
        rag.ai_generator.generate_response.return_value = "The answer"
        rag.tool_manager.get_last_sources.return_value = []
        rag.tool_manager.get_tool_definitions.return_value = [
            {"name": "search_course_content"}
        ]

        response, sources = rag.query("What is ML?")

        rag.ai_generator.generate_response.assert_called_once()
        call_kwargs = rag.ai_generator.generate_response.call_args[1]
        assert "What is ML?" in call_kwargs["query"]
        assert call_kwargs["tools"] == [{"name": "search_course_content"}]
        assert call_kwargs["tool_manager"] is rag.tool_manager

    def test_query_returns_response_and_sources(self, rag_components):
        """Return value structure correct?"""
        rag = rag_components
        rag.ai_generator.generate_response.return_value = "Answer text"
        rag.tool_manager.get_last_sources.return_value = [
            {"text": "Course A - Lesson 1", "link": "https://example.com"}
        ]

        response, sources = rag.query("question")

        assert response == "Answer text"
        assert len(sources) == 1
        assert sources[0]["text"] == "Course A - Lesson 1"

    def test_query_resets_sources_after_retrieval(self, rag_components):
        """Sources reset between queries?"""
        rag = rag_components
        rag.ai_generator.generate_response.return_value = "answer"
        rag.tool_manager.get_last_sources.return_value = []

        rag.query("question")

        rag.tool_manager.reset_sources.assert_called_once()

    def test_query_with_session_retrieves_history(self, rag_components):
        """History context flows to AI?"""
        rag = rag_components
        rag.ai_generator.generate_response.return_value = "answer"
        rag.tool_manager.get_last_sources.return_value = []
        rag.session_manager.get_conversation_history.return_value = (
            "User: Hi\nAssistant: Hello"
        )

        rag.query("Follow-up question", session_id="session_1")

        rag.session_manager.get_conversation_history.assert_called_once_with(
            "session_1"
        )
        call_kwargs = rag.ai_generator.generate_response.call_args[1]
        assert call_kwargs["conversation_history"] == "User: Hi\nAssistant: Hello"

    def test_query_stores_exchange_in_session(self, rag_components):
        """Exchanges stored for future context?"""
        rag = rag_components
        rag.ai_generator.generate_response.return_value = "The answer"
        rag.tool_manager.get_last_sources.return_value = []

        rag.query("My question", session_id="session_1")

        rag.session_manager.add_exchange.assert_called_once()
        args = rag.session_manager.add_exchange.call_args[0]
        assert args[0] == "session_1"
        assert "My question" in args[1]
        assert args[2] == "The answer"

    def test_query_no_session_skips_history(self, rag_components):
        """No session → no history lookup or storage?"""
        rag = rag_components
        rag.ai_generator.generate_response.return_value = "answer"
        rag.tool_manager.get_last_sources.return_value = []

        rag.query("question")

        rag.session_manager.get_conversation_history.assert_not_called()
        rag.session_manager.add_exchange.assert_not_called()

    def test_error_from_ai_generator_propagates(self, rag_components):
        """No error swallowing in query()?"""
        rag = rag_components
        rag.ai_generator.generate_response.side_effect = Exception("API error")

        with pytest.raises(Exception, match="API error"):
            rag.query("question")


class TestFullFlowIntegration:

    def test_full_flow_integration(self, rag_components):
        """End-to-end: tool execution triggered and sources returned."""
        rag = rag_components

        # Simulate: AI calls tool → tool returns results → AI gives final answer
        rag.ai_generator.generate_response.return_value = "ML is a field of AI that..."
        rag.tool_manager.get_tool_definitions.return_value = [
            {
                "name": "search_course_content",
                "description": "Search",
                "input_schema": {},
            }
        ]
        rag.tool_manager.get_last_sources.return_value = [
            {"text": "Intro to ML - Lesson 1", "link": "https://example.com/1"},
            {"text": "Intro to ML - Lesson 2", "link": "https://example.com/2"},
        ]

        response, sources = rag.query("What is machine learning?", session_id="s1")

        assert "ML is a field of AI" in response
        assert len(sources) == 2
        assert sources[0]["link"] == "https://example.com/1"

        # Verify full wiring
        rag.ai_generator.generate_response.assert_called_once()
        rag.tool_manager.get_last_sources.assert_called_once()
        rag.tool_manager.reset_sources.assert_called_once()
        rag.session_manager.add_exchange.assert_called_once()
