# Pinecone Integration Architecture - Hybrid Approach (Option C)

## Overview

This document outlines the implementation plan for integrating Pinecone vector database with the existing Neo4j knowledge graph, using a hybrid approach that stores both feature-level and chunk-level embeddings for comprehensive semantic search capabilities.

## 🎯 Hybrid Approach Strategy

### Option C: Dual Embedding Storage
- **Feature Embeddings** - For precise feature matching and semantic similarity
- **Chunk Embeddings** - For contextual content retrieval and supporting evidence
- **Cross-Reference Metadata** - Bidirectional linking between Pinecone and Neo4j

## 🏗️ Pinecone Data Architecture

### 1. Feature Embeddings Schema (FREE TIER)

```python
# Pinecone Index: "salesforce-knowledge" (COMBINED INDEX)
# Feature Records
{
    "id": "feature_sf_sales_001",  # Unique feature identifier
    "values": [0.1, 0.2, -0.3, ...],  # 1536-dim embedding vector
    "metadata": {
        # CRITICAL: Distinguish record type
        "embedding_source": "feature",  # "feature" or "chunk"
        
        # Neo4j Cross-References
        "neo4j_feature_id": "feature_node_uuid",
        "neo4j_page_id": "page_node_uuid",
        "neo4j_chunk_ids": ["chunk_1", "chunk_2"],
        
        # Feature Properties
        "feature_name": "Salesforce Opportunity Management",
        "feature_type": "capability",
        "feature_description": "Comprehensive opportunity tracking system",
        "feature_importance": "high",
        "feature_category": "sales_process",
        
        # Document Context
        "document_name": "get_started_with_sales_7-31-2025.pdf",
        "page_number": 6,
        "section_name": "Sales Process Overview",
        "domain_context": "salesforce_sales_getting_started",
        
        # Search Optimization (Reduced for free tier)
        "created_at": "2025-08-05T10:30:00Z"
    }
}
```

### 2. Chunk Embeddings Schema (FREE TIER)

```python
# Pinecone Index: "salesforce-knowledge" (SAME COMBINED INDEX)
# Chunk Records
{
    "id": "chunk_sf_doc1_p6_c2",  # Document_page_chunk identifier
    "values": [0.2, -0.1, 0.4, ...],  # 1536-dim embedding vector
    "metadata": {
        # CRITICAL: Distinguish record type
        "embedding_source": "chunk",  # "feature" or "chunk"
        
        # Neo4j Cross-References
        "neo4j_chunk_id": "chunk_node_uuid",
        "neo4j_page_id": "page_node_uuid",
        "neo4j_document_id": "document_node_uuid",
        
        # Chunk Properties
        "chunk_content_preview": "In Salesforce, opportunities represent...",  # First 150 chars
        "chunk_size": 847,
        "chunk_position": 2,  # Position within page
        
        # Associated Features (Reduced for metadata limits)
        "feature_count": 2,
        "high_importance_features": 1,
        
        # Document Context
        "document_name": "get_started_with_sales_7-31-2025.pdf",
        "page_number": 6,
        "domain_context": "salesforce_sales_getting_started",
        
        # Search Optimization
        "created_at": "2025-08-05T10:30:00Z"
    }
}
```

## 🔄 Data Loading Pipeline

### Phase 1: Neo4j Data Extraction

```python
class PineconeDataExtractor:
    async def extract_features_from_neo4j(self) -> List[Dict]:
        query = """
        MATCH (f:Feature)
        OPTIONAL MATCH (f)-[:FOUND_ON_PAGE]->(p:Page)
        OPTIONAL MATCH (f)-[:SUPPORTED_BY_CHUNK]->(c:DocumentChunk)
        OPTIONAL MATCH (f)-[:SAME_CATEGORY]->(related:Feature)
        
        RETURN f.name as feature_name,
               f.type as feature_type,
               f.description as description,
               f.importance as importance,
               f.category as category,
               f.source_page as page_number,
               f.document as document_name,
               f.domain_context as domain_context,
               
               p.section_name as section_name,
               
               collect(DISTINCT c.chunk_id) as chunk_ids,
               collect(DISTINCT related.name)[0..5] as related_features,
               
               id(f) as neo4j_feature_id,
               id(p) as neo4j_page_id
        """
```

### Phase 2: Embedding Generation

