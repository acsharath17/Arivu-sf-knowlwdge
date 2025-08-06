# 🚀 MCP-Knowledge Development Guide

## 🏗️ Quick Start

### 1. Prerequisites
- Python 3.11+
- Neo4j 5.0+ (with APOC and GDS plugins)
- OpenAI API key
- Git

### 2. Local Development Setup

```bash
# Clone the repository (if applicable)
git clone <repository-url>
cd mcp-sf-knowledge

# Run the setup script
chmod +x setup.sh
./setup.sh
```

### 3. Manual Setup (Alternative)

```bash
# Create virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Configure environment
cp .env.example .env
# Edit .env with your settings

# Setup database
python scripts/setup_neo4j.py

# Ingest sample docs
python scripts/ingest_docs.py

# Run the service
uvicorn src.main:app --reload --port 8001
```

### 4. Docker Development

```bash
# Create .env file with required variables
cp .env.example .env
# Edit .env file

# Start all services
docker-compose up -d

# View logs
docker-compose logs -f mcp-knowledge

# Stop services
docker-compose down
```

## 🧪 Testing

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=html

# Run specific test file
pytest tests/test_api.py -v

# Run tests in Docker
docker-compose exec mcp-knowledge pytest
```

## 📊 API Testing

### Health Check
```bash
curl http://localhost:8001/health
```

### Search Knowledge
```bash
curl -X POST http://localhost:8001/api/v1/search \
  -H "Content-Type: application/json" \
  -d '{
    "query": "How do I create a custom object in Salesforce?",
    "max_results": 5,
    "similarity_threshold": 0.7
  }'
```

### Embed Document
```bash
curl -X POST http://localhost:8001/api/v1/embed \
  -H "Content-Type: application/json" \
  -d '{
    "title": "Test Document",
    "content": "This is test content for embedding",
    "url": "https://example.com"
  }'
```

## 🔧 Development Workflow

### 1. Code Structure
```
src/
├── main.py              # FastAPI application
├── config.py            # Configuration settings
├── models/              # Pydantic models
├── services/            # Business logic services
├── api/                 # API route handlers
└── utils/               # Utility functions
```

### 2. Adding New Features

1. **Create Models**: Add Pydantic models in `src/models/`
2. **Implement Service**: Add business logic in `src/services/`
3. **Create API Endpoints**: Add routes in `src/api/`
4. **Write Tests**: Add tests in `tests/`
5. **Update Documentation**: Update README and docstrings

### 3. Database Schema

#### Nodes
- **Document**: Contains title, content, metadata
- **Chunk**: Text chunks with embeddings

#### Relationships
- **BELONGS_TO**: Chunk → Document

#### Indexes
- **Vector Index**: For similarity search on chunk embeddings
- **Property Indexes**: On document title, category, created_at

### 4. Vector Search Process

1. **Query Processing**: Clean and analyze user query
2. **Embedding Generation**: Create vector embedding for query
3. **Similarity Search**: Find similar chunks in Neo4j
4. **Context Preparation**: Gather relevant document chunks
5. **Answer Generation**: Use LLM to generate response
6. **Response Formatting**: Return structured response

## 🔍 Debugging

### Enable Debug Mode
```bash
export DEBUG=True
export LOG_LEVEL=DEBUG
uvicorn src.main:app --reload --port 8001
```

### Check Neo4j Data
```cypher
// Count documents and chunks
MATCH (d:Document) RETURN count(d) AS documents;
MATCH (c:Chunk) RETURN count(c) AS chunks;

// View recent documents
MATCH (d:Document) 
RETURN d.title, d.category, d.created_at 
ORDER BY d.created_at DESC LIMIT 10;

// Test vector search
CALL db.index.vector.queryNodes('salesforce_docs', 5, [0.1, 0.2, ...]) 
YIELD node, score 
RETURN node.content, score;
```

### Monitor Logs
```bash
# Application logs
tail -f logs/mcp-knowledge.log

# Docker logs
docker-compose logs -f mcp-knowledge
```

## 🚀 Performance Optimization

### 1. Embedding Cache
- Embeddings are cached in memory
- Clear cache: `POST /api/v1/cache/clear`
- Monitor cache: Check application metrics

### 2. Neo4j Optimization
```cypher
// Check index usage
CALL db.indexes();

// Monitor query performance
CALL db.stats.query.list() YIELD queryText, elapsedTimeMillis;
```

### 3. Rate Limiting
- Configure in `.env`: `RATE_LIMIT_REQUESTS=100`
- Monitor in application metrics

## 📈 Monitoring

### Application Metrics
- Request count and response times
- Error rates and types
- Cache hit rates
- Vector search performance

### Health Checks
- API health: `GET /health`
- Database connectivity
- Service dependencies

### Observability
- Structured logging in JSON format
- Request tracing with correlation IDs
- Performance metrics collection

## 🔐 Security

### API Security
- Input validation with Pydantic
- Rate limiting
- CORS configuration
- Request sanitization

### Database Security
- Connection encryption (bolt+s)
- Authentication required
- Query parameterization
- No direct Cypher injection

## 🚢 Deployment

### Production Checklist
- [ ] Environment variables configured
- [ ] SSL/TLS certificates
- [ ] Resource limits set
- [ ] Monitoring configured
- [ ] Backup strategy
- [ ] Load balancing
- [ ] Security hardening

### Docker Production
```bash
# Build production image
docker build -t mcp-knowledge:latest .

# Run with production settings
docker run -d \
  --name mcp-knowledge \
  -p 8001:8001 \
  -e DEBUG=false \
  -e LOG_LEVEL=INFO \
  mcp-knowledge:latest
```

## 🤝 Contributing

1. Fork the repository
2. Create feature branch: `git checkout -b feature/new-feature`
3. Make changes and add tests
4. Run tests: `pytest`
5. Commit changes: `git commit -m "Add new feature"`
6. Push to branch: `git push origin feature/new-feature`
7. Create Pull Request

### Code Style
- Use Black for formatting: `black src/ tests/`
- Use isort for imports: `isort src/ tests/`
- Use flake8 for linting: `flake8 src/ tests/`
- Use mypy for type checking: `mypy src/`

## 📚 Additional Resources

- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Neo4j Vector Search](https://neo4j.com/docs/cypher-manual/current/indexes-for-vector-search/)
- [OpenAI API Reference](https://platform.openai.com/docs/api-reference)
- [Pydantic Documentation](https://docs.pydantic.dev/)

## 🐛 Troubleshooting

### Common Issues

**Neo4j Connection Failed**
```bash
# Check Neo4j status
docker-compose ps neo4j

# Restart Neo4j
docker-compose restart neo4j
```

**OpenAI API Errors**
```bash
# Check API key
echo $OPENAI_API_KEY

# Test API access
curl -H "Authorization: Bearer $OPENAI_API_KEY" \
     https://api.openai.com/v1/models
```

**Vector Index Issues**
```cypher
// Recreate vector index
DROP INDEX salesforce_docs IF EXISTS;
CREATE VECTOR INDEX salesforce_docs 
FOR (c:Chunk) ON (c.embedding) 
OPTIONS {indexConfig: {
  `vector.dimensions`: 1536,
  `vector.similarity_function`: 'cosine'
}};
```

### Getting Help

1. Check logs: `docker-compose logs mcp-knowledge`
2. Verify configuration: `curl http://localhost:8001/info`
3. Test components individually
4. Review GitHub issues
5. Contact development team
