# Pinecone Data Upload Implementation - Phase 1 Only

## 🎯 **FOCUSED SCOPE: Data Upload to Neo4j & Pinecone**

This implementation focuses **exclusively** on:
1. ✅ Processing documents and loading to Neo4j (ALREADY DONE)
2. ✅ Extracting data from Neo4j 
3. ✅ Generating embeddings
4. ✅ Uploading to Pinecone with proper metadata

**OUT OF SCOPE (for now):**
- ❌ Search functionality
- ❌ Query processing
- ❌ LLM integration
- ❌ API endpoints

## 📊 **Current Data Scale**

Based on your processed documents:
```python
current_scale = {
    "documents": 2,
    "pages": 28, 
    "chunks": 58,
    "features": 145,
    "total_pinecone_vectors": 203  # 145 features + 58 chunks
}

# Well within free tier limits (1M vectors)
```

## 🆓 **Free Tier Optimized Architecture**

### Single Index Structure
```python
# SINGLE Pinecone Index: "salesforce-knowledge"
{
    "max_vectors": 1_000_000,  # Free tier limit
    "current_usage": 203,      # Your current data
    "available_capacity": "999,797 vectors remaining"
}
```

### Vector Distribution
```python
pinecone_data_structure = {
    "feature_vectors": 145,    # One per Neo4j feature
    "chunk_vectors": 58,       # One per Neo4j chunk  
    "total_vectors": 203,
    "metadata_per_vector": "< 2KB (well under 40KB limit)"
}
```

## 🔧 **Implementation Components**

### 1. Data Extractor (Neo4j → Python)
```python
# pinecone_integration/data_extractor.py
class Neo4jDataExtractor:
    def __init__(self, neo4j_driver):
        self.driver = neo4j_driver
    
    async def extract_all_features(self) -> List[Dict]:
        """Extract all features with metadata for embedding"""
        query = """
        MATCH (f:Feature)
        OPTIONAL MATCH (f)-[:FOUND_ON_PAGE]->(p:Page)
        OPTIONAL MATCH (f)-[:SUPPORTED_BY_CHUNK]->(c:DocumentChunk)
        
        RETURN 
            f.name as feature_name,
            f.type as feature_type,
            f.description as description,
            f.importance as importance,
            f.category as category,
            f.source_page as page_number,
            f.document as document_name,
            f.domain_context as domain_context,
            p.section_name as section_name,
            collect(DISTINCT c.chunk_id) as chunk_ids,
            id(f) as neo4j_feature_id,
            id(p) as neo4j_page_id
        """
        
        with self.driver.session() as session:
            result = session.run(query)
            return [dict(record) for record in result]
    
    async def extract_all_chunks(self) -> List[Dict]:
        """Extract all chunks with associated features"""
        query = """
        MATCH (c:DocumentChunk)
        OPTIONAL MATCH (c)<-[:SUPPORTED_BY_CHUNK]-(f:Feature)
        OPTIONAL MATCH (c)-[:BELONGS_TO]->(p:Page)
        
        RETURN 
            c.chunk_id as chunk_id,
            c.content as content,
            c.page_number as page_number,
            c.source_file as document_name,
            c.section_name as section_name,
            c.chunk_size as chunk_size,
            collect(DISTINCT f.name) as associated_features,
            collect(DISTINCT f.importance) as feature_importance_levels,
            id(c) as neo4j_chunk_id,
            id(p) as neo4j_page_id
        """
        
        with self.driver.session() as session:
            result = session.run(query)
            return [dict(record) for record in result]
```

### 2. Embedding Generator (Text → Vectors)
```python
# pinecone_integration/embedding_generator.py
class EmbeddingGenerator:
    def __init__(self, openai_api_key: str):
        self.client = openai.OpenAI(api_key=openai_api_key)
    
    def create_feature_text(self, feature: Dict) -> str:
        """Create comprehensive text for feature embedding"""
        parts = [
            f"Feature: {feature['feature_name']}",
            f"Type: {feature['feature_type']}",
            f"Description: {feature['description']}",
            f"Category: {feature['category']}",
            f"Importance: {feature['importance']}",
            f"Document: {feature['document_name']}",
            f"Context: {feature['domain_context']}"
        ]
        return " | ".join(filter(None, parts))
    
    def create_chunk_text(self, chunk: Dict) -> str:
        """Create comprehensive text for chunk embedding"""
        parts = [
            f"Content: {chunk['content'][:500]}",  # Limit content length
            f"Document: {chunk['document_name']}",
            f"Page: {chunk['page_number']}",
            f"Section: {chunk.get('section_name', '')}"
        ]
        
        if chunk.get('associated_features'):
            parts.append(f"Features: {', '.join(chunk['associated_features'][:3])}")
        
        return " | ".join(filter(None, parts))
    
    async def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings in batch using OpenAI"""
        response = await self.client.embeddings.create(
            model="text-embedding-3-small",  # 1536 dimensions
            input=texts
        )
        return [embedding.embedding for embedding in response.data]
```

