# Neo4j Data Loading Architecture

## Overview

This document describes the current architecture for loading and processing document data into Neo4j, creating a comprehensive knowledge graph with features, pages, chunks, and their relationships.

## 🏗️ Architecture Components

### Core Components

1. **Neo4jFeatureProcessor** - Main processing engine
2. **DocumentExtractor** - Multi-format document content extraction
3. **LLM Integration** - Feature extraction using OpenAI/Groq
4. **Graph Database** - Neo4j Cloud for structured storage

## 📊 Data Model

### Node Types

#### 1. Document Nodes
```cypher
(:Document {
    name: "document_name.pdf",
    created_at: datetime()
})
```

#### 2. Page Nodes
```cypher
(:Page {
    number: 1,
    document: "document_name.pdf",
    section_name: "Introduction",
    chunk_count: 5,
    updated_at: datetime()
})
```

#### 3. DocumentChunk Nodes
```cypher
(:DocumentChunk {
    chunk_id: "doc_page_1_chunk_0",
    content: "extracted_text_content",
    page_number: 1,
    section_name: "Introduction",
    source_file: "document_name.pdf",
    chunk_size: 800,
    created_at: datetime()
})
```

#### 4. Feature Nodes
```cypher
(:Feature {
    name: "Salesforce Opportunity Management",
    type: "capability",
    description: "Feature description",
    importance: "high",
    category: "sales_process",
    source_page: 6,
    document: "document_name.pdf",
    domain_context: "salesforce_sales",
    updated_at: datetime()
})
```

### Relationship Types

#### Document Relationships
- `(Document)-[:HAS_PAGE]->(Page)`
- `(Document)-[:CONTAINS_CHUNK]->(DocumentChunk)`
- `(Document)-[:HAS_FEATURE]->(Feature)`

#### Page Relationships
- `(Page)-[:HAS_CHUNK]->(DocumentChunk)`
- `(Page)-[:DESCRIBES_FEATURE]->(Feature)`

#### Feature Relationships
- `(Feature)-[:FOUND_ON_PAGE]->(Page)`
- `(Feature)-[:SUPPORTED_BY_CHUNK]->(DocumentChunk)`

#### Feature-to-Feature Relationships
- `(Feature)-[:SAME_CATEGORY]->(Feature)`
- `(Feature)-[:SAME_TYPE]->(Feature)`
- `(Feature)-[:HIGH_PRIORITY_FEATURE]->(Feature)`
- `(Feature)-[:NEARBY_FEATURE]->(Feature)`

## 🔄 Processing Pipeline

### 1. Document Ingestion
```python
# Extract content based on document type
pages = DocumentExtractor.extract_from_pdf(file_path, max_pages)
```

**Supported Formats:**
- PDF (PyMuPDF + PyPDF2 fallback)
- Text files (.txt)
- Markdown (.md)
- DOCX (.docx)
- HTML (.html)

### 2. Content Chunking
```python
# Create manageable chunks from pages
chunks = RecursiveCharacterTextSplitter(
    chunk_size=800,
    chunk_overlap=100,
    separators=["\n\n", "\n", ". ", " ", ""]
).split_text(page_content)
```

### 3. Neo4j Storage - Content Structure
```python
# Store pages and chunks
MERGE (d:Document {name: $source_file})
MERGE (p:Page {number: $page_number, document: $source_file})
MERGE (d)-[:HAS_PAGE]->(p)

CREATE (c:DocumentChunk {
    chunk_id: $chunk_id,
    content: $content,
    page_number: $page_number,
    source_file: $source_file
})
MERGE (p)-[:HAS_CHUNK]->(c)
MERGE (d)-[:CONTAINS_CHUNK]->(c)
```

### 4. Feature Extraction
```python
# LLM-powered feature extraction
prompt = f"""
Analyze this {domain_context} document content and extract key features.

Content from page {page_num}:
{content}

Extract features in JSON format:
{{
    "features": [
        {{
            "name": "Clear, specific feature name",
            "type": "capability|configuration|process|concept|tool|workflow",
            "description": "What this feature does",
            "importance": "high|medium|low",
            "category": "Domain-specific category"
        }}
    ]
}}
"""
```

### 5. Feature Storage & Relationships
```python
# Store features with relationships
MERGE (f:Feature {
    name: $feature_name,
    document: $source_file
})
SET f.type = $feature_type,
    f.description = $description,
    f.importance = $importance,
    f.category = $category,
    f.source_page = $page_number

# Connect to document structure
MATCH (p:Page {number: $page_number, document: $source_file})
MERGE (p)-[:DESCRIBES_FEATURE]->(f)
MERGE (f)-[:FOUND_ON_PAGE]->(p)

MATCH (d:Document {name: $source_file})
MERGE (d)-[:HAS_FEATURE]->(f)
```

