#!/usr/bin/env python3
"""
Batch Document Processor for Neo4j
Processes all documents in the data folder with enhanced connection management
"""

import asyncio
import logging
import os
import json
from pathlib import Path
from dotenv import load_dotenv
import glob

# Load environment variables
load_dotenv()

# Import our processor
from neo4j_document_processor import Neo4jFeatureProcessor, LLMProvider

# Configure logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

async def process_all_documents():
    """Process all documents in the data folder"""
    logger.info("🚀 Starting Batch Document Processing")
    
    # Initialize processor with environment variables
    processor = Neo4jFeatureProcessor(
        neo4j_uri=os.getenv("NEO4J_URI"),
        neo4j_user=os.getenv("NEO4J_USERNAME", "neo4j"),
        neo4j_password=os.getenv("NEO4J_PASSWORD"),
        openai_api_key=os.getenv("OPENAI_API_KEY"),
        groq_api_key=os.getenv("GROQ_API_KEY")
    )
    
    # Find all documents in data folder
    data_folder = "data/salesforce_docs"
    document_patterns = ["*.pdf", "*.txt", "*.md", "*.docx"]
    
    all_documents = []
    for pattern in document_patterns:
        files = glob.glob(os.path.join(data_folder, pattern))
        all_documents.extend(files)
    
    if not all_documents:
        logger.error(f"❌ No documents found in {data_folder}")
        return
    
    logger.info(f"📋 Found {len(all_documents)} documents to process:")
    for doc in all_documents:
        logger.info(f"  - {Path(doc).name}")
    
    # Process each document
    results = []
    
    try:
        for i, doc_path in enumerate(all_documents, 1):
            doc_name = Path(doc_path).name
            logger.info(f"\n{'='*60}")
            logger.info(f"📄 Processing Document {i}/{len(all_documents)}: {doc_name}")
            logger.info(f"{'='*60}")
            
            # Determine domain context based on filename
            if "billing" in doc_name.lower():
                domain_context = "salesforce_billing"
            elif "cpq" in doc_name.lower():
                domain_context = "salesforce_cpq"
            else:
                domain_context = "salesforce_documentation"
            
            try:
                # Process the document
                result = await processor.process_document(
                    file_path=doc_path,
                    llm_provider=LLMProvider.OPENAI,  # Using OpenAI for consistency
                    max_pages=None,  # Process all pages
                    domain_context=domain_context
                )
                
                results.append({
                    "document": doc_name,
                    "result": result
                })
                
                logger.info(f"✅ Completed {doc_name}")
                logger.info(f"📊 Result Summary: {json.dumps(result, indent=2)}")
                
                # Get and display statistics
                stats = processor.get_statistics(source_file=doc_name)
                logger.info(f"📈 Document Statistics: {json.dumps(stats, indent=2)}")
                
            except Exception as doc_error:
                logger.error(f"❌ Error processing {doc_name}: {doc_error}")
                results.append({
                    "document": doc_name,
                    "result": {"error": str(doc_error), "success": False}
                })
                continue
            
            # Brief pause between documents
            if i < len(all_documents):
                logger.info("⏸️ Brief pause before next document...")
                await asyncio.sleep(2)
    
    finally:
        processor.close()
    
    # Final summary
    logger.info(f"\n{'='*60}")
    logger.info("📊 BATCH PROCESSING SUMMARY")
    logger.info(f"{'='*60}")
    
    successful = 0
    failed = 0
    
    for result in results:
        doc_name = result["document"]
        doc_result = result["result"]
        
        if doc_result.get("success", False):
            successful += 1
            logger.info(f"✅ {doc_name}: SUCCESS")
        else:
            failed += 1
            logger.info(f"❌ {doc_name}: FAILED - {doc_result.get('error', 'Unknown error')}")
    
    logger.info(f"\n📈 Final Results:")
    logger.info(f"  - Total Documents: {len(all_documents)}")
    logger.info(f"  - Successful: {successful}")
    logger.info(f"  - Failed: {failed}")
    
    # Get overall statistics
    try:
        processor_temp = Neo4jFeatureProcessor(
            neo4j_uri=os.getenv("NEO4J_URI"),
            neo4j_user=os.getenv("NEO4J_USERNAME", "neo4j"),
            neo4j_password=os.getenv("NEO4J_PASSWORD")
        )
        
        overall_stats = processor_temp.get_statistics()
        logger.info(f"🌟 Overall Neo4j Statistics: {json.dumps(overall_stats, indent=2)}")
        
        processor_temp.close()
        
    except Exception as stats_error:
        logger.error(f"❌ Error getting overall statistics: {stats_error}")
    
    if successful == len(all_documents):
        logger.info("🎉 All documents processed successfully!")
    elif successful > 0:
        logger.info(f"⚠️ Partial success: {successful}/{len(all_documents)} documents processed")
    else:
        logger.error("❌ All document processing failed")

async def main():
    """Main function"""
    try:
        await process_all_documents()
    except KeyboardInterrupt:
        logger.info("⚠️ Processing interrupted by user")
    except Exception as e:
        logger.error(f"❌ Unexpected error: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    # Run the batch processor
    asyncio.run(main())
