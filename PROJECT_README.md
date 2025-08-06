# 📘 Salesforce Intelligent Agent MCP Tools

## 🔷 Project Name: **Salesforce Agent Orchestrator**

### 🔍 Objective
An intelligent web platform that uses modular **MCP (Model Control Plane)** tools to help users automate tasks within Salesforce across support, analysis, development, and QA. Each MCP tool is powered by an LLM, Neo4j knowledge graph, and Salesforce APIs, orchestrated using LangGraph.

---

## 🧱 Architecture Components

### 🧠 MCP Tools (LLM-Powered Modules)

| MCP Tool        | Description | Status |
|-----------------|-------------|--------|
| **`mcp-knowledge`** | Answers general Salesforce questions using vector search over docs. | 🚧 **In Development** |
| **`mcp-org-graph`** | Interacts with your Salesforce org metadata via Neo4j. | 📋 Planned |
| **`mcp-product`** | Generates user stories based on user input and org structure. | 📋 Planned |
| **`mcp-dev-gen`** | Suggests Apex code and config changes from user stories. | 📋 Planned |
| **`mcp-qa-gen`** | Builds test cases and validation steps from stories or code. | 📋 Planned |
| **`mcp-support`** | Assists end users with Salesforce UI and business queries. | 📋 Planned |
| **`mcp-ops`** | Escalates system errors, monitors flows, and files tickets. | 📋 Planned |

---

## ⚙️ Functional Flows

### 🔁 User Support Flow
> End-user → `mcp-support` → `mcp-org-graph` (for context) → `mcp-ops` (if escalation needed)

### 📈 Story-to-QA Flow
> User idea → `mcp-product` → `mcp-dev-gen` → `mcp-qa-gen` → Output

### 🧩 Custom Org Analysis
> User asks → `mcp-org-graph` → `mcp-knowledge` → LangGraph summary

---

## 🧠 LangGraph Orchestration

- Entry Node classifies user intent using embeddings
- Routes to the right MCP tool
- Session memory stores context: user info, org metadata, task trace
- Stateful routing: remembers if QA agent already reviewed code

---

## 🔐 Authentication

- Uses **OAuth 2.0 with Salesforce**
- Access token is stored in backend session
- Agents are scoped to that user's org

---

## 🗃️ Knowledge Storage (Neo4j)

- General Salesforce docs embedded as vector nodes
- Org metadata (custom objects, fields, Apex classes) stored as graph nodes
- Powered by ingestion pipeline from GitHub or live API

---

## 🖥️ UI Components (React + TypeScript)

| Page | Function | Status |
|------|----------|--------|
| `/login` | OAuth sign-in | 📋 Planned |
| `/setup` | Load org metadata from GitHub | 📋 Planned |
| `/support` | Business queries answered | 📋 Planned |
| `/org-analysis` | Metadata insight tool | 📋 Planned |
| `/create-story` | Product story builder | 📋 Planned |
| `/qa` | QA case generation | 📋 Planned |
| `/developer` | Code view & suggestions | 📋 Planned |

---

## 🧪 Testing Strategy

| Layer | Tool | Status |
|-------|------|--------|
| Backend | Pytest | 🚧 In Development |
| LangGraph flows | Custom simulations | 📋 Planned |
| React UI | React Testing Library | 📋 Planned |
| End-to-End | Playwright / Cypress | 📋 Planned |

---

## 🚀 Current Development Phase: MCP-Knowledge

We're currently building the foundational **`mcp-knowledge`** tool which will serve as the knowledge base for all other MCP tools. This tool:

- Provides semantic search over Salesforce documentation
- Uses vector embeddings stored in Neo4j
- Implements the MCP protocol for seamless integration
- Serves as the knowledge backbone for other agents

### Getting Started with MCP-Knowledge
```bash
cd mcp-sf-knowledge
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python scripts/setup_neo4j.py
uvicorn src.main:app --reload --port 8001
```

---

## ✅ Success Criteria

- [x] Project architecture defined
- [🚧] MCP-Knowledge tool operational
- [ ] Salesforce login and auth flow works
- [ ] LangGraph correctly routes user queries to MCP tools
- [ ] Neo4j stores and serves both general + org-specific knowledge
- [ ] MCP agents provide grounded, useful responses
- [ ] Full story-to-code-to-QA flows are testable and repeatable
- [ ] Setup page loads metadata from GitHub into Neo4j

---

## 📊 Visual Architecture (Text-Based)

```
                +---------------------+
                |     Frontend UI     |
                |  (React + OAuth UI) |
                +----------+----------+
                           |
                           v
                 +------------------+
                 |    LangGraph     |  <-- Orchestrator
                 | (Intent Router)  |
                 +---+--------+-----+
                     |        |
     ----------------         -------------------------------
    |                                                |
+------------+                                +--------------+
| mcp-support|                                | mcp-product  |
| End-user Qs|                                | Story Builder|
+------------+                                +--------------+
        |                                               |
        v                                               v
+--------------+                                +-----------------+
| mcp-org-graph| <-- Salesforce Metadata        | mcp-dev-gen     |
| (Neo4j + API)|                                | (Code generator)|
+--------------+                                +-----------------+
        |                                               |
        v                                               v
+--------------+                                +-----------------+
| mcp-knowledge| 🚧 CURRENT FOCUS                | mcp-qa-gen      |
| (Docs/Vector) |                                | (Test Planner)  |
+--------------+                                +-----------------+

                         |
                         v
                  +--------------+
                  |  mcp-ops     |
                  | Escalation & |
                  | Error Handler|
                  +--------------+
```

---

## 🗂️ Project Structure Overview

```
Salesforce-Agent-Orchestrator/
├── PROJECT_README.md           # This file - overall project documentation
├── mcp-sf-knowledge/          # 🚧 Currently building this
│   ├── README.md              # MCP-Knowledge specific documentation
│   ├── src/                   # Knowledge tool implementation
│   └── tests/                 # Knowledge tool tests
├── mcp-org-graph/            # 📋 Future: Org metadata tool
├── mcp-product/              # 📋 Future: Story generation tool
├── mcp-dev-gen/              # 📋 Future: Code generation tool
├── mcp-qa-gen/               # 📋 Future: QA generation tool
├── mcp-support/              # 📋 Future: User support tool
├── mcp-ops/                  # 📋 Future: Operations tool
├── langgraph-orchestrator/   # 📋 Future: Main orchestration engine
└── frontend-ui/              # 📋 Future: React web interface
```

---

## 🤝 Contributing

1. Start with the `mcp-knowledge` tool (current focus)
2. Follow the MCP protocol specifications
3. Ensure comprehensive testing
4. Document all APIs and interfaces
5. Prepare for LangGraph integration

---

## 📄 License
MIT License - see individual project LICENSE files for details