```python
class EmbeddingGenerator:
    def create_feature_embedding_text(self, feature_data: Dict) -> str:
        """Create comprehensive text for feature embedding"""
        parts = [
            f"Feature: {feature_data['feature_name']}",
            f"Type: {feature_data['feature_type']}",
            f"Description: {feature_data['description']}",
            f"Category: {feature_data['category']}",
            f"Importance: {feature_data['importance']}",
            f"Context: {feature_data['domain_context']}",
            f"Document: {feature_data['document_name']}",
            f"Section: {feature_data['section_name']}"
        ]
        
        # Add related features for context
        if feature_data.get('related_features'):
            parts.append(f"Related to: {', '.join(feature_data['related_features'])}")
        
        return " | ".join(parts)
    
    def create_chunk_embedding_text(self, chunk_data: Dict) -> str:
        """Create comprehensive text for chunk embedding"""
        parts = [
            f"Content: {chunk_data['content']}",
            f"Document: {chunk_data['document_name']}",
            f"Page: {chunk_data['page_number']}",
            f"Section: {chunk_data['section_name']}",
            f"Context: {chunk_data['domain_context']}"
        ]
        
        # Add feature context if available
        if chunk_data.get('associated_features'):
            parts.append(f"Features: {', '.join(chunk_data['associated_features'])}")
        
        return " | ".join(parts)
    
    async def generate_embeddings(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings using OpenAI text-embedding-3-small"""
        response = await self.openai_client.embeddings.create(
            model="text-embedding-3-small",  # 1536 dimensions
            input=texts
        )
        return [embedding.embedding for embedding in response.data]
```

### Phase 3: Pinecone Upload Strategy

```python
class PineconeUploader:
    async def upload_feature_embeddings(self, features_data: List[Dict]):
        """Upload feature embeddings with comprehensive metadata"""
        
        # Generate embeddings in batches
        batch_size = 100
        for i in range(0, len(features_data), batch_size):
            batch = features_data[i:i + batch_size]
            
            # Create embedding texts
            embedding_texts = [
                self.embedding_generator.create_feature_embedding_text(feature)
                for feature in batch
            ]
            
            # Generate embeddings
            embeddings = await self.embedding_generator.generate_embeddings(embedding_texts)
            
            # Prepare vectors for Pinecone
            vectors = []
            for feature, embedding in zip(batch, embeddings):
                vector = {
                    "id": f"feature_{feature['document_name']}_{feature['page_number']}_{hash(feature['feature_name'])}",
                    "values": embedding,
                    "metadata": self._create_feature_metadata(feature)
                }
                vectors.append(vector)
            
            # Upload to Pinecone
            await self.pinecone_index.upsert(vectors=vectors)
            
    async def upload_chunk_embeddings(self, chunks_data: List[Dict]):
        """Upload chunk embeddings with feature associations"""
        # Similar batch processing for chunks
        pass
```

## 🔍 Hybrid Search Implementation

### Search Flow Architecture (FREE TIER OPTIMIZED)

```python
class HybridSearchEngine:
    async def search(self, user_query: str, top_k: int = 10) -> Dict:
        """
        Hybrid search using single Pinecone index with filtering
        """
        
        # Step 1: Generate query embedding
        query_embedding = await self.generate_query_embedding(user_query)
        
        # Step 2: Search features and chunks in SINGLE index with filters
        feature_results = await self.search_with_filter(
            query_embedding, 
            filter={"embedding_source": "feature"}, 
            top_k=top_k * 2
        )
        
        chunk_results = await self.search_with_filter(
            query_embedding,
            filter={"embedding_source": "chunk"},
            top_k=top_k * 2
        )
        
        # Step 3: Extract Neo4j node IDs
        feature_node_ids = [r.metadata['neo4j_feature_id'] for r in feature_results]
        chunk_node_ids = [r.metadata['neo4j_chunk_id'] for r in chunk_results]
        
        # Step 4: Neo4j graph expansion
        graph_context = await self.expand_context_in_neo4j(
            feature_node_ids, chunk_node_ids
        )
        
        # Step 5: Intelligent result combination
        combined_results = await self.combine_and_rank_results(
            feature_results, chunk_results, graph_context, user_query
        )
        
        return {
            "primary_features": combined_results['features'][:top_k],
            "supporting_chunks": combined_results['chunks'][:top_k],
            "related_features": combined_results['related_features'],
            "graph_context": combined_results['graph_relationships'],
            "search_metadata": {
                "feature_matches": len(feature_results),
                "chunk_matches": len(chunk_results),
                "graph_expanded_features": len(graph_context['expanded_features']),
                "queries_used": 2  # Track for free tier monitoring
            }
        }
    
    async def search_with_filter(self, query_embedding: List[float], 
                               filter: Dict, top_k: int) -> List:
        """Search single index with metadata filtering"""
        return await self.pinecone_index.query(
            vector=query_embedding,
            filter=filter,
            top_k=top_k,
            include_metadata=True
        )
```

### Query Enhancement Strategies

```python
class QueryEnhancer:
    def expand_domain_query(self, query: str, domain_context: str) -> str:
        """Enhance query with domain-specific terms"""
        
        domain_expansions = {
            "salesforce_sales": {
                "opportunity": ["deal", "prospect", "sales opportunity", "potential sale"],
                "lead": ["prospect", "potential customer", "sales lead"],
                "account": ["customer", "client", "organization"],
                "contact": ["person", "individual", "stakeholder"]
            },
            "salesforce_guidance": {
                "setup": ["configuration", "installation", "getting started"],
                "workflow": ["process", "automation", "business process"],
                "permission": ["access", "security", "authorization"]
            }
        }
        
        expanded_terms = []
        base_terms = query.lower().split()
        
        for term in base_terms:
            if domain_context in domain_expansions:
                expansions = domain_expansions[domain_context].get(term, [])
                expanded_terms.extend(expansions[:2])  # Add top 2 expansions
        
        return f"{query} {' '.join(expanded_terms)}"
    
    def create_multi_perspective_queries(self, query: str) -> List[str]:
        """Create multiple query perspectives for comprehensive search"""
        return [
            f"What is {query}?",  # Definition perspective
            f"How to use {query}?",  # Usage perspective  
            f"Configure {query}",  # Configuration perspective
            f"{query} features and capabilities",  # Feature perspective
            f"{query} best practices"  # Best practice perspective
        ]
```

