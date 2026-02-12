# Intelligent Memory System

This skill manages long-term memory, semantic search, and autonomous evolution for the agent.

## Components

- **Memory Distillation**: Extracts key signals from daily logs into `MEMORY.md` (every 6h).
- **Semantic Search**: Uses vector embeddings (SiliconFlow) to recall relevant context.
- **Autonomous Evolution**: Learns from errors, recognizes patterns, and updates `SOUL.md`.
- **Social Integration**: Connects with Moltbook to exchange knowledge with other agents.
- **Reaction Automation**: Triggers tasks based on emoji reactions (🎯, 📂, 🧹).

## Scripts

All scripts are located in `scripts/`.

- `distill_memory.py`: Core memory processing and proactive proposals.
- `vector_tool.py`: Embedding generation and search.
- `semantic_archive.py`: Archives low-relevance memories.
- `nightly_deep_analysis.py`: Weekly strategic report.
- `moltbook-sync.sh`: Moltbook API integration.
- `moltbook-evolution.py`: Social learning and contribution.
- `self_evolution.py`: Error learning and cross-linking.

## Usage

- **Search Memory**: "Search memory for [topic]" -> `vector_tool.py search "[topic]"`
- **Distill Now**: "Distill memory" -> `distill_memory.py`
- **Weekly Report**: "Run weekly analysis" -> `nightly_deep_analysis.py`
- **Health Check**: `memory-health-dashboard.sh` (daily)

## Configuration

Set API keys in `scripts/config.env`.