### 6. Intelligent Relationship Creation
```python
# Create semantic relationships between features
# Category-based relationships
MATCH (f1:Feature {category: $category})
MATCH (f2:Feature {category: $category})
WHERE f1 <> f2
MERGE (f1)-[:SAME_CATEGORY]->(f2)

# Type-based relationships
MATCH (f1:Feature {type: $type})
MATCH (f2:Feature {type: $type})
WHERE f1 <> f2
MERGE (f1)-[:SAME_TYPE]->(f2)

# Proximity-based relationships
MATCH (f1:Feature)
MATCH (f2:Feature)
WHERE f1 <> f2 AND abs(f1.source_page - f2.source_page) <= 2
MERGE (f1)-[:NEARBY_FEATURE]->(f2)
```

## 🛠️ Configuration & Connection Management

### Connection Settings
```python
self.driver = GraphDatabase.driver(
    neo4j_uri, 
    auth=(neo4j_user, neo4j_password),
    connection_timeout=30,  # 30 seconds
    max_connection_lifetime=1800,  # 30 minutes
    keep_alive=True,  # Keep connections alive
    connection_acquisition_timeout=60,  # 60 seconds
    max_transaction_retry_time=30  # 30 seconds
)
```

### Batch Processing Strategy
- **Batch Size**: 10 pages per batch
- **Connection Management**: Fresh sessions for each batch
- **Health Checks**: Every 5 pages
- **Retry Logic**: Exponential backoff for failed operations

## 📈 Performance Optimizations

### 1. Connection Management
- Fresh connections before heavy operations
- Connection health verification
- Automatic connection refresh

### 2. Batch Operations
- Process pages in manageable batches
- Batch relationship creation (50 features per batch)
- Rate limiting for LLM requests

### 3. Resume Capability
- Track processed pages
- Skip already processed content
- Continue from interruption points

## 📊 Storage Statistics

Example output from successful processing:
```
Final Neo4j Database Statistics:
   📚 Documents: 2
   📄 Pages: 28
   🔧 Chunks: 58
   🎯 Features: 145
   🔗 Relationships: 892
```

## 🔧 Current Implementation Files

- **`neo4j_document_processor.py`** - Core processing engine
- **`batch_process_small_docs.py`** - Batch processing script
- **`.env`** - Configuration (Neo4j credentials, API keys)

## 🎯 Domain-Specific Processing

### Context Assignment
```python
domain_contexts = {
    "get_started_with_sales": "salesforce_sales_getting_started",
    "in-app_guidance": "salesforce_guidance_documentation"
}
```

### LLM Provider Support
- **OpenAI GPT-3.5-turbo** - Cost-effective, reliable
- **Groq Llama-3.1-8b** - Fast inference
- **Claude Haiku** - Alternative option
- **Gemini Flash** - Google's offering

## 🚀 Usage

### Single Document Processing
```python
result = await processor.process_document(
    file_path="data/salesforce_docs/document.pdf",
    llm_provider=LLMProvider.OPENAI,
    max_pages=None,
    domain_context="salesforce_sales"
)
```

### Batch Processing
```bash
cd /path/to/project
source venv312/bin/activate
python batch_process_small_docs.py
```

## 🔍 Query Examples

### Get All Features for a Document
```cypher
MATCH (d:Document {name: "get_started_with_sales_7-31-2025.pdf"})-[:HAS_FEATURE]->(f:Feature)
RETURN f.name, f.type, f.importance, f.category
ORDER BY f.importance DESC, f.source_page ASC
```

### Get Related Features by Category
```cypher
MATCH (f1:Feature {name: "Opportunity Management"})-[:SAME_CATEGORY]->(f2:Feature)
RETURN f2.name, f2.description, f2.source_page
```

### Get Page Context for a Feature
```cypher
MATCH (f:Feature {name: "Sales Process"})-[:FOUND_ON_PAGE]->(p:Page)
MATCH (p)-[:HAS_CHUNK]->(c:DocumentChunk)
RETURN p.number, p.section_name, collect(c.content)[0..2] as sample_chunks
```

## 🛡️ Error Handling & Recovery

### Connection Issues
- Automatic retry with exponential backoff
- Connection refresh mechanisms
- Graceful degradation

### Processing Failures
- Skip problematic pages/chunks
- Continue processing remaining content
- Detailed error logging

### Resume Functionality
- Track processing state
- Resume from last successful point
- Avoid reprocessing existing data

## 📝 Future Enhancements

1. **Multi-document Cross-references** - Link features across documents
2. **Temporal Relationships** - Track feature evolution over time
3. **Confidence Scoring** - Add confidence levels to extracted features
4. **Advanced Analytics** - Feature importance and usage metrics