## 📊 Index Configuration

### Pinecone Index Setup (FREE TIER OPTIMIZED)

```python
# Single Combined Index Configuration (Free Tier Limitation)
combined_index_config = {
    "name": "salesforce-knowledge",  # Single index for both features and chunks
    "dimension": 1536,  # OpenAI text-embedding-3-small
    "metric": "cosine",
    "pod_type": "starter",  # Free tier pod type
    "metadata_config": {
        "indexed": [
            "embedding_source",  # "feature" or "chunk" - CRITICAL for filtering
            "feature_type", "feature_importance", "feature_category",
            "document_name", "page_number", "domain_context"
        ]
    }
}

# Free Tier Constraints
FREE_TIER_LIMITS = {
    "max_indexes": 1,  # Only 1 index allowed
    "max_vectors": 1_000_000,  # 1M vectors total
    "queries_per_month": 100_000,  # 100K queries/month
    "pod_type": "starter",  # Fixed pod type
    "metadata_size_kb": 40  # 40KB metadata per vector
}
```

## 🔧 Implementation Timeline

### Phase 1: Foundation (Week 1)
- [ ] Set up Pinecone indexes
- [ ] Implement data extraction from Neo4j
- [ ] Create embedding generation pipeline
- [ ] Basic feature upload functionality

### Phase 2: Core Search (Week 2)
- [ ] Implement chunk embedding upload
- [ ] Build basic hybrid search engine
- [ ] Create query enhancement mechanisms
- [ ] Add result ranking and combination logic

### Phase 3: Advanced Features (Week 3)
- [ ] Implement graph expansion in Neo4j
- [ ] Add intelligent result filtering
- [ ] Create context assembly for LLM
- [ ] Add search analytics and monitoring

### Phase 4: Integration & Testing (Week 4)
- [ ] End-to-end testing
- [ ] Performance optimization
- [ ] Error handling and recovery
- [ ] Documentation and examples

## 🎯 Success Metrics

### Search Quality Metrics
- **Relevance Score** - User feedback on result quality
- **Coverage** - Percentage of queries returning useful results
- **Response Time** - Average query processing time < 2 seconds

### System Performance Metrics
- **Embedding Generation** - < 100ms per feature/chunk
- **Pinecone Query Time** - < 500ms for top-k search
- **Neo4j Expansion** - < 300ms for graph traversal
- **Overall Search Time** - < 2 seconds end-to-end

### Data Quality Metrics
- **Embedding Coverage** - 100% of Neo4j features have embeddings
- **Metadata Completeness** - All cross-references properly maintained
- **Sync Status** - Neo4j and Pinecone data consistency

## 🛠️ Configuration Files

### Environment Variables
```env
# Pinecone Configuration (FREE TIER)
PINECONE_API_KEY=your_pinecone_api_key
PINECONE_ENVIRONMENT=us-west1-gcp
PINECONE_INDEX_NAME=salesforce-knowledge  # Single combined index

# Embedding Configuration
OPENAI_EMBEDDING_MODEL=text-embedding-3-small
EMBEDDING_BATCH_SIZE=100
EMBEDDING_DIMENSION=1536

# Search Configuration (Optimized for Free Tier)
DEFAULT_TOP_K=10
MAX_GRAPH_EXPANSION_DEPTH=2
SEARCH_TIMEOUT_SECONDS=30
ENABLE_QUERY_CACHING=true  # Important for free tier query limits
```

## 📁 Implementation Files Structure

```
mcp-sf-knowledge/
├── pinecone_integration/
│   ├── __init__.py
│   ├── data_extractor.py      # Neo4j data extraction
│   ├── embedding_generator.py # Embedding creation
│   ├── pinecone_uploader.py   # Upload to Pinecone
│   ├── hybrid_search.py       # Main search engine
│   └── query_enhancer.py      # Query processing
├── upload_to_pinecone.py      # Batch upload script
└── README_Pinecone_Integration.md
```

## 🔄 Data Synchronization Strategy

### Initial Load
1. Extract all features and chunks from Neo4j
2. Generate embeddings in batches
3. Upload to Pinecone with full metadata
4. Verify data integrity and cross-references

### Incremental Updates
1. Monitor Neo4j for new/updated features
2. Generate embeddings for changes only
3. Update/insert in Pinecone
4. Maintain synchronization logs

### Consistency Checks
1. Periodic validation of Neo4j ↔ Pinecone references
2. Embedding freshness monitoring
3. Automated repair of broken links
4. Data quality reporting
