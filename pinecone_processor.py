#!/usr/bin/env python3
"""
Pinecone Data Processor
A comprehensive processor for extracting data from Neo4j and uploading to Pinecone 
with embeddings for hybrid semantic search capabilities.

Features:
- Extract features and chunks from Neo4j
- Generate embeddings using OpenAI
- Upload to Pinecone with comprehensive metadata
- Support for both feature and chunk embeddings in single index
- Free tier optimized with single combined index
"""

import asyncio
import json
import logging
import time
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from enum import Enum

# Core libraries
import os
from dotenv import load_dotenv

# Neo4j
from neo4j import GraphDatabase

# OpenAI for embeddings
import openai

# Pinecone
from pinecone import Pinecone, ServerlessSpec

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class EmbeddingType(Enum):
    """Types of embeddings to generate"""
    FEATURE = "feature"
    CHUNK = "chunk"

@dataclass
class FeatureData:
    """Data structure for Neo4j feature"""
    neo4j_feature_id: str
    neo4j_page_id: str
    feature_name: str
    feature_type: str
    description: str
    importance: str
    category: str
    page_number: int
    document_name: str
    domain_context: str
    section_name: str
    chunk_ids: List[str]
    related_features: List[str]

@dataclass
class ChunkData:
    """Data structure for Neo4j chunk"""
    neo4j_chunk_id: str
    neo4j_page_id: str
    neo4j_document_id: str
    chunk_id: str
    content: str
    page_number: int
    document_name: str
    section_name: str
    chunk_size: int
    associated_features: List[str]
    feature_importance_levels: List[str]
    domain_context: str

@dataclass
class PineconeVector:
    """Pinecone vector with metadata"""
    id: str
    values: List[float]
    metadata: Dict[str, Any]

