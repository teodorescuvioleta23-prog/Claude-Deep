"""Tests for CourseSearchTool and ToolManager — isolates the search tool layer."""

import pytest
from unittest.mock import MagicMock
from vector_store import SearchResults
from search_tools import CourseSearchTool, ToolManager


class TestCourseSearchToolExecute:

    def test_execute_successful_search(self, course_search_tool, mock_vector_store):
        """Can the tool format results when VectorStore works?"""
        result = course_search_tool.execute(query="machine learning")

        mock_vector_store.search.assert_called_once_with(
            query="machine learning", course_name=None, lesson_number=None
        )
        assert "Machine learning is a subset" in result
        assert "[Intro to ML - Lesson 1]" in result

    def test_execute_search_with_error(
        self, course_search_tool, mock_vector_store, error_search_results
    ):
        """Are VectorStore errors surfaced (not swallowed)?"""
        mock_vector_store.search.return_value = error_search_results

        result = course_search_tool.execute(query="anything")
        assert result == "Search error: connection refused"

    def test_execute_search_empty_results(
        self, course_search_tool, mock_vector_store, empty_search_results
    ):
        """Empty results handled gracefully?"""
        mock_vector_store.search.return_value = empty_search_results

        result = course_search_tool.execute(query="nonexistent topic")
        assert "No relevant content found" in result

    def test_execute_empty_with_course_filter(
        self, course_search_tool, mock_vector_store, empty_search_results
    ):
        """Filter info included in empty-result messages?"""
        mock_vector_store.search.return_value = empty_search_results

        result = course_search_tool.execute(query="topic", course_name="Advanced AI")
        assert "in course 'Advanced AI'" in result

    def test_execute_empty_with_lesson_filter(
        self, course_search_tool, mock_vector_store, empty_search_results
    ):
        """Lesson filter in messages?"""
        mock_vector_store.search.return_value = empty_search_results

        result = course_search_tool.execute(query="topic", lesson_number=5)
        assert "in lesson 5" in result

    def test_execute_passes_filters_to_vector_store(
        self, course_search_tool, mock_vector_store
    ):
        """Filters passed through correctly?"""
        course_search_tool.execute(query="q", course_name="MCP", lesson_number=3)

        mock_vector_store.search.assert_called_once_with(
            query="q", course_name="MCP", lesson_number=3
        )

    def test_format_results_structure(self, course_search_tool, sample_search_results):
        """Output contains correct headers and content?"""
        result = course_search_tool._format_results(sample_search_results)

        assert "[Intro to ML - Lesson 1]" in result
        assert "[Intro to ML - Lesson 2]" in result
        assert "Machine learning is a subset" in result
        assert "Neural networks" in result

    def test_format_results_populates_sources(
        self, course_search_tool, sample_search_results
    ):
        """last_sources tracked for UI?"""
        course_search_tool._format_results(sample_search_results)

        assert len(course_search_tool.last_sources) == 2
        assert course_search_tool.last_sources[0]["text"] == "Intro to ML - Lesson 1"
        assert (
            course_search_tool.last_sources[0]["link"] == "https://example.com/lesson/1"
        )

    def test_vector_store_exception_propagates(self, mock_vector_store):
        """If VectorStore raises (bypassing its own catch), does it crash the tool?"""
        mock_vector_store.search.side_effect = RuntimeError("ChromaDB unavailable")
        tool = CourseSearchTool(mock_vector_store)

        with pytest.raises(RuntimeError, match="ChromaDB unavailable"):
            tool.execute(query="anything")


class TestToolManager:

    def test_tool_manager_execute_dispatches(
        self, tool_manager_with_search, mock_vector_store
    ):
        """ToolManager routing works?"""
        result = tool_manager_with_search.execute_tool(
            "search_course_content", query="test query"
        )
        mock_vector_store.search.assert_called_once()
        assert isinstance(result, str)

    def test_tool_manager_unknown_tool(self, tool_manager_with_search):
        """Unknown tool names handled gracefully?"""
        result = tool_manager_with_search.execute_tool("nonexistent_tool", query="x")
        assert "not found" in result.lower()

    def test_tool_manager_get_and_reset_sources(self, tool_manager_with_search):
        """Sources don't leak across queries?"""
        # Execute a search to populate sources
        tool_manager_with_search.execute_tool(
            "search_course_content", query="machine learning"
        )
        sources = tool_manager_with_search.get_last_sources()
        assert len(sources) > 0

        # Reset and verify
        tool_manager_with_search.reset_sources()
        assert tool_manager_with_search.get_last_sources() == []
