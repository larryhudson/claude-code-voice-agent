"""Voice AI agent powered by Claude Code SDK.

This agent uses the Claude Agent SDK as a custom LLM node in the LiveKit
voice pipeline. Claude handles all tool calls (file operations, bash, web
search, etc.) while LiveKit manages voice I/O.
"""

import logging
from collections.abc import AsyncIterable
from pathlib import Path

from dotenv import load_dotenv
from livekit import rtc
from livekit.agents import (
    Agent,
    AgentServer,
    AgentSession,
    FlushSentinel,
    FunctionTool,
    JobContext,
    JobProcess,
    ModelSettings,
    cli,
    inference,
    llm,
    room_io,
)
from livekit.plugins import noise_cancellation, silero
from livekit.plugins.turn_detector.multilingual import MultilingualModel

from claude_llm_node import ClaudeLLMSession

logger = logging.getLogger("agent")

load_dotenv(".env.local")


class ClaudeAssistant(Agent):
    """Voice assistant powered by Claude Code SDK.

    This agent overrides the default llm_node to route all inference through
    the Claude Agent SDK, giving it access to Claude Code's full capabilities:
    - File operations (Read, Write, Edit)
    - Shell commands (Bash)
    - File search (Glob, Grep)
    - Web access (WebFetch, WebSearch)
    - Subagent delegation (Task)
    """

    def __init__(
        self,
        claude_session: ClaudeLLMSession,
        stt: inference.STT,
        llm: inference.LLM,
        tts: inference.TTS,
        vad,
        turn_detection,
    ) -> None:
        super().__init__(
            instructions="",  # Instructions are in Claude's system prompt
            stt=stt,
            llm=llm,  # Required to trigger llm_node calls
            tts=tts,
            vad=vad,
            turn_detection=turn_detection,
        )
        self.claude_session = claude_session

    async def llm_node(
        self,
        chat_ctx: llm.ChatContext,
        tools: list[FunctionTool],
        model_settings: ModelSettings,
    ) -> AsyncIterable[llm.ChatChunk | str | FlushSentinel]:
        """Custom LLM node using Claude SDK.

        This replaces the default LLM inference with Claude Agent SDK,
        routing user messages to Claude and streaming back text responses.

        Note: We yield chunks as they arrive with FlushSentinel to force
        immediate TTS processing. This prevents buffering when there are
        long delays between chunks (due to tool execution).
        """
        logger.info(">>> llm_node called")
        logger.info(f"    chat_ctx has {len(chat_ctx.items)} items")
        for i, item in enumerate(chat_ctx.items):
            # text_content can be a property or method depending on SDK version
            text = getattr(item, "text_content", None)
            if callable(text):
                text = text()
            logger.info(
                f"    item[{i}]: role={item.role}, text={text[:50] if text else 'None'}..."
            )

        # Extract the latest user message from the chat context
        user_message = self._get_latest_user_message(chat_ctx)

        if not user_message:
            logger.warning("No user message found in chat context")
            return

        logger.info(f">>> Extracted user message: {user_message[:100]}...")

        # Stream chunks from Claude as they arrive
        async def generate_response():
            chunk_count = 0
            async for text_chunk in self.claude_session.generate(user_message):
                chunk_count += 1
                logger.info(
                    f">>> Yielding chunk {chunk_count}: {text_chunk[:50] if text_chunk else 'empty'}..."
                )
                # Add space before chunk (except first) to separate from previous text
                if chunk_count > 1:
                    yield " "
                yield text_chunk
                # Flush immediately to TTS - this forces the chunk to be spoken
                # before the next chunk arrives (which may be delayed by tool execution)
                logger.info(f">>> Flushing chunk {chunk_count} to TTS")
                yield FlushSentinel()
            logger.info(f">>> llm_node finished, yielded {chunk_count} chunks")

        return generate_response()

    def _get_latest_user_message(self, chat_ctx: llm.ChatContext) -> str | None:
        """Extract the most recent user message from chat context."""
        for item in reversed(chat_ctx.items):
            if item.role == "user":
                # text_content can be a property or method depending on SDK version
                content = getattr(item, "text_content", None)
                if callable(content):
                    content = content()
                if content:
                    return content
        return None

    async def on_user_turn_completed(
        self, turn_ctx: llm.ChatContext, new_message: llm.ChatMessage
    ) -> None:
        """Called when user turn is complete, before LLM responds."""
        logger.info(">>> on_user_turn_completed called!")
        logger.info(f"    turn_ctx has {len(turn_ctx.items)} items")
        # text_content can be a property or method depending on SDK version
        text = getattr(new_message, "text_content", None)
        if callable(text):
            text = text()
        logger.info(f"    new_message: {text[:100] if text else 'None'}...")

    async def on_enter(self):
        """Greet the user when agent becomes active."""
        # Use say() instead of generate_reply() since we don't have an LLM configured
        # (we use a custom llm_node instead)
        self.session.say(
            "Hi there! I'm a voice assistant that can help with coding tasks, reading files, running commands, and searching the web. What would you like to do?"
        )


