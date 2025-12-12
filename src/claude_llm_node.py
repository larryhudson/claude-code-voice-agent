"""Claude Agent SDK wrapper for use as a LiveKit LLM node.

This module provides a ClaudeLLMSession class that wraps the Claude Agent SDK
for use in a LiveKit Agents voice pipeline. It maintains a persistent session
with Claude, enabling multi-turn conversations with full tool-calling capabilities.
"""

import logging
from collections.abc import AsyncIterable

from claude_agent_sdk import (
    AssistantMessage,
    ClaudeAgentOptions,
    ClaudeSDKClient,
    ResultMessage,
    SystemMessage,
    TextBlock,
    ToolResultBlock,
    ToolUseBlock,
)

logger = logging.getLogger("claude-llm-node")


class ClaudeLLMSession:
    """Manages a persistent Claude SDK session for voice interactions.

    This class wraps ClaudeSDKClient to provide:
    - Persistent conversation context across multiple exchanges
    - Streaming text responses for low-latency voice output
    - Interrupt support for when users cut off the agent
    - Access to Claude Code's full tool suite (Read, Write, Bash, etc.)
    """

    def __init__(
        self,
        cwd: str | None = None,
        system_prompt: str | dict | None = None,
        allowed_tools: list[str] | None = None,
        permission_mode: str = "bypassPermissions",
    ):
        """Initialize the Claude LLM session.

        Args:
            cwd: Working directory for file operations. Claude can read/write
                files relative to this directory.
            system_prompt: Custom system prompt. Can be a string or a dict with
                "type": "preset" for Claude Code presets.
            allowed_tools: List of allowed tool names. Defaults to common tools.
                Set to None or empty list to allow all tools.
            permission_mode: Permission handling mode:
                - "default": Prompts for each operation
                - "acceptEdits": Auto-accepts file changes
                - "bypassPermissions": No permission checks (for sandboxed envs)
        """
        if allowed_tools is None:
            allowed_tools = [
                "Read",
                "Write",
                "Edit",
                "Bash",
                "Glob",
                "Grep",
                "WebFetch",
                "WebSearch",
                "Task",
            ]

        if system_prompt is None:
            system_prompt = {
                "type": "preset",
                "preset": "claude_code",
                "append": """
You are a voice assistant. The user is speaking to you.
Keep responses concise and conversational - suitable for speech.
Avoid markdown formatting, bullet points, or code blocks in your spoken responses.
When you use tools, briefly explain what you're doing.
""",
            }

        self.options = ClaudeAgentOptions(
            system_prompt=system_prompt,
            allowed_tools=allowed_tools,
            permission_mode=permission_mode,
            cwd=cwd,
        )

        self._client: ClaudeSDKClient | None = None
        self._connected = False

    async def connect(self):
        """Initialize and connect the Claude SDK client."""
        if not self._connected:
            self._client = ClaudeSDKClient(options=self.options)
            await self._client.__aenter__()
            self._connected = True
            logger.info("Claude SDK client connected")

    async def disconnect(self):
        """Disconnect and cleanup the Claude SDK client."""
        if self._client and self._connected:
            await self._client.__aexit__(None, None, None)
            self._connected = False
            self._client = None
            logger.info("Claude SDK client disconnected")

    async def generate(self, prompt: str) -> AsyncIterable[str]:
        """Send a prompt to Claude and yield text chunks as they arrive.

        This method sends the user's message to Claude and streams back
        the text response. Tool usage is logged but not yielded as text.

        Args:
            prompt: The user's transcribed speech message

        Yields:
            Text chunks from Claude's response, suitable for TTS
        """
        logger.info(f">>> generate() called with prompt: {prompt[:100]}...")

        if not self._connected:
            logger.info(">>> Not connected, connecting now...")
            await self.connect()

        if self._client is None:
            raise RuntimeError("Claude SDK client not initialized")

        logger.info(">>> Calling _client.query()...")

        # Send the message
        await self._client.query(prompt)

        logger.info(">>> query() returned, now calling receive_response()...")

        # Stream the response
        message_count = 0
        async for message in self._client.receive_response():
            message_count += 1
            logger.info(
                f">>> Received message {message_count}: {type(message).__name__}"
            )

            if isinstance(message, AssistantMessage):
                logger.info(f"    AssistantMessage has {len(message.content)} blocks")
                for i, block in enumerate(message.content):
                    logger.info(f"    block[{i}]: {type(block).__name__}")
                    if isinstance(block, TextBlock):
                        if block.text:
                            logger.info(f"    TextBlock text: {block.text[:50]}...")
                            yield block.text
                        else:
                            logger.info("    TextBlock is empty")
                    elif isinstance(block, ToolUseBlock):
                        logger.info(f"    ToolUseBlock: {block.name}")
                        # Yield brief feedback when a tool is being used
                        # This keeps the TTS pipeline active during tool execution
                        tool_messages = {
                            "Read": "Reading file...",
                            "Write": "Writing file...",
                            "Edit": "Editing file...",
                            "Bash": "Running command...",
                            "Glob": "Searching files...",
                            "Grep": "Searching code...",
                            "WebFetch": "Fetching webpage...",
                            "WebSearch": "Searching web...",
                        }
                        tool_msg = tool_messages.get(block.name, "Working...")
                        logger.info(f"    Yielding tool feedback: {tool_msg}")
                        yield tool_msg
                    elif isinstance(block, ToolResultBlock):
                        logger.info("    ToolResultBlock received")

            elif isinstance(message, SystemMessage):
                logger.info(f"    SystemMessage subtype: {message.subtype}")

            elif isinstance(message, ResultMessage):
                duration = getattr(message, "duration_ms", None)
                cost = getattr(message, "cost_usd", None)
                logger.info(
                    ">>> Response complete"
                    + (f" in {duration}ms" if duration else "")
                    + (f", cost: ${cost:.4f}" if cost else "")
                )

        logger.info(f">>> generate() finished, received {message_count} messages")

    async def interrupt(self):
        """Interrupt the current Claude operation.

        Call this when the user starts speaking to stop Claude mid-response.
        """
        if self._client and self._connected:
            await self._client.interrupt()
            logger.info("Claude interrupted")

    async def __aenter__(self):
        """Async context manager entry."""
        await self.connect()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb):
        """Async context manager exit."""
        await self.disconnect()
