"""Tests for AIGenerator — isolates the AI/Claude API layer."""

import pytest
from unittest.mock import patch, MagicMock, call
from ai_generator import AIGenerator


@pytest.fixture
def ai_generator():
    with patch("ai_generator.anthropic.Anthropic") as MockClient:
        gen = AIGenerator(api_key="fake-key", model="claude-sonnet-4-20250514")
        yield gen, MockClient.return_value


class TestDirectTextResponse:

    def test_direct_text_response_no_tools(
        self, ai_generator, mock_anthropic_text_response
    ):
        """Basic Claude API interaction works?"""
        gen, mock_client = ai_generator
        mock_client.messages.create.return_value = mock_anthropic_text_response

        result = gen.generate_response(query="Hello")

        mock_client.messages.create.assert_called_once()
        assert result == "Here is the answer"

    def test_direct_text_response_with_tools_no_tool_use(
        self, ai_generator, mock_anthropic_text_response
    ):
        """Claude decides not to use tools — handled?"""
        gen, mock_client = ai_generator
        mock_client.messages.create.return_value = mock_anthropic_text_response

        tools = [
            {"name": "search_course_content", "description": "test", "input_schema": {}}
        ]
        result = gen.generate_response(query="What is 2+2?", tools=tools)

        assert result == "Here is the answer"
        # Verify tools were passed
        call_kwargs = mock_client.messages.create.call_args[1]
        assert "tools" in call_kwargs

    def test_conversation_history_included(
        self, ai_generator, mock_anthropic_text_response
    ):
        """History appended to system prompt?"""
        gen, mock_client = ai_generator
        mock_client.messages.create.return_value = mock_anthropic_text_response

        gen.generate_response(
            query="Follow-up", conversation_history="User: Hi\nAssistant: Hello"
        )

        call_kwargs = mock_client.messages.create.call_args[1]
        assert "Previous conversation:" in call_kwargs["system"]
        assert "User: Hi" in call_kwargs["system"]

    def test_conversation_history_none(
        self, ai_generator, mock_anthropic_text_response
    ):
        """No history → base prompt only?"""
        gen, mock_client = ai_generator
        mock_client.messages.create.return_value = mock_anthropic_text_response

        gen.generate_response(query="First question")

        call_kwargs = mock_client.messages.create.call_args[1]
        assert "Previous conversation:" not in call_kwargs["system"]


class TestToolExecution:

    def test_tool_use_triggers_execution(
        self,
        ai_generator,
        mock_anthropic_tool_use_response,
        mock_anthropic_text_response,
    ):
        """Two-turn tool pattern works end-to-end?"""
        gen, mock_client = ai_generator
        # First call returns tool_use, second returns text
        mock_client.messages.create.side_effect = [
            mock_anthropic_tool_use_response,
            mock_anthropic_text_response,
        ]

        mock_tool_manager = MagicMock()
        mock_tool_manager.execute_tool.return_value = "Search results here"

        tools = [
            {"name": "search_course_content", "description": "test", "input_schema": {}}
        ]
        result = gen.generate_response(
            query="What is ML?", tools=tools, tool_manager=mock_tool_manager
        )

        # Tool was executed
        mock_tool_manager.execute_tool.assert_called_once_with(
            "search_course_content", query="machine learning basics"
        )
        # Final response returned
        assert result == "Here is the answer"
        # Two API calls made
        assert mock_client.messages.create.call_count == 2

    def test_tool_results_format_correct(
        self,
        ai_generator,
        mock_anthropic_tool_use_response,
        mock_anthropic_text_response,
    ):
        """Tool results formatted correctly for Anthropic API?"""
        gen, mock_client = ai_generator
        mock_client.messages.create.side_effect = [
            mock_anthropic_tool_use_response,
            mock_anthropic_text_response,
        ]

        mock_tool_manager = MagicMock()
        mock_tool_manager.execute_tool.return_value = "result text"

        tools = [
            {"name": "search_course_content", "description": "test", "input_schema": {}}
        ]
        gen.generate_response(query="q", tools=tools, tool_manager=mock_tool_manager)

        # Inspect the second call's messages
        second_call_kwargs = mock_client.messages.create.call_args_list[1][1]
        messages = second_call_kwargs["messages"]

        # Should have: user message, assistant tool_use, user tool_result
        assert len(messages) == 3
        assert messages[0]["role"] == "user"
        assert messages[1]["role"] == "assistant"

        # Tool result message
        tool_result_msg = messages[2]
        assert tool_result_msg["role"] == "user"
        assert tool_result_msg["content"][0]["type"] == "tool_result"
        assert tool_result_msg["content"][0]["tool_use_id"] == "toolu_123"
        assert tool_result_msg["content"][0]["content"] == "result text"

    def test_second_call_has_no_tools(
        self,
        ai_generator,
        mock_anthropic_tool_use_response,
        mock_anthropic_text_response,
    ):
        """Follow-up call excludes tools?"""
        gen, mock_client = ai_generator
        mock_client.messages.create.side_effect = [
            mock_anthropic_tool_use_response,
            mock_anthropic_text_response,
        ]

        mock_tool_manager = MagicMock()
        mock_tool_manager.execute_tool.return_value = "results"

        tools = [
            {"name": "search_course_content", "description": "test", "input_schema": {}}
        ]
        gen.generate_response(query="q", tools=tools, tool_manager=mock_tool_manager)

        second_call_kwargs = mock_client.messages.create.call_args_list[1][1]
        assert "tools" not in second_call_kwargs


class TestErrorHandling:

    def test_api_error_propagates(self, ai_generator):
        """API errors bubble up (not swallowed)?"""
        gen, mock_client = ai_generator
        mock_client.messages.create.side_effect = Exception("API rate limit exceeded")

        with pytest.raises(Exception, match="API rate limit exceeded"):
            gen.generate_response(query="test")

    def test_tool_execution_error_propagates(
        self, ai_generator, mock_anthropic_tool_use_response
    ):
        """Tool crashes bubble up?"""
        gen, mock_client = ai_generator
        mock_client.messages.create.return_value = mock_anthropic_tool_use_response

        mock_tool_manager = MagicMock()
        mock_tool_manager.execute_tool.side_effect = RuntimeError("Tool crashed")

        tools = [
            {"name": "search_course_content", "description": "test", "input_schema": {}}
        ]
        with pytest.raises(RuntimeError, match="Tool crashed"):
            gen.generate_response(
                query="q", tools=tools, tool_manager=mock_tool_manager
            )
