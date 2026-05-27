# Agent Orchestration Architecture

## Overview

Sprint 8 introduces an autonomous multi-agent orchestration layer that transforms CreatorOS from a feature-based platform into an agentic AI operating system.

## Architecture

### Core Components

```
agents/
├── base/           # Shared abstractions
│   ├── agent.py    # BaseAgent ABC with ReAct loop
│   ├── memory.py   # Memory interface
│   ├── tools.py    # Tool registry and execution
│   └── state.py    # State machine enums
│
├── strategist/     # Goal decomposition and planning
├── trend_analyst/  # Trend analysis and scoring
├── scriptwriter/   # Platform-specific script generation
├── reviewer/       # Quality review and approval
├── memory_agent/   # Long-term memory management
├── executor/       # Service execution and persistence
│
├── orchestration/  # Central coordination
│   ├── orchestrator.py  # Workflow execution engine
│   ├── task_graph.py    # DAG-based task dependencies
│   ├── planner.py       # Goal-to-graph decomposition
│   ├── workflows.py     # Predefined workflow templates
│   └── router.py        # Agent type resolution
│
├── shared/         # Cross-cutting concerns
│   ├── memory/     # Redis + pgvector adapters
│   ├── evaluation/ # Multi-signal scoring
│   ├── telemetry/  # OpenTelemetry integration
│   └── prompts/    # System prompt templates
│
├── factory.py      # Dependency wiring
└── tasks.py        # Celery task definitions
```

### Agent Execution Loop

Each agent follows the ReAct pattern:

1. **Think** - Reason about the goal and available context
2. **Plan** - Decompose into structured execution steps
3. **Act** - Execute the plan using tools and services
4. **Reflect** - Self-critique the output
5. **Evaluate** - Score quality (0.0-1.0)
6. **Retry** - Re-execute if reflection rejects (up to max_retries)
7. **Finalize** - Package structured output with confidence score

### Orchestration Flow

```
Goal Submission
    → WorkflowPlanner decomposes into TaskGraph (DAG)
    → OrchestratorEngine executes graph respecting dependencies
    → Ready tasks dispatched in parallel to appropriate agents
    → Results flow downstream as upstream_results context
    → Events emitted for real-time UI updates
    → Final aggregated output returned
```

### Memory System

Dual-layer hybrid architecture:

- **Short-term (Redis)**: Session state, workflow context, TTL-based expiry
- **Long-term (pgvector)**: Semantic embeddings, importance-ranked retrieval, summarization

Retrieval ranking: `importance * 0.4 + recency * 0.4 + access_frequency * 0.2`

### Evaluation Pipeline

Multi-signal scoring across dimensions:
- Hook strength
- Clarity
- Structure
- Engagement potential
- Trend relevance
- Creator fit
- Originality

Evaluator types: Heuristic, LLM-as-Judge, Ensemble (weighted combination)

## API Endpoints

| Method | Path | Description |
|--------|------|-------------|
| POST | /agents/execute | Submit goal for autonomous execution |
| POST | /agents/workflow | Submit goal via planner |
| GET | /agents/workflows | List workflow runs |
| GET | /agents/status/{id} | Get workflow status |
| GET | /agents/workflows/{id} | Get workflow detail + tasks |
| POST | /agents/retry/{id} | Retry failed workflow |
| POST | /agents/cancel/{id} | Cancel running workflow |
| GET | /agents/traces/{id} | Get execution traces |
| WS | /agents/ws/{id} | Real-time event stream |

## Workflow Templates

1. **Content Creation** - Strategy → Trends → Script → Review → Persist
2. **Trend Analysis** - Deep trend scan → Opportunity mapping → Memory storage
3. **Review & Improve** - Comprehensive review → Rewrite → Final check

## Database Tables

- `workflow_runs` - Top-level workflow state
- `agent_runs` - Individual agent executions
- `agent_tasks` - Task graph nodes with dependencies
- `agent_memory` - Persistent memory with embeddings
- `evaluation_scores` - Quality assessments
- `tool_executions` - Tool call audit log
- `retry_events` - Retry audit trail
- `execution_traces` - Full replay traces

## Configuration

Environment variables (see `.env.example`):
- `REDIS_URL` - Redis connection for Celery broker + session memory
- `VECTOR_STORE_PROVIDER` - `pgvector` or `external`
- `DEFAULT_AGENT_MODEL` - LLM model for agent reasoning
- `OTEL_ENABLED` - Enable OpenTelemetry tracing

## Running

```bash
# Start API server
uvicorn app.main:app --reload

# Start Celery worker
celery -A app.core.celery_app worker --loglevel=info --queues=agents

# Run tests
pytest tests/ -v
```
