#!/usr/bin/env python3
"""
Batch Process Small Documents
Process the smaller Salesforce documents in the data/salesforce_docs folder
"""

import asyncio
import os
import logging
import time
from pathlib import Path
from typing import List, Dict, Any
from dotenv import load_dotenv

from neo4j_document_processor import Neo4jFeatureProcessor, LLMProvider

# Load environment variables
load_dotenv()

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

async def process_all_documents():
    """Process all documents in the data/salesforce_docs folder"""
    
    # Initialize processor
    processor = Neo4jFeatureProcessor(
        neo4j_uri=os.getenv("NEO4J_URI"),
        neo4j_user=os.getenv("NEO4J_USERNAME", "neo4j"),
        neo4j_password=os.getenv("NEO4J_PASSWORD"),
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        groq_api_key=os.getenv("GROQ_API_KEY")
    )
    
    try:
        # Define document folder
        docs_folder = Path("data/salesforce_docs")
        
        # Find all PDF files
        pdf_files = list(docs_folder.glob("*.pdf"))
        
        if not pdf_files:
            logger.error("❌ No PDF files found in data/salesforce_docs folder")
            return
        
        logger.info(f"🚀 Starting Batch Document Processing")
        logger.info(f"📋 Found {len(pdf_files)} documents to process:")
        for pdf_file in pdf_files:
            logger.info(f"  - {pdf_file.name}")
        
        # Document domain contexts
        domain_contexts = {
            "get_started_with_sales": "salesforce_sales_getting_started",
            "in-app_guidance": "salesforce_guidance_documentation"
        }
        
        # Process each document
        total_start_time = time.time()
        results = []
        
        for i, pdf_file in enumerate(pdf_files, 1):
            logger.info(f"\n{'='*60}")
            logger.info(f"📄 Processing Document {i}/{len(pdf_files)}: {pdf_file.name}")
            logger.info(f"{'='*60}")
            
            doc_start_time = time.time()
            
            # Determine domain context based on filename
            domain_context = "general"
            for key, context in domain_contexts.items():
                if key in pdf_file.name.lower():
                    domain_context = context
                    break
            
            try:
                # Process document
                result = await processor.process_document(
                    file_path=str(pdf_file),
                    llm_provider=LLMProvider.OPENAI,  # Use OpenAI for reliable processing
                    max_pages=None,  # Process all pages for smaller documents
                    domain_context=domain_context
                )
                
                result['document_name'] = pdf_file.name
                result['processing_order'] = i
                result['document_processing_time'] = time.time() - doc_start_time
                results.append(result)
                
                if result.get('success', False):
                    logger.info(f"✅ Successfully processed {pdf_file.name}")
                    logger.info(f"📊 Pages: {result.get('pages_processed', 0)}, "
                              f"Chunks: {result.get('chunks_created', 0)}")
                    logger.info(f"⏱️ Processing time: {result.get('processing_time_seconds', 0):.1f}s")
                else:
                    logger.error(f"❌ Failed to process {pdf_file.name}: {result.get('error', 'Unknown error')}")
                
                # Get statistics after each document
                stats = processor.get_statistics(pdf_file.name)
                if stats:
                    logger.info(f"📈 Neo4j Stats - Pages: {stats.get('pages', 0)}, "
                              f"Chunks: {stats.get('chunks', 0)}, "
                              f"Features: {stats.get('features', 0)}, "
                              f"Relationships: {stats.get('relationships', 0)}")
                
            except Exception as e:
                logger.error(f"❌ Error processing {pdf_file.name}: {e}")
                results.append({
                    'document_name': pdf_file.name,
                    'processing_order': i,
                    'success': False,
                    'error': str(e),
                    'document_processing_time': time.time() - doc_start_time
                })
        
        # Final summary
        total_time = time.time() - total_start_time
        successful_docs = [r for r in results if r.get('success', False)]
        failed_docs = [r for r in results if not r.get('success', False)]
        
        logger.info(f"\n{'='*60}")
        logger.info(f"🎯 BATCH PROCESSING COMPLETE")
        logger.info(f"{'='*60}")
        logger.info(f"📊 Total Documents: {len(pdf_files)}")
        logger.info(f"✅ Successful: {len(successful_docs)}")
        logger.info(f"❌ Failed: {len(failed_docs)}")
        logger.info(f"⏱️ Total Processing Time: {total_time:.1f}s")
        
        if successful_docs:
            total_pages = sum(r.get('pages_processed', 0) for r in successful_docs)
            total_chunks = sum(r.get('chunks_created', 0) for r in successful_docs)
            logger.info(f"📄 Total Pages Processed: {total_pages}")
            logger.info(f"🔧 Total Chunks Created: {total_chunks}")
        
        # Get final global statistics
        global_stats = processor.get_statistics()
        if global_stats:
            logger.info(f"\n🗄️ Final Neo4j Database Statistics:")
            logger.info(f"   📚 Documents: {global_stats.get('total_documents', 0)}")
            logger.info(f"   📄 Pages: {global_stats.get('total_pages', 0)}")
            logger.info(f"   🔧 Chunks: {global_stats.get('total_chunks', 0)}")
            logger.info(f"   🎯 Features: {global_stats.get('total_features', 0)}")
            logger.info(f"   🔗 Relationships: {global_stats.get('total_relationships', 0)}")
        
        if failed_docs:
            logger.info(f"\n❌ Failed Documents:")
            for doc in failed_docs:
                logger.info(f"   - {doc['document_name']}: {doc.get('error', 'Unknown error')}")
        
        logger.info(f"\n🎉 Batch processing completed!")
        
    except Exception as e:
        logger.error(f"❌ Critical error in batch processing: {e}")
        
    finally:
        processor.close()

async def main():
    """Main entry point"""
    await process_all_documents()

if __name__ == "__main__":
    asyncio.run(main())
