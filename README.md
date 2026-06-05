# MeshRoute – Autonomous Reverse Logistics Mesh Network

A decentralized multi-agent system for urban last-mile logistics. Packages, vehicles, and warehouse hubs negotiate transport autonomously using a market-based protocol, coordinated through LangGraph workflows and event-driven messaging.

## Architecture

```
[Package Agents] ──┐  (Kafka topics)  ┌── [Hub/Node Agents]
                   ├──► [ Kafka Bus ] ◄──┤
[Vehicle Agents] ──┘                  └── [Oracle Agent]
        │                                      │
        ▼                                      ▼
[ LangGraph Negotiation Graph ] ◄────► [ Redis State Store ]
        │
        ▼
[ FastAPI REST API ] ◄──── [ Prometheus + Grafana ]
```

### Agent Types

| Agent | Instances | Responsibility |
|---|---|---|
| **Package** | Millions | Autonomous buyer – bids for transport slots |
| **Vehicle** | Thousands | Autonomous seller – maximises load & revenue |
| **Hub/Node** | Hundreds | Dynamic warehouse pricing by congestion |
| **Oracle** | One/region | Injects real-time traffic, weather, incidents |

## Tech Stack

- **FastAPI** – async REST API
- **LangGraph** – agent decision workflows (negotiation, routing)
- **LangChain** – LLM tool binding and prompt management
- **Apache Kafka** – async event bus between agents
- **Redis** – sub-millisecond shared agent state
- **MongoDB** – durable delivery records
- **Prometheus + Grafana** – observability

## Quick Start

```bash
cp .env.example .env
# edit .env and add your OPENAI_API_KEY (or set USE_LOCAL_LLM=true)

docker compose up -d
```

API docs: http://localhost:8000/docs  
Grafana: http://localhost:3000 (admin / meshroute)

## Local Simulation (no Kafka/Redis needed for logic tests)

```bash
pip install -e ".[dev]"
python -m meshroute.scripts.simulate --packages 5000 --vehicles 200 --hubs 10
```

## Running Tests

```bash
pytest tests/ -v --cov=src/meshroute
```

## Project Structure

```
src/meshroute/
├── agents/          # Package, Vehicle, Hub, Oracle agents
├── graphs/          # LangGraph negotiation & routing workflows
├── api/routes/      # FastAPI endpoints
├── core/            # Redis, Kafka, settings
├── models/          # Pydantic domain models
├── tools/           # LangChain tools (geo, market)
└── scripts/         # Simulation harness
```

## Scaling Notes

- Each agent is a lightweight async coroutine. A single server can handle tens of thousands of concurrent agents.
- Add Kafka partitions and consumer replicas horizontally as load grows.
- Redis Cluster mode enables sub-ms state at millions of ops/sec.
- Swap `openai_model` for a local vLLM endpoint (`USE_LOCAL_LLM=true`) to eliminate API latency and cost at scale.