### 3. Pinecone Uploader (Vectors → Pinecone)
```python
# pinecone_integration/pinecone_uploader.py
import pinecone

class PineconeUploader:
    def __init__(self, api_key: str, environment: str, index_name: str):
        pinecone.init(api_key=api_key, environment=environment)
        self.index = pinecone.Index(index_name)
    
    def create_feature_metadata(self, feature: Dict) -> Dict:
        """Create metadata for feature vector (under 40KB limit)"""
        return {
            "embedding_source": "feature",
            "neo4j_feature_id": str(feature['neo4j_feature_id']),
            "neo4j_page_id": str(feature.get('neo4j_page_id', '')),
            "feature_name": feature['feature_name'][:100],  # Limit length
            "feature_type": feature['feature_type'],
            "feature_importance": feature['importance'],
            "feature_category": feature['category'],
            "document_name": feature['document_name'],
            "page_number": feature['page_number'],
            "domain_context": feature['domain_context'],
            "created_at": datetime.utcnow().isoformat()
        }
    
    def create_chunk_metadata(self, chunk: Dict) -> Dict:
        """Create metadata for chunk vector (under 40KB limit)"""
        return {
            "embedding_source": "chunk",
            "neo4j_chunk_id": str(chunk['neo4j_chunk_id']),
            "neo4j_page_id": str(chunk.get('neo4j_page_id', '')),
            "chunk_content_preview": chunk['content'][:150],  # First 150 chars
            "chunk_size": chunk['chunk_size'],
            "document_name": chunk['document_name'],
            "page_number": chunk['page_number'],
            "feature_count": len(chunk.get('associated_features', [])),
            "has_high_importance_features": any(
                imp == 'high' for imp in chunk.get('feature_importance_levels', [])
            ),
            "created_at": datetime.utcnow().isoformat()
        }
    
    async def upload_features(self, features_data: List[Dict], 
                            embeddings: List[List[float]]):
        """Upload feature embeddings to Pinecone"""
        vectors = []
        
        for feature, embedding in zip(features_data, embeddings):
            vector = {
                "id": f"feature_{feature['document_name']}_{feature['page_number']}_{hash(feature['feature_name']) % 100000}",
                "values": embedding,
                "metadata": self.create_feature_metadata(feature)
            }
            vectors.append(vector)
        
        # Upload in batches of 100
        batch_size = 100
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]
            self.index.upsert(vectors=batch)
            print(f"Uploaded feature batch {i//batch_size + 1}/{(len(vectors) + batch_size - 1)//batch_size}")
    
    async def upload_chunks(self, chunks_data: List[Dict], 
                          embeddings: List[List[float]]):
        """Upload chunk embeddings to Pinecone"""
        vectors = []
        
        for chunk, embedding in zip(chunks_data, embeddings):
            vector = {
                "id": f"chunk_{chunk['document_name']}_{chunk['page_number']}_{chunk['chunk_id'].split('_')[-1]}",
                "values": embedding,
                "metadata": self.create_chunk_metadata(chunk)  
            }
            vectors.append(vector)
        
        # Upload in batches of 100
        batch_size = 100
        for i in range(0, len(vectors), batch_size):
            batch = vectors[i:i + batch_size]
            self.index.upsert(vectors=batch)
            print(f"Uploaded chunk batch {i//batch_size + 1}/{(len(vectors) + batch_size - 1)//batch_size}")
```

