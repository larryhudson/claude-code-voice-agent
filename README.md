<a href="https://livekit.io/">
  <img src="./.github/assets/livekit-mark.png" alt="LiveKit logo" width="100" height="100">
</a>

# Voice AI Agent with Claude Agent SDK

A voice AI agent that combines [LiveKit Agents](https://github.com/livekit/agents) for voice I/O with the [Claude Agent SDK](https://platform.claude.com/docs/en/agent-sdk/python) for agentic capabilities.

## What is this?

This project creates a voice assistant you can talk to that has access to Claude's full agentic capabilities:
- **File operations**: Read, write, and edit files
- **Shell commands**: Run bash commands
- **File search**: Search for files and content with Glob and Grep
- **Web access**: Fetch web pages and search the internet
- **Subagent delegation**: Spawn specialized agents for complex tasks

The agent uses LiveKit for voice I/O (speech-to-text, text-to-speech, VAD) and routes all LLM inference through the Claude Agent SDK, giving you a fully capable coding assistant you can talk to naturally.

## Why?

Traditional voice agents are limited to predefined tools. This project combines the natural conversation flow of voice AI with Claude's unrestricted agentic capabilities by:

1. **Using a custom `llm_node`** - Instead of calling a standard LLM API, we route all inference through the Claude Agent SDK
2. **Persistent session** - Uses `ClaudeSDKClient` to maintain conversation context across turns
3. **Tool execution in-stream** - Claude can use any tool mid-response, with results seamlessly incorporated
4. **Interruption handling** - User can cut off the agent at any time, stopping Claude's execution

This architecture means you can say "read the config file, update the API endpoint, and restart the service" and the agent will do it - all through natural voice commands.

## Features

- **Voice AI pipeline** with [AssemblyAI STT](https://docs.livekit.io/agents/models/stt/assemblyai), [Cartesia TTS](https://docs.livekit.io/agents/models/tts/cartesia)
- **LiveKit Turn Detector** for contextually-aware speaker detection with multilingual support
- **Background voice cancellation** for clear audio even in noisy environments
- **Docker ready** with `/workspace` volume mounting for file operations
- **Test suite** based on LiveKit Agents [testing framework](https://docs.livekit.io/agents/build/testing/)

Compatible with any [web/mobile frontend](https://docs.livekit.io/agents/start/frontend/) or [SIP telephony](https://docs.livekit.io/agents/start/telephony/).

## Coding agents and MCP

This project is designed to work with coding agents like [Cursor](https://www.cursor.com/) and [Claude Code](https://www.anthropic.com/claude-code). 

To get the most out of these tools, install the [LiveKit Docs MCP server](https://docs.livekit.io/mcp).

For Cursor, use this link:

[![Install MCP Server](https://cursor.com/deeplink/mcp-install-light.svg)](https://cursor.com/en-US/install-mcp?name=livekit-docs&config=eyJ1cmwiOiJodHRwczovL2RvY3MubGl2ZWtpdC5pby9tY3AifQ%3D%3D)

For Claude Code, run this command:

```
claude mcp add --transport http livekit-docs https://docs.livekit.io/mcp
```

For Codex CLI, use this command to install the server:
```
codex mcp add --url https://docs.livekit.io/mcp livekit-docs
```

For Gemini CLI, use this command to install the server:
```
gemini mcp add --transport http livekit-docs https://docs.livekit.io/mcp
```

The project includes a complete [AGENTS.md](AGENTS.md) file for these assistants. You can modify this file  your needs. To learn more about this file, see [https://agents.md](https://agents.md).

## Setup

### Prerequisites

- Python 3.10 or higher
- [uv](https://docs.astral.sh/uv/) package manager
- A [LiveKit Cloud](https://cloud.livekit.io/) account
- [LiveKit CLI](https://docs.livekit.io/home/cli/cli-setup) (`lk`) - for managing credentials and tokens
- [Claude Code CLI](https://www.anthropic.com/claude-code) installed

### Installation

1. Clone the repository:
   ```bash
   git clone <your-repo-url>
   cd voice-agent-in-container
   ```

2. Install dependencies:
   ```bash
   uv sync
   ```

3. Set up your environment variables by copying `.env.example` to `.env.local`:
   ```bash
   cp .env.example .env.local
   ```

4. Get your LiveKit credentials:
   - Sign up at [LiveKit Cloud](https://cloud.livekit.io/)
   - Add your `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` to `.env.local`

   Alternatively, use the [LiveKit CLI](https://docs.livekit.io/home/cli/cli-setup):
   ```bash
   lk cloud auth
   lk app env -w -d .env.local
   ```

5. Get your Claude Agent SDK OAuth token:
   ```bash
   claude setup-token
   ```

   Copy the `OAUTH_TOKEN` value and add it to your `.env.local` file.

## Running the Agent

### Download Required Models

Before your first run, download the required models ([Silero VAD](https://docs.livekit.io/agents/build/turns/vad/) and [LiveKit turn detector](https://docs.livekit.io/agents/build/turns/turn-detector/)):

```bash
uv run python src/agent.py download-files
```

### Local Development with Docker Compose (Recommended)

The easiest way to run the agent locally is with Docker Compose:

```bash
docker compose up --build -d
```

This will:
- Build the Docker image
- Start the agent in the background
- Mount your workspace directory (default: `./workspace`)
- Auto-restart if the container crashes

To view logs:
```bash
docker compose logs -f voice-agent
```

To stop:
```bash
docker compose down
```

#### Configuring Your Workspace Directory

By default, the agent mounts `./workspace` as the directory where Claude can read/write files. To use a different directory:

1. Copy the override template:
   ```bash
   cp docker-compose.override.yml.example docker-compose.override.yml
   ```

2. Edit `docker-compose.override.yml` and update the path:
   ```yaml
   services:
     voice-agent:
       volumes:
         - /path/to/your/project:/workspace
   ```

The override file is gitignored, so your local paths won't be committed to the repository.

**Optional: Git Worktree Support**

If you're using [git worktrees](https://git-scm.com/docs/git-worktree) and want the agent to access git commands, add to your `docker-compose.override.yml`:

```yaml
services:
  voice-agent:
    environment:
      - GIT_WORKTREE_NAME=your-worktree-name
    volumes:
      - /path/to/your/worktree:/workspace
      - /path/to/your/main/repo/.git:/workspace/.git-main:ro
```

The included `docker-entrypoint.sh` will automatically configure git to work with the worktree.

#### Testing Your Agent

Once running, test your agent using a LiveKit meet link:

1. Generate a token with the LiveKit CLI:
   ```bash
   lk token create --room test-room --identity your-name --join
   ```

2. Visit LiveKit meet with your token:
   ```
   https://meet.livekit.io/custom?liveKitUrl=YOUR_LIVEKIT_URL&token=YOUR_TOKEN
   ```

3. Click "Connect" and start talking to your agent!

You can also test from iOS by visiting the meet link in Safari.

### Local Development (Without Docker)

Test your agent directly in the terminal:

```bash
uv run python src/agent.py console
```

Run the agent for use with a web frontend or telephony:

```bash
uv run python src/agent.py dev
```

### Production Deployment

For production deployment:

```bash
uv run python src/agent.py start
```

See the [LiveKit deployment guide](https://docs.livekit.io/agents/ops/deployment/) for cloud deployment options.

## How It Works

This agent uses a custom `llm_node` implementation that routes all LLM inference through the Claude Agent SDK instead of a standard LLM API:

1. **Voice Input**: User speaks → LiveKit handles voice activity detection (VAD) → AssemblyAI transcribes speech to text
2. **Claude Processing**: Text is sent to Claude Agent SDK, which can:
   - Use tools (file operations, bash commands, web search, etc.)
   - Generate responses
   - Spawn subagents for complex tasks
3. **Voice Output**: Claude's text response → Cartesia converts to speech → User hears the response

The key innovation is the `ClaudeAssistant.llm_node()` method (src/agent.py:69-122), which:
- Receives the chat context from LiveKit
- Extracts the user's message
- Streams it to the Claude Agent SDK
- Yields text chunks back to LiveKit for TTS
- Uses `FlushSentinel()` to force immediate TTS processing (preventing delays from tool execution)

This architecture gives you the natural conversation flow of a voice agent combined with the full agentic capabilities of Claude.

## Configuration

### Permission Modes

Configure how Claude handles file operations in `src/agent.py` when creating the `ClaudeLLMSession`:

| Mode | Behavior | Use Case |
|------|----------|----------|
| `"default"` | Prompts for each operation | Development/testing |
| `"acceptEdits"` | Auto-accepts file changes | Trusted environments |
| `"bypassPermissions"` | No permission checks | Docker/sandboxed (current default) |

**Current setting:** `bypassPermissions` - appropriate for the Docker container environment where the agent works in an isolated `/workspace` directory.

### Allowed Tools

By default, all Claude Agent SDK tools are available. You can customize this in `src/claude_llm_node.py`:

```python
ClaudeLLMSession(
    allowed_tools=["Read", "Write", "Edit", "Glob", "Grep"]  # No bash or web access
)
```

Available tools: `Read`, `Write`, `Edit`, `Bash`, `Glob`, `Grep`, `WebFetch`, `WebSearch`, `Task`

### System Prompt

The agent uses a voice-optimized system prompt. Customize it when creating `ClaudeLLMSession`:

```python
ClaudeLLMSession(
    system_prompt="You are a helpful assistant. Be concise."
)
```

## Known Limitations

- **Latency**: Initial response ~500ms-1s due to Claude SDK startup. Tool execution adds additional latency.
- **Long responses**: Claude may generate verbose responses. System prompt helps, but interruption is your friend.
- **Context limits**: Long conversations may hit context limits. Consider session resets for long-running agents.

## Frontend & Telephony

Get started quickly with our pre-built frontend starter apps, or add telephony support:

| Platform | Link | Description |
|----------|----------|-------------|
| **Web** | [`livekit-examples/agent-starter-react`](https://github.com/livekit-examples/agent-starter-react) | Web voice AI assistant with React & Next.js |
| **iOS/macOS** | [`livekit-examples/agent-starter-swift`](https://github.com/livekit-examples/agent-starter-swift) | Native iOS, macOS, and visionOS voice AI assistant |
| **Flutter** | [`livekit-examples/agent-starter-flutter`](https://github.com/livekit-examples/agent-starter-flutter) | Cross-platform voice AI assistant app |
| **React Native** | [`livekit-examples/voice-assistant-react-native`](https://github.com/livekit-examples/voice-assistant-react-native) | Native mobile app with React Native & Expo |
| **Android** | [`livekit-examples/agent-starter-android`](https://github.com/livekit-examples/agent-starter-android) | Native Android app with Kotlin & Jetpack Compose |
| **Web Embed** | [`livekit-examples/agent-starter-embed`](https://github.com/livekit-examples/agent-starter-embed) | Voice AI widget for any website |
| **Telephony** | [📚 Documentation](https://docs.livekit.io/agents/start/telephony/) | Add inbound or outbound calling to your agent |

For advanced customization, see the [complete frontend guide](https://docs.livekit.io/agents/start/frontend/).

## Tests and evals

This project includes a complete suite of evals, based on the LiveKit Agents [testing & evaluation framework](https://docs.livekit.io/agents/build/testing/). To run them, use `pytest`.

```console
uv run pytest
```

## Using this template repo for your own project

Once you've started your own project based on this repo, you should:

1. **Check in your `uv.lock`**: This file is currently untracked for the template, but you should commit it to your repository for reproducible builds and proper configuration management. (The same applies to `livekit.toml`, if you run your agents in LiveKit Cloud)

2. **Remove the git tracking test**: Delete the "Check files not tracked in git" step from `.github/workflows/tests.yml` since you'll now want this file to be tracked. These are just there for development purposes in the template repo itself.

3. **Add your own repository secrets**: You must [add secrets](https://docs.github.com/en/actions/how-tos/writing-workflows/choosing-what-your-workflow-does/using-secrets-in-github-actions) for `LIVEKIT_URL`, `LIVEKIT_API_KEY`, and `LIVEKIT_API_SECRET` so that the tests can run in CI.

## Deploying to production

This project is production-ready and includes a working `Dockerfile`. To deploy it to LiveKit Cloud or another environment, see the [deploying to production](https://docs.livekit.io/agents/ops/deployment/) guide.

## Self-hosted LiveKit

You can also self-host LiveKit instead of using LiveKit Cloud. See the [self-hosting](https://docs.livekit.io/home/self-hosting/) guide for more information. If you choose to self-host, you'll need to also use [model plugins](https://docs.livekit.io/agents/models/#plugins) instead of LiveKit Inference and will need to remove the [LiveKit Cloud noise cancellation](https://docs.livekit.io/home/cloud/noise-cancellation/) plugin.

## License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.
