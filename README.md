# 📘 MCP-Knowledge Tool

## 🔷 Overview
**MCP-Knowledge** is a Model Control Plane tool that answers general Salesforce questions using hybrid search over Salesforce documentation. It combines vector similarity search with graph-based knowledge relationships for comprehensive information retrieval.

## 🎯 Purpose
- Provides intelligent answers to Salesforce-related questions
- Uses hybrid search combining vector embeddings and graph knowledge
- Integrates Pinecone for vector search and Neo4j for graph relationships
- Serves as a foundational knowledge layer for other MCP tools

## 🏗️ Architecture

```
┌─────────────────┐    ┌──────────────────┐    ┌─────────────────┐
│   User Query    │───▶│  MCP-Knowledge   │───▶│ Hybrid Search   │
└─────────────────┘    │    (FastAPI)     │    │    Service      │
                       └──────────────────┘    └─────────────────┘
                                │                       │
                                ▼                       ▼
                       ┌──────────────────┐    ┌─────────┬─────────┐
                       │   LLM Response   │    │Pinecone │ Neo4j   │
                       │   Generation     │    │Vector   │ Graph   │
                       └──────────────────┘    │Search   │Knowledge│
                                               └─────────┴─────────┘
```

## 🚀 Features
- **Hybrid Search**: Combines vector similarity (Pinecone) with graph relationships (Neo4j)
- **Enhanced Query Generation**: AI-powered natural language to Cypher conversion
- **Intent Classification**: Automatically detects query intent and optimizes search strategy
- **Template & LLM Queries**: Fast templates for common patterns, LLM for complex queries
- **Intelligent Weighting**: Configurable scoring between vector and graph search results
- **Query Validation**: Safety checks and Cypher query validation
- **LLM Integration**: Uses OpenAI/Claude for response generation
- **MCP Protocol**: Follows Model Control Plane standards
- **Dual Storage**: Pinecone for vectors, Neo4j for knowledge graphs
- **RESTful API**: Easy integration with LangGraph orchestrator

## 🛠️ Tech Stack
- **Backend**: Python 3.11+ with FastAPI
- **Vector DB**: Pinecone for semantic similarity search
- **Graph DB**: Neo4j for knowledge relationships and entities
- **Embeddings**: OpenAI text-embedding-ada-002
- **LLM**: OpenAI GPT-4 or Anthropic Claude
- **Protocol**: MCP (Model Control Plane)

## 📁 Project Structure
```
mcp-sf-knowledge/
├── README.md                 # This file
├── requirements.txt          # Python dependencies
├── .env.example             # Environment variables template
├── .gitignore              # Git ignore file
├── src/
│   ├── __init__.py
│   ├── main.py             # FastAPI application entry
│   ├── config.py           # Configuration settings
│   ├── models/
│   │   ├── __init__.py
│   │   ├── request.py      # Request/response models
│   │   └── knowledge.py    # Knowledge domain models
│   ├── services/
│   │   ├── __init__.py
│   │   ├── vector_search.py    # Vector search logic
│   │   ├── llm_service.py      # LLM integration
│   │   └── neo4j_service.py    # Neo4j database service
│   ├── api/
│   │   ├── __init__.py
│   │   └── knowledge.py    # API endpoints
│   └── utils/
│       ├── __init__.py
│       ├── embeddings.py   # Embedding utilities
│       └── mcp_protocol.py # MCP protocol implementation
├── tests/
│   ├── __init__.py
│   ├── test_api.py
│   ├── test_services.py
│   └── test_vector_search.py
├── data/
│   ├── salesforce_docs/    # Raw documentation files
│   └── embeddings/         # Processed embeddings
└── scripts/
    ├── ingest_docs.py      # Documentation ingestion
    └── setup_neo4j.py      # Neo4j setup script
```

## 🔧 Installation & Setup

### Prerequisites
- Python 3.11+
- Neo4j 5.0+ with APOC and GDS plugins
- Pinecone account and API key
- OpenAI API key

### 1. Clone and Setup
```bash
cd mcp-sf-knowledge
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
pip install -r requirements.txt
```

### 2. Environment Configuration
```bash
cp .env.example .env
# Edit .env with your Pinecone, Neo4j, and OpenAI configuration
```

### 3. Database Setup
```bash
# Setup Neo4j graph database
python scripts/setup_neo4j.py

# Note: Pinecone index will be created automatically on first run
```

### 4. Ingest Documentation
```bash
python scripts/ingest_docs.py
```

### 5. Run the Service
```bash
uvicorn src.main:app --reload --port 8001
```

## 🔌 API Endpoints

### Health Check
```http
GET /health
```

### Search Knowledge
```http
POST /api/v1/search
Content-Type: application/json

{
  "query": "How do I create a custom object in Salesforce?",
  "max_results": 5,
  "context": {
    "user_id": "user123",
    "session_id": "session456"
  }
}
```

### Response Format
```json
{
  "answer": "To create a custom object in Salesforce...",
  "sources": [
    {
      "title": "Custom Objects Documentation",
      "url": "https://help.salesforce.com/...",
      "relevance_score": 0.95
    }
  ],
  "confidence": 0.87,
  "query_id": "q_123456",
  "processing_time_ms": 245
}
```

## 🧪 Testing
```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src

# Run specific test file
pytest tests/test_vector_search.py -v
```

## 📊 Monitoring & Metrics
- Query response times
- Vector search accuracy
- LLM token usage
- Cache hit rates
- Error rates and types

## 🔗 Integration with LangGraph
This tool integrates with the main LangGraph orchestrator:

```python
# Example LangGraph integration
from langgraph import Graph
from mcp_knowledge import KnowledgeAgent

def create_knowledge_node():
    return KnowledgeAgent(
        base_url="http://localhost:8001",
        timeout=30
    )
```

## 🚀 Deployment
- **Development**: Local FastAPI server
- **Production**: Docker container with health checks
- **Scaling**: Multiple instances behind load balancer

## 📈 Performance Tuning
- Vector index optimization in Neo4j
- LLM response caching
- Batch processing for embeddings
- Connection pooling

## 🔐 Security
- API key validation
- Rate limiting
- Input sanitization
- Audit logging

## 📚 Documentation Links
- [MCP Protocol Specification](https://github.com/modelcontextprotocol/python-sdk)
- [Neo4j Vector Search](https://neo4j.com/docs/cypher-manual/current/indexes-for-vector-search/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)

## 🤝 Contributing
1. Fork the repository
2. Create a feature branch
3. Add tests for new functionality
4. Submit a pull request

## 📄 License
MIT License - see LICENSE file for details