class PineconeProcessor:
    """Main processor for Neo4j to Pinecone data pipeline"""
    
    def __init__(self, neo4j_uri: str, neo4j_user: str, neo4j_password: str,
                 openai_api_key: str, pinecone_api_key: str, 
                 pinecone_index_name: str):
        
        # Initialize Neo4j connection
        self.neo4j_driver = GraphDatabase.driver(
            neo4j_uri,
            auth=(neo4j_user, neo4j_password),
            connection_timeout=30,
            max_connection_lifetime=1800,
            keep_alive=True
        )
        
        # Initialize OpenAI client
        self.openai_client = openai.OpenAI(api_key=openai_api_key)
        
        # Initialize Pinecone
        self.pinecone_api_key = pinecone_api_key
        self.pinecone_index_name = pinecone_index_name
        self.pinecone_client = None
        self.pinecone_index = None
        
        # Configuration
        self.embedding_model = "text-embedding-3-small"
        self.embedding_dimension = 1536
        self.batch_size = 100
        
        logger.info(f"Pinecone Processor initialized with index: {pinecone_index_name}")
    
    async def initialize_pinecone(self, environment: str = "us-west1-gcp"):
        """Initialize Pinecone connection and create index if needed"""
        try:
            # Initialize Pinecone client
            self.pinecone_client = Pinecone(api_key=self.pinecone_api_key)
            
            # Check if index exists, create if not
            existing_indexes = self.pinecone_client.list_indexes()
            index_names = [idx.name for idx in existing_indexes.indexes]
            
            if self.pinecone_index_name not in index_names:
                logger.info(f"Creating Pinecone index: {self.pinecone_index_name}")
                self.pinecone_client.create_index(
                    name=self.pinecone_index_name,
                    dimension=self.embedding_dimension,
                    metric="cosine",
                    spec=ServerlessSpec(
                        cloud="aws",
                        region="us-west-2"
                    )
                )
                logger.info("✅ Pinecone index created successfully")
            else:
                logger.info(f"✅ Pinecone index '{self.pinecone_index_name}' already exists")
            
            # Connect to index
            self.pinecone_index = self.pinecone_client.Index(self.pinecone_index_name)
            
            # Get index stats
            stats = self.pinecone_index.describe_index_stats()
            logger.info(f"📊 Index stats: {stats['total_vector_count']} vectors")
            
            return True
            
        except Exception as e:
            logger.error(f"❌ Error initializing Pinecone: {e}")
            return False
    
    async def extract_features_from_neo4j(self) -> List[FeatureData]:
        """Extract all features from Neo4j with relationships"""
        logger.info("📤 Extracting features from Neo4j...")
        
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
        ORDER BY f.document, f.source_page, f.name
        """
        
        features = []
        
        try:
            with self.neo4j_driver.session() as session:
                results = session.run(query)
                
                for record in results:
                    feature = FeatureData(
                        neo4j_feature_id=str(record['neo4j_feature_id']),
                        neo4j_page_id=str(record['neo4j_page_id']) if record['neo4j_page_id'] else "",
                        feature_name=record['feature_name'] or "",
                        feature_type=record['feature_type'] or "",
                        description=record['description'] or "",
                        importance=record['importance'] or "medium",
                        category=record['category'] or "",
                        page_number=record['page_number'] or 0,
                        document_name=record['document_name'] or "",
                        domain_context=record['domain_context'] or "",
                        section_name=record['section_name'] or "",
                        chunk_ids=record['chunk_ids'] or [],
                        related_features=record['related_features'] or []
                    )
                    features.append(feature)
                
                logger.info(f"✅ Extracted {len(features)} features from Neo4j")
                return features
                
        except Exception as e:
            logger.error(f"❌ Error extracting features from Neo4j: {e}")
            return []
    
    async def extract_chunks_from_neo4j(self) -> List[ChunkData]:
        """Extract all chunks from Neo4j with associated features"""
        logger.info("📤 Extracting chunks from Neo4j...")
        
        query = """
        MATCH (c:DocumentChunk)
        OPTIONAL MATCH (c)<-[:SUPPORTED_BY_CHUNK]-(f:Feature)
        OPTIONAL MATCH (c)-[:HAS_CHUNK]-(p:Page)
        OPTIONAL MATCH (c)-[:CONTAINS_CHUNK]-(d:Document)
        
        RETURN c.chunk_id as chunk_id,
               c.content as content,
               c.page_number as page_number,
               c.source_file as document_name,
               c.section_name as section_name,
               c.chunk_size as chunk_size,
               
               collect(DISTINCT f.name) as associated_features,
               collect(DISTINCT f.importance) as feature_importance_levels,
               
               id(c) as neo4j_chunk_id,
               id(p) as neo4j_page_id,
               id(d) as neo4j_document_id,
               
               COALESCE(f.domain_context, d.name, 'general') as domain_context
        ORDER BY c.source_file, c.page_number, c.chunk_id
        """
        
        chunks = []
        
        try:
            with self.neo4j_driver.session() as session:
                results = session.run(query)
                
                for record in results:
                    chunk = ChunkData(
                        neo4j_chunk_id=str(record['neo4j_chunk_id']),
                        neo4j_page_id=str(record['neo4j_page_id']) if record['neo4j_page_id'] else "",
                        neo4j_document_id=str(record['neo4j_document_id']) if record['neo4j_document_id'] else "",
                        chunk_id=record['chunk_id'] or "",
                        content=record['content'] or "",
                        page_number=record['page_number'] or 0,
                        document_name=record['document_name'] or "",
                        section_name=record['section_name'] or "",
                        chunk_size=record['chunk_size'] or 0,
                        associated_features=record['associated_features'] or [],
                        feature_importance_levels=record['feature_importance_levels'] or [],
                        domain_context=record['domain_context'] or "general"
                    )
                    chunks.append(chunk)
                
                logger.info(f"✅ Extracted {len(chunks)} chunks from Neo4j")
                return chunks
                
        except Exception as e:
            logger.error(f"❌ Error extracting chunks from Neo4j: {e}")
            return []
    
    def create_feature_embedding_text(self, feature: FeatureData) -> str:
        """Create comprehensive text for feature embedding"""
        parts = [
            f"Feature: {feature.feature_name}",
            f"Type: {feature.feature_type}",
            f"Description: {feature.description}",
            f"Category: {feature.category}",
            f"Importance: {feature.importance}",
            f"Document: {feature.document_name}",
            f"Context: {feature.domain_context}",
            f"Section: {feature.section_name}"
        ]
        
        # Add related features for context
        if feature.related_features:
            parts.append(f"Related to: {', '.join(feature.related_features[:3])}")
        
        return " | ".join(filter(None, parts))
    
    def create_chunk_embedding_text(self, chunk: ChunkData) -> str:
        """Create comprehensive text for chunk embedding"""
        # Limit content to avoid token limits
        content_preview = chunk.content[:800] if chunk.content else ""
        
        parts = [
            f"Content: {content_preview}",
            f"Document: {chunk.document_name}",
            f"Page: {chunk.page_number}",
            f"Section: {chunk.section_name}",
            f"Context: {chunk.domain_context}"
        ]
        
        # Add feature context if available
        if chunk.associated_features:
            parts.append(f"Features: {', '.join(chunk.associated_features[:3])}")
        
        return " | ".join(filter(None, parts))
    
    def generate_embeddings_batch(self, texts: List[str]) -> List[List[float]]:
        """Generate embeddings using OpenAI in batch"""
        try:
            logger.info(f"   🔄 Generating embeddings for {len(texts)} texts...")
            response = self.openai_client.embeddings.create(
                model=self.embedding_model,
                input=texts
            )
            embeddings = [embedding.embedding for embedding in response.data]
            logger.info(f"   ✅ Generated {len(embeddings)} embeddings successfully")
            return embeddings
            
        except Exception as e:
            logger.error(f"❌ Error generating embeddings: {e}")
            return []
    
    def create_feature_metadata(self, feature: FeatureData) -> Dict[str, Any]:
        """Create metadata for feature vector (optimized for free tier)"""
        return {
            "embedding_source": "feature",
            "neo4j_feature_id": feature.neo4j_feature_id,
            "neo4j_page_id": feature.neo4j_page_id,
            "feature_name": feature.feature_name[:100],  # Limit length for metadata
            "feature_type": feature.feature_type,
            "feature_importance": feature.importance,
            "feature_category": feature.category,
            "document_name": feature.document_name,
            "page_number": feature.page_number,
            "domain_context": feature.domain_context,
            "section_name": feature.section_name[:50],  # Limit length
            "chunk_count": len(feature.chunk_ids),
            "related_count": len(feature.related_features),
            "created_at": datetime.utcnow().isoformat()
        }
    
    def create_chunk_metadata(self, chunk: ChunkData) -> Dict[str, Any]:
        """Create metadata for chunk vector (optimized for free tier)"""
        return {
            "embedding_source": "chunk",
            "neo4j_chunk_id": chunk.neo4j_chunk_id,
            "neo4j_page_id": chunk.neo4j_page_id,
            "neo4j_document_id": chunk.neo4j_document_id,
            "chunk_content_preview": chunk.content[:150] if chunk.content else "",
            "chunk_size": chunk.chunk_size,
            "document_name": chunk.document_name,
            "page_number": chunk.page_number,
            "section_name": chunk.section_name[:50],  # Limit length
            "domain_context": chunk.domain_context,
            "feature_count": len(chunk.associated_features),
            "has_high_importance_features": any(
                imp == 'high' for imp in chunk.feature_importance_levels
            ),
            "created_at": datetime.utcnow().isoformat()
        }
    
    async def upload_features_to_pinecone(self, features_data: List[FeatureData]) -> bool:
        """Upload feature embeddings to Pinecone"""
        if not features_data:
            logger.warning("⚠️ No features to upload")
            return True
        
        logger.info(f"🔢 Generating embeddings for {len(features_data)} features...")
        
        try:
            # Create embedding texts
            embedding_texts = [self.create_feature_embedding_text(feature) for feature in features_data]
            
            # Generate embeddings in batches
            all_embeddings = []
            for i in range(0, len(embedding_texts), self.batch_size):
                batch_texts = embedding_texts[i:i + self.batch_size]
                batch_embeddings = self.generate_embeddings_batch(batch_texts)
                all_embeddings.extend(batch_embeddings)
                logger.info(f"   Generated embeddings for batch {i//self.batch_size + 1}/{(len(embedding_texts) + self.batch_size - 1)//self.batch_size}")
            
            # Create vectors for Pinecone
            vectors = []
            for feature, embedding in zip(features_data, all_embeddings):
                if embedding:  # Only add if embedding generation succeeded
                    vector_id = f"feature_{feature.document_name}_{feature.page_number}_{abs(hash(feature.feature_name)) % 100000}"
                    vector = PineconeVector(
                        id=vector_id,
                        values=embedding,
                        metadata=self.create_feature_metadata(feature)
                    )
                    vectors.append(vector)
            
            # Upload to Pinecone in batches
            logger.info(f"⬆️ Uploading {len(vectors)} feature vectors to Pinecone...")
            for i in range(0, len(vectors), self.batch_size):
                batch = vectors[i:i + self.batch_size]
                pinecone_vectors = [
                    {
                        "id": v.id,
                        "values": v.values,
                        "metadata": v.metadata
                    }
                    for v in batch
                ]
                
                self.pinecone_index.upsert(vectors=pinecone_vectors)
                logger.info(f"   Uploaded feature batch {i//self.batch_size + 1}/{(len(vectors) + self.batch_size - 1)//self.batch_size}")
                
                # Small delay to avoid rate limits
                time.sleep(0.1)
            
            logger.info(f"✅ Successfully uploaded {len(vectors)} features to Pinecone")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error uploading features to Pinecone: {e}")
            return False
    
    async def upload_chunks_to_pinecone(self, chunks_data: List[ChunkData]) -> bool:
        """Upload chunk embeddings to Pinecone"""
        if not chunks_data:
            logger.warning("⚠️ No chunks to upload")
            return True
        
        logger.info(f"🔢 Generating embeddings for {len(chunks_data)} chunks...")
        
        try:
            # Create embedding texts
            embedding_texts = [self.create_chunk_embedding_text(chunk) for chunk in chunks_data]
            
            # Generate embeddings in batches
            all_embeddings = []
            for i in range(0, len(embedding_texts), self.batch_size):
                batch_texts = embedding_texts[i:i + self.batch_size]
                batch_embeddings = self.generate_embeddings_batch(batch_texts)
                all_embeddings.extend(batch_embeddings)
                logger.info(f"   Generated embeddings for batch {i//self.batch_size + 1}/{(len(embedding_texts) + self.batch_size - 1)//self.batch_size}")
            
            # Create vectors for Pinecone
            vectors = []
            for chunk, embedding in zip(chunks_data, all_embeddings):
                if embedding:  # Only add if embedding generation succeeded
                    # Extract chunk number from chunk_id for unique identification
                    chunk_suffix = chunk.chunk_id.split('_')[-1] if '_' in chunk.chunk_id else str(abs(hash(chunk.chunk_id)) % 1000)
                    vector_id = f"chunk_{chunk.document_name}_{chunk.page_number}_{chunk_suffix}"
                    
                    vector = PineconeVector(
                        id=vector_id,
                        values=embedding,
                        metadata=self.create_chunk_metadata(chunk)
                    )
                    vectors.append(vector)
            
            # Upload to Pinecone in batches
            logger.info(f"⬆️ Uploading {len(vectors)} chunk vectors to Pinecone...")
            for i in range(0, len(vectors), self.batch_size):
                batch = vectors[i:i + self.batch_size]
                pinecone_vectors = [
                    {
                        "id": v.id,
                        "values": v.values,
                        "metadata": v.metadata
                    }
                    for v in batch
                ]
                
                self.pinecone_index.upsert(vectors=pinecone_vectors)
                logger.info(f"   Uploaded chunk batch {i//self.batch_size + 1}/{(len(vectors) + self.batch_size - 1)//self.batch_size}")
                
                # Small delay to avoid rate limits
                time.sleep(0.1)
            
            logger.info(f"✅ Successfully uploaded {len(vectors)} chunks to Pinecone")
            return True
            
        except Exception as e:
            logger.error(f"❌ Error uploading chunks to Pinecone: {e}")
            return False
    
    async def process_all_data(self) -> Dict[str, Any]:
        """Main method to process all Neo4j data and upload to Pinecone"""
        start_time = time.time()
        logger.info("🚀 Starting Neo4j to Pinecone data processing...")
        
        try:
            # Initialize Pinecone
            pinecone_success = await self.initialize_pinecone()
            if not pinecone_success:
                return {"success": False, "error": "Failed to initialize Pinecone"}
            
            # Extract data from Neo4j
            features_data = await self.extract_features_from_neo4j()
            chunks_data = await self.extract_chunks_from_neo4j()
            
            if not features_data and not chunks_data:
                return {
                    "success": False, 
                    "error": "No data found in Neo4j to process"
                }
            
            # Upload features to Pinecone
            features_success = await self.upload_features_to_pinecone(features_data)
            
            # Upload chunks to Pinecone
            chunks_success = await self.upload_chunks_to_pinecone(chunks_data)
            
            # Get final statistics
            final_stats = self.get_pinecone_statistics()
            
            processing_time = time.time() - start_time
            
            result = {
                "success": features_success and chunks_success,
                "features_processed": len(features_data),
                "chunks_processed": len(chunks_data),
                "total_vectors_uploaded": len(features_data) + len(chunks_data),
                "features_upload_success": features_success,
                "chunks_upload_success": chunks_success,
                "processing_time_seconds": round(processing_time, 2),
                "pinecone_stats": final_stats
            }
            
            if result["success"]:
                logger.info("🎉 Neo4j to Pinecone processing completed successfully!")
            else:
                logger.error("❌ Processing completed with errors")
            
            return result
            
        except Exception as e:
            logger.error(f"❌ Critical error in processing: {e}")
            return {"success": False, "error": str(e)}
    
    def get_pinecone_statistics(self) -> Dict[str, Any]:
        """Get current Pinecone index statistics"""
        try:
            if self.pinecone_index:
                stats = self.pinecone_index.describe_index_stats()
                return {
                    "total_vectors": stats.get('total_vector_count', 0),
                    "dimension": stats.get('dimension', 0),
                    "index_fullness": stats.get('index_fullness', 0),
                    "namespaces": stats.get('namespaces', {})
                }
            else:
                return {"error": "Pinecone index not initialized"}
                
        except Exception as e:
            logger.error(f"❌ Error getting Pinecone statistics: {e}")
            return {"error": str(e)}
    
    def close(self):
        """Close connections"""
        if self.neo4j_driver:
            self.neo4j_driver.close()
            logger.info("Neo4j connection closed")


# Example usage and testing
if __name__ == "__main__":
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    async def main():
        # Initialize processor with environment variables
        processor = PineconeProcessor(
            neo4j_uri=os.getenv("NEO4J_URI"),
            neo4j_user=os.getenv("NEO4J_USERNAME", "neo4j"),
            neo4j_password=os.getenv("NEO4J_PASSWORD"),
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            pinecone_api_key=os.getenv("PINECONE_API_KEY"),
            pinecone_index_name=os.getenv("PINECONE_INDEX_NAME", "salesforce-knowledge")
        )
        
        try:
            # Process all data
            result = await processor.process_all_data()
            
            print("\n" + "="*60)
            print("🎯 PINECONE PROCESSING RESULTS")
            print("="*60)
            print(f"✅ Success: {result.get('success', False)}")
            print(f"📊 Features Processed: {result.get('features_processed', 0)}")
            print(f"📊 Chunks Processed: {result.get('chunks_processed', 0)}")
            print(f"📊 Total Vectors: {result.get('total_vectors_uploaded', 0)}")
            print(f"⏱️ Processing Time: {result.get('processing_time_seconds', 0):.1f}s")
            
            if result.get('pinecone_stats'):
                stats = result['pinecone_stats']
                print(f"\n🗄️ Pinecone Index Statistics:")
                print(f"   Total Vectors: {stats.get('total_vectors', 0)}")
                print(f"   Dimension: {stats.get('dimension', 0)}")
                print(f"   Index Fullness: {stats.get('index_fullness', 0):.2%}")
            
            if not result.get('success'):
                print(f"❌ Error: {result.get('error', 'Unknown error')}")
            
        finally:
            processor.close()
    
    # Run the processing
    asyncio.run(main())