server = AgentServer()


def prewarm(proc: JobProcess):
    """Prewarm VAD model for faster startup."""
    proc.userdata["vad"] = silero.VAD.load()


server.setup_fnc = prewarm


@server.rtc_session()
async def my_agent(ctx: JobContext):
    """Main agent entry point."""
    ctx.log_context_fields = {"room": ctx.room.name}

    # Configure working directory for Claude
    # In Docker, use /workspace (mounted volume). Locally, use cwd.
    workspace_path = Path("/workspace")
    if workspace_path.exists() and workspace_path.is_dir():
        working_dir = workspace_path
    else:
        working_dir = Path.cwd()
    logger.info(f"Claude working directory: {working_dir}")

    # Create Claude session with bypassPermissions for sandboxed Docker env
    claude_session = ClaudeLLMSession(
        cwd=str(working_dir),
        permission_mode="bypassPermissions",
    )

    # Connect Claude session
    await claude_session.connect()

    # Configure voice pipeline components
    # STT, LLM, TTS, VAD, and turn detection are set on the Agent (not Session)
    stt = inference.STT(model="assemblyai/universal-streaming", language="en")
    llm_placeholder = inference.LLM(model="anthropic/claude-sonnet-4-20250514")
    tts = inference.TTS(
        model="cartesia/sonic-3", voice="9626c31c-bec5-4cca-baa8-f8ba9e84c8bc"
    )
    turn_detection = MultilingualModel()
    vad = ctx.proc.userdata["vad"]

    # Create agent with all pipeline components
    agent = ClaudeAssistant(
        claude_session=claude_session,
        stt=stt,
        llm=llm_placeholder,  # Required to trigger llm_node - our override bypasses it
        tts=tts,
        vad=vad,
        turn_detection=turn_detection,
    )

    # Set up voice session
    session = AgentSession(
        # Disable preemptive generation since Claude may use tools
        preemptive_generation=False,
    )

    # Track background tasks to prevent garbage collection
    background_tasks: set = set()

    # Add event logging for debugging
    @session.on("user_started_speaking")
    def on_user_speaking():
        import asyncio

        logger.info(">>> EVENT: user_started_speaking")
        task = asyncio.create_task(claude_session.interrupt())
        background_tasks.add(task)
        task.add_done_callback(background_tasks.discard)

    @session.on("user_stopped_speaking")
    def on_user_stopped_speaking():
        logger.info(">>> EVENT: user_stopped_speaking")

    @session.on("agent_started_speaking")
    def on_agent_started_speaking():
        logger.info(">>> EVENT: agent_started_speaking")

    @session.on("agent_stopped_speaking")
    def on_agent_stopped_speaking():
        logger.info(">>> EVENT: agent_stopped_speaking")

    @session.on("user_input_transcribed")
    def on_transcribed(transcript):
        logger.info(f">>> EVENT: user_input_transcribed: {transcript}")

    # Cleanup on disconnect
    @ctx.room.on("disconnected")
    def on_disconnect():
        import asyncio

        logger.info(">>> EVENT: room disconnected")
        task = asyncio.create_task(claude_session.disconnect())
        background_tasks.add(task)
        task.add_done_callback(background_tasks.discard)

    # Start the session
    await session.start(
        agent=agent,
        room=ctx.room,
        room_options=room_io.RoomOptions(
            audio_input=room_io.AudioInputOptions(
                noise_cancellation=lambda params: noise_cancellation.BVCTelephony()
                if params.participant.kind == rtc.ParticipantKind.PARTICIPANT_KIND_SIP
                else noise_cancellation.BVC(),
            ),
        ),
    )

    # Join the room
    await ctx.connect()


if __name__ == "__main__":
    cli.run_app(server)
