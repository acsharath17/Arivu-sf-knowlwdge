#!/usr/bin/env python3
"""
Resume Neo4j processing from feature extraction phase
This script continues processing when the connection was lost during feature extraction
"""

import asyncio
import logging
import os
import json
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Import our processor
from neo4j_document_processor import Neo4jFeatureProcessor, LLMProvider

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

async def resume_feature_extraction():
    """Resume feature extraction for already stored document"""
    logger.info("🔄 Resuming Neo4j Document Feature Extraction")
    
    # Initialize processor with connection retry
    processor = Neo4jFeatureProcessor(
        neo4j_uri=os.getenv("NEO4J_URI"),
        neo4j_user=os.getenv("NEO4J_USERNAME"),
        neo4j_password=os.getenv("NEO4J_PASSWORD"),
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        groq_api_key=os.getenv("GROQ_API_KEY")
    )
    
    try:
        # Check current status
        document_name = "salesforce_cpq_7-31-2025.pdf"
        stats = processor.get_statistics(document_name)
        
        logger.info("📊 Current Neo4j Status:")
        logger.info(json.dumps(stats, indent=2))
        
        if stats.get('chunks', 0) > 0:
            logger.info("✅ Document structure already exists - resuming feature extraction")
            
            # Get stored chunks to resume processing
            with processor.driver.session() as session:
                chunks_query = """
                MATCH (d:Document {name: $document_name})-[:CONTAINS_CHUNK]->(c:DocumentChunk)
                RETURN c.chunk_id as chunk_id, c.content as content, 
                       c.page_number as page_number, c.section_name as section_name,
                       c.source_file as source_file
                ORDER BY c.page_number
                """
                
                results = session.run(chunks_query, document_name=document_name)
                
                # Reconstruct chunks from stored data
                from neo4j_document_processor import DocumentChunk
                chunks = []
                for record in results:
                    chunks.append(DocumentChunk(
                        chunk_id=record['chunk_id'],
                        content=record['content'],
                        page_number=record['page_number'],
                        section_name=record['section_name'],
                        source_file=record['source_file'],
                        metadata={}
                    ))
                
                logger.info(f"📝 Retrieved {len(chunks)} chunks for processing")
                
                # Resume feature extraction with smaller batches and connection recovery
                success = await processor._extract_and_store_features_with_recovery(
                    chunks, LLMProvider.OPENAI, "salesforce_cpq"
                )
                
                if success:
                    # Create relationships
                    logger.info("🔗 Creating feature relationships...")
                    relationships_success = await processor._create_feature_relationships(document_name)
                    
                    # Final statistics
                    final_stats = processor.get_statistics(document_name)
                    logger.info("\n🎉 FINAL STATISTICS:")
                    logger.info(json.dumps(final_stats, indent=2))
                    
                    return success and relationships_success
                else:
                    logger.error("❌ Feature extraction failed")
                    return False
        else:
            logger.error("❌ No document structure found - need to restart full processing")
            return False
            
    except Exception as e:
        logger.error(f"❌ Resume failed with error: {e}")
        return False
    
    finally:
        processor.close()

if __name__ == "__main__":
    print("🔄 Resuming Neo4j Document Processing...")
    success = asyncio.run(resume_feature_extraction())
    
    if success:
        print("\n🎊 RESUME SUCCESSFUL!")
        print("✅ Feature extraction completed")
        print("✅ Relationships created")
        print("🚀 Neo4j knowledge graph is ready!")
    else:
        print("\n❌ Resume failed - may need full reprocessing")