### 4. Main Upload Script
```python
# upload_to_pinecone.py
import asyncio
import os
from dotenv import load_dotenv
from neo4j import GraphDatabase
import pinecone

from pinecone_integration.data_extractor import Neo4jDataExtractor
from pinecone_integration.embedding_generator import EmbeddingGenerator
from pinecone_integration.pinecone_uploader import PineconeUploader

load_dotenv()

async def main():
    print("🚀 Starting Pinecone Data Upload Process")
    
    # 1. Initialize connections
    neo4j_driver = GraphDatabase.driver(
        os.getenv("NEO4J_URI"),
        auth=(os.getenv("NEO4J_USERNAME"), os.getenv("NEO4J_PASSWORD"))
    )
    
    # 2. Setup Pinecone index (one-time setup)
    pinecone.init(
        api_key=os.getenv("PINECONE_API_KEY"),
        environment=os.getenv("PINECONE_ENVIRONMENT")
    )
    
    index_name = "salesforce-knowledge"
    if index_name not in pinecone.list_indexes():
        print(f"📊 Creating Pinecone index: {index_name}")
        pinecone.create_index(
            name=index_name,
            dimension=1536,
            metric="cosine",
            pod_type="starter"  # Free tier
        )
        print("✅ Index created successfully")
    
    # 3. Initialize components
    extractor = Neo4jDataExtractor(neo4j_driver)
    generator = EmbeddingGenerator(os.getenv("OPENAI_API_KEY"))
    uploader = PineconeUploader(
        os.getenv("PINECONE_API_KEY"),
        os.getenv("PINECONE_ENVIRONMENT"),
        index_name
    )
    
    try:
        # 4. Extract features from Neo4j
        print("📤 Extracting features from Neo4j...")
        features_data = await extractor.extract_all_features()
        print(f"✅ Extracted {len(features_data)} features")
        
        # 5. Generate feature embeddings
        print("🔢 Generating feature embeddings...")
        feature_texts = [generator.create_feature_text(f) for f in features_data]
        feature_embeddings = await generator.generate_embeddings_batch(feature_texts)
        print(f"✅ Generated {len(feature_embeddings)} feature embeddings")
        
        # 6. Upload features to Pinecone
        print("⬆️ Uploading features to Pinecone...")
        await uploader.upload_features(features_data, feature_embeddings)
        print("✅ Features uploaded successfully")
        
        # 7. Extract chunks from Neo4j
        print("📤 Extracting chunks from Neo4j...")
        chunks_data = await extractor.extract_all_chunks()
        print(f"✅ Extracted {len(chunks_data)} chunks")
        
        # 8. Generate chunk embeddings
        print("🔢 Generating chunk embeddings...")
        chunk_texts = [generator.create_chunk_text(c) for c in chunks_data]
        chunk_embeddings = await generator.generate_embeddings_batch(chunk_texts)
        print(f"✅ Generated {len(chunk_embeddings)} chunk embeddings")
        
        # 9. Upload chunks to Pinecone
        print("⬆️ Uploading chunks to Pinecone...")
        await uploader.upload_chunks(chunks_data, chunk_embeddings)
        print("✅ Chunks uploaded successfully")
        
        # 10. Verify upload
        index_stats = pinecone.Index(index_name).describe_index_stats()
        print(f"\n📊 Final Pinecone Index Stats:")
        print(f"   Total Vectors: {index_stats['total_vector_count']}")
        print(f"   Features: {len(features_data)}")
        print(f"   Chunks: {len(chunks_data)}")
        print(f"   Index Utilization: {index_stats['total_vector_count']}/1,000,000 ({index_stats['total_vector_count']/10000:.2f}%)")
        
        print("\n🎉 Pinecone upload completed successfully!")
        
    except Exception as e:
        print(f"❌ Error during upload: {e}")
        
    finally:
        neo4j_driver.close()

if __name__ == "__main__":
    asyncio.run(main())
```

## 📋 **Implementation Checklist**

### Phase 1: Setup (30 minutes)
- [ ] Create Pinecone account and get API key
- [ ] Add Pinecone credentials to `.env` file
- [ ] Install Pinecone Python client: `pip install pinecone-client`
- [ ] Create folder structure: `pinecone_integration/`

### Phase 2: Implementation (2 hours)
- [ ] Create `data_extractor.py` - Extract from Neo4j
- [ ] Create `embedding_generator.py` - Generate embeddings
- [ ] Create `pinecone_uploader.py` - Upload to Pinecone
- [ ] Create `upload_to_pinecone.py` - Main script

### Phase 3: Execution (30 minutes)
- [ ] Run the upload script
- [ ] Verify data in Pinecone dashboard
- [ ] Check vector counts and metadata

### Phase 4: Validation (15 minutes)
- [ ] Confirm all 145 features uploaded
- [ ] Confirm all 58 chunks uploaded  
- [ ] Verify metadata completeness
- [ ] Check cross-references work

## 💰 **Cost Estimation**

### OpenAI Embedding Costs
```python
cost_calculation = {
    "total_texts": 203,  # 145 features + 58 chunks
    "avg_tokens_per_text": 100,  # Conservative estimate
    "total_tokens": 203 * 100,
    "cost_per_1k_tokens": 0.00002,  # text-embedding-3-small
    "total_cost": (203 * 100 / 1000) * 0.00002,
    "estimated_cost": "$0.0004"  # Less than $0.001
}
```

### Pinecone Costs
```python
pinecone_costs = {
    "free_tier": "No cost for first 1M vectors",
    "your_usage": "203 vectors",
    "cost": "$0.00"
}
```

**Total Implementation Cost: ~$0.001** 🎉

Would you like me to start implementing this data upload pipeline?
