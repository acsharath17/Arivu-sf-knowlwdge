#!/usr/bin/env python3
"""
Neo4j Document Feature Processor
A focused processor for extracting features from documents and storing them in Neo4j
with intelligent relationships and page linking.

Supports: PDF, TXT, MD, DOCX, and other document formats
"""

import asyncio
import json
import logging
import time
import re
from pathlib import Path
from typing import Dict, Any, List, Optional
from dataclasses import dataclass
from enum import Enum

# Document processing libraries
import PyPDF2
import fitz  # PyMuPDF
from docx import Document as DocxDocument
import markdown
from bs4 import BeautifulSoup

# LLM clients
import openai
from groq import Groq
import anthropic
import google.generativeai as genai

# Neo4j
from neo4j import GraphDatabase

# Text processing
from langchain.text_splitter import RecursiveCharacterTextSplitter

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class DocumentType(Enum):
    """Supported document types"""
    PDF = "pdf"
    TEXT = "txt"
    MARKDOWN = "md"
    DOCX = "docx"
    HTML = "html"
    RTF = "rtf"

class LLMProvider(Enum):
    """Available LLM providers for feature extraction"""
    GROQ = "groq"
    OPENAI = "openai"
    CLAUDE = "claude"
    GEMINI = "gemini"

@dataclass
class DocumentPage:
    """Represents a page/section of a document"""
    page_number: int
    content: str
    section_name: str
    source_file: str
    metadata: Dict[str, Any]

@dataclass
class DocumentChunk:
    """Represents a chunk of document content"""
    chunk_id: str
    content: str
    page_number: int
    section_name: str
    source_file: str
    metadata: Dict[str, Any]

@dataclass
class ExtractedFeature:
    """Represents a feature extracted from document content"""
    name: str
    type: str  # capability, configuration, process, concept, tool
    description: str
    importance: str  # high, medium, low
    category: str  # domain-specific categories
    page_number: int
    source_file: str

class DocumentExtractor:
    """Extracts content from various document formats"""
    
    @staticmethod
    def extract_from_pdf(file_path: str, max_pages: Optional[int] = None) -> List[DocumentPage]:
        """Extract content from PDF files"""
        pages = []
        
        try:
            # Use PyMuPDF for better text extraction
            doc = fitz.open(file_path)
            total_pages = min(len(doc), max_pages) if max_pages else len(doc)
            
            for page_num in range(total_pages):
                page = doc[page_num]
                text = page.get_text()
                
                if text.strip():  # Only add pages with content
                    pages.append(DocumentPage(
                        page_number=page_num + 1,
                        content=text,
                        section_name=f"Page {page_num + 1}",
                        source_file=Path(file_path).name,
                        metadata={"extraction_method": "pymupdf", "page_count": total_pages}
                    ))
            
            doc.close()
            logger.info(f"Extracted {len(pages)} pages from PDF: {Path(file_path).name}")
            
        except Exception as e:
            logger.error(f"Error extracting PDF {file_path}: {e}")
            # Fallback to PyPDF2
            try:
                with open(file_path, 'rb') as file:
                    pdf_reader = PyPDF2.PdfReader(file)
                    total_pages = min(len(pdf_reader.pages), max_pages) if max_pages else len(pdf_reader.pages)
                    
                    for page_num in range(total_pages):
                        page = pdf_reader.pages[page_num]
                        text = page.extract_text()
                        
                        if text.strip():
                            pages.append(DocumentPage(
                                page_number=page_num + 1,
                                content=text,
                                section_name=f"Page {page_num + 1}",
                                source_file=Path(file_path).name,
                                metadata={"extraction_method": "pypdf2", "page_count": total_pages}
                            ))
                
                logger.info(f"Extracted {len(pages)} pages from PDF using fallback: {Path(file_path).name}")
                
            except Exception as fallback_error:
                logger.error(f"Fallback PDF extraction failed: {fallback_error}")
        
        return pages
    
    @staticmethod
    def extract_from_text(file_path: str) -> List[DocumentPage]:
        """Extract content from text files"""
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                content = file.read()
            
            # Split large text files into logical sections
            sections = DocumentExtractor._split_text_into_sections(content)
            pages = []
            
            for i, section in enumerate(sections, 1):
                if section.strip():
                    pages.append(DocumentPage(
                        page_number=i,
                        content=section,
                        section_name=f"Section {i}",
                        source_file=Path(file_path).name,
                        metadata={"extraction_method": "text", "total_sections": len(sections)}
                    ))
            
            logger.info(f"Extracted {len(pages)} sections from text file: {Path(file_path).name}")
            return pages
            
        except Exception as e:
            logger.error(f"Error extracting text file {file_path}: {e}")
            return []
    
    @staticmethod
    def extract_from_markdown(file_path: str) -> List[DocumentPage]:
        """Extract content from Markdown files"""
        try:
            with open(file_path, 'r', encoding='utf-8') as file:
                md_content = file.read()
            
            # Convert markdown to HTML then extract text
            html = markdown.markdown(md_content)
            soup = BeautifulSoup(html, 'html.parser')
            
            # Extract by headers for better structure
            sections = DocumentExtractor._extract_markdown_sections(md_content)
            pages = []
            
            for i, (header, content) in enumerate(sections, 1):
                if content.strip():
                    pages.append(DocumentPage(
                        page_number=i,
                        content=content,
                        section_name=header or f"Section {i}",
                        source_file=Path(file_path).name,
                        metadata={"extraction_method": "markdown", "total_sections": len(sections)}
                    ))
            
            logger.info(f"Extracted {len(pages)} sections from Markdown: {Path(file_path).name}")
            return pages
            
        except Exception as e:
            logger.error(f"Error extracting Markdown file {file_path}: {e}")
            return []
    
    @staticmethod
    def extract_from_docx(file_path: str) -> List[DocumentPage]:
        """Extract content from DOCX files"""
        try:
            doc = DocxDocument(file_path)
            content = []
            
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    content.append(paragraph.text)
            
            full_text = '\n'.join(content)
            sections = DocumentExtractor._split_text_into_sections(full_text)
            pages = []
            
            for i, section in enumerate(sections, 1):
                if section.strip():
                    pages.append(DocumentPage(
                        page_number=i,
                        content=section,
                        section_name=f"Section {i}",
                        source_file=Path(file_path).name,
                        metadata={"extraction_method": "docx", "total_sections": len(sections)}
                    ))
            
            logger.info(f"Extracted {len(pages)} sections from DOCX: {Path(file_path).name}")
            return pages
            
        except Exception as e:
            logger.error(f"Error extracting DOCX file {file_path}: {e}")
            return []
    
    @staticmethod
    def _split_text_into_sections(text: str, max_section_size: int = 2000) -> List[str]:
        """Split large text into manageable sections"""
        # Try to split by natural breaks first
        sections = []
        
        # Split by double newlines (paragraph breaks)
        paragraphs = text.split('\n\n')
        current_section = ""
        
        for paragraph in paragraphs:
            if len(current_section + paragraph) > max_section_size and current_section:
                sections.append(current_section.strip())
                current_section = paragraph
            else:
                current_section += '\n\n' + paragraph if current_section else paragraph
        
        if current_section:
            sections.append(current_section.strip())
        
        return sections
    
    @staticmethod
    def _extract_markdown_sections(md_content: str) -> List[tuple]:
        """Extract sections from Markdown based on headers"""
        sections = []
        lines = md_content.split('\n')
        current_header = ""
        current_content = []
        
        for line in lines:
            if line.startswith('#'):
                # Save previous section
                if current_content:
                    sections.append((current_header, '\n'.join(current_content)))
                
                # Start new section
                current_header = line.strip('#').strip()
                current_content = []
            else:
                current_content.append(line)
        
        # Add final section
        if current_content:
            sections.append((current_header, '\n'.join(current_content)))
        
        return sections

class Neo4jFeatureProcessor:
    """Processes documents and stores features in Neo4j with intelligent relationships"""
    
    def __init__(self, neo4j_uri: str, neo4j_user: str, neo4j_password: str, 
                 openai_api_key: Optional[str] = None,
                 groq_api_key: Optional[str] = None,
                 anthropic_api_key: Optional[str] = None,
                 gemini_api_key: Optional[str] = None):
        
        # Initialize Neo4j connection with timeout settings
        from neo4j import GraphDatabase
        import neo4j
        
        # Configure connection with appropriate timeouts for long-running operations
        self.driver = GraphDatabase.driver(
            neo4j_uri, 
            auth=(neo4j_user, neo4j_password),
            connection_timeout=30,  # 30 seconds to establish connection
            max_connection_lifetime=1800,  # 30 minutes max connection lifetime
            keep_alive=True,  # Keep connections alive with ping
            connection_acquisition_timeout=60,  # 60 seconds to acquire connection from pool
            max_transaction_retry_time=30  # 30 seconds max retry time
        )
        
        # Initialize LLM clients
        self.llm_clients = {}
        
        if openai_api_key:
            self.llm_clients[LLMProvider.OPENAI] = openai.OpenAI(api_key=openai_api_key)
        
        if groq_api_key:
            self.llm_clients[LLMProvider.GROQ] = Groq(api_key=groq_api_key)
        
        if anthropic_api_key:
            self.llm_clients[LLMProvider.CLAUDE] = anthropic.Anthropic(api_key=anthropic_api_key)
        
        if gemini_api_key:
            genai.configure(api_key=gemini_api_key)
            self.llm_clients[LLMProvider.GEMINI] = genai
        
        # Initialize text splitter
        self.text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=800,
            chunk_overlap=100,
            separators=["\n\n", "\n", ". ", " ", ""]
        )
        
        # Rate limiting
        self.request_timestamps = {provider: [] for provider in LLMProvider}
        
        logger.info(f"Neo4j Feature Processor initialized with {len(self.llm_clients)} LLM providers")
    
    def detect_document_type(self, file_path: str) -> DocumentType:
        """Detect document type from file extension"""
        suffix = Path(file_path).suffix.lower()
        
        type_mapping = {
            '.pdf': DocumentType.PDF,
            '.txt': DocumentType.TEXT,
            '.md': DocumentType.MARKDOWN,
            '.docx': DocumentType.DOCX,
            '.html': DocumentType.HTML,
            '.rtf': DocumentType.RTF
        }
        
        return type_mapping.get(suffix, DocumentType.TEXT)
    
    async def process_document(self, file_path: str, 
                             llm_provider: LLMProvider = LLMProvider.GROQ,
                             max_pages: Optional[int] = None,
                             domain_context: str = "general") -> Dict[str, Any]:
        """
        Main method to process any document type and extract features to Neo4j
        
        Args:
            file_path: Path to the document
            llm_provider: LLM to use for feature extraction
            max_pages: Maximum pages/sections to process
            domain_context: Domain context for better feature extraction
        """
        start_time = time.time()
        logger.info(f"🚀 Processing document: {Path(file_path).name}")
        
        try:
            # Step 1: Extract content based on document type
            doc_type = self.detect_document_type(file_path)
            logger.info(f"📄 Detected document type: {doc_type.value}")
            
            pages = await self._extract_document_content(file_path, doc_type, max_pages)
            if not pages:
                return {"error": "No content extracted from document", "success": False}
            
            # Step 2: Create document chunks
            logger.info(f"🔧 Creating document chunks...")
            chunks = await self._create_document_chunks(pages)
            
            # Step 3: Store content in Neo4j
            logger.info(f"📊 Storing content structure in Neo4j...")
            content_success = await self._store_content_in_neo4j(chunks)
            
            # Step 4: Extract features using LLM
            logger.info(f"🎯 Extracting features with {llm_provider.value}...")
            features_success = await self._extract_and_store_features(chunks, llm_provider, domain_context)
            
            # Step 5: Create intelligent relationships with fresh connection
            logger.info(f"🔗 Creating feature relationships...")
            
            # Ensure we have a fresh connection before heavy relationship operations
            connection_refreshed = await self._ensure_fresh_connection()
            if not connection_refreshed:
                logger.warning("⚠️ Could not refresh connection, attempting relationships anyway...")
            
            relationships_success = await self._create_feature_relationships(chunks[0].source_file)
            
            processing_time = time.time() - start_time
            
            return {
                "success": content_success and features_success and relationships_success,
                "document_type": doc_type.value,
                "pages_processed": len(pages),
                "chunks_created": len(chunks),
                "neo4j_content_success": content_success,
                "neo4j_features_success": features_success,
                "neo4j_relationships_success": relationships_success,
                "processing_time_seconds": round(processing_time, 2),
                "llm_provider": llm_provider.value,
                "domain_context": domain_context
            }
            
        except Exception as e:
            logger.error(f"❌ Error processing document: {e}")
            return {"error": str(e), "success": False}
    
    async def _extract_document_content(self, file_path: str, doc_type: DocumentType, 
                                      max_pages: Optional[int]) -> List[DocumentPage]:
        """Extract content based on document type"""
        
        if doc_type == DocumentType.PDF:
            return DocumentExtractor.extract_from_pdf(file_path, max_pages)
        elif doc_type == DocumentType.TEXT:
            pages = DocumentExtractor.extract_from_text(file_path)
            return pages[:max_pages] if max_pages else pages
        elif doc_type == DocumentType.MARKDOWN:
            pages = DocumentExtractor.extract_from_markdown(file_path)
            return pages[:max_pages] if max_pages else pages
        elif doc_type == DocumentType.DOCX:
            pages = DocumentExtractor.extract_from_docx(file_path)
            return pages[:max_pages] if max_pages else pages
        else:
            # Default to text extraction
            return DocumentExtractor.extract_from_text(file_path)
    
    async def _create_document_chunks(self, pages: List[DocumentPage]) -> List[DocumentChunk]:
        """Create chunks from document pages"""
        chunks = []
        
        for page in pages:
            # Split page content into chunks
            texts = self.text_splitter.split_text(page.content)
            
            for i, text in enumerate(texts):
                if text.strip():
                    chunk_id = f"{page.source_file}_page_{page.page_number}_chunk_{i}"
                    
                    chunks.append(DocumentChunk(
                        chunk_id=chunk_id,
                        content=text,
                        page_number=page.page_number,
                        section_name=page.section_name,
                        source_file=page.source_file,
                        metadata=page.metadata
                    ))
        
        logger.info(f"Created {len(chunks)} chunks from {len(pages)} pages")
        return chunks
    
    async def _store_content_in_neo4j(self, chunks: List[DocumentChunk]) -> bool:
        """Store document structure in Neo4j"""
        try:
            with self.driver.session() as session:
                # Group chunks by page
                pages_data = {}
                for chunk in chunks:
                    page_num = chunk.page_number
                    if page_num not in pages_data:
                        pages_data[page_num] = {
                            'chunks': [],
                            'section_name': chunk.section_name,
                            'source_file': chunk.source_file
                        }
                    pages_data[page_num]['chunks'].append(chunk)
                
                # Create page and chunk nodes
                for page_num, page_data in pages_data.items():
                    # Create page node
                    page_query = """
                    MERGE (p:Page {
                        number: $page_number,
                        document: $source_file
                    })
                    SET p.section_name = $section_name,
                        p.chunk_count = $chunk_count,
                        p.updated_at = datetime()
                    
                    // Connect to document
                    WITH p
                    MERGE (d:Document {name: $source_file})
                    MERGE (d)-[:HAS_PAGE]->(p)
                    """
                    
                    session.run(
                        page_query,
                        page_number=page_num,
                        source_file=page_data['source_file'],
                        section_name=page_data['section_name'],
                        chunk_count=len(page_data['chunks'])
                    )
                    
                    # Create chunk nodes
                    for chunk in page_data['chunks']:
                        chunk_query = """
                        CREATE (c:DocumentChunk {
                            chunk_id: $chunk_id,
                            content: $content,
                            page_number: $page_number,
                            section_name: $section_name,
                            source_file: $source_file,
                            chunk_size: $chunk_size,
                            created_at: datetime()
                        })
                        
                        // Connect to page
                        WITH c
                        MATCH (p:Page {number: $page_number, document: $source_file})
                        MERGE (p)-[:HAS_CHUNK]->(c)
                        
                        // Connect to document
                        WITH c
                        MATCH (d:Document {name: $source_file})
                        MERGE (d)-[:CONTAINS_CHUNK]->(c)
                        """
                        
                        session.run(
                            chunk_query,
                            chunk_id=chunk.chunk_id,
                            content=chunk.content,
                            page_number=chunk.page_number,
                            section_name=chunk.section_name,
                            source_file=chunk.source_file,
                            chunk_size=len(chunk.content)
                        )
                
                logger.info(f"✅ Stored {len(chunks)} chunks and {len(pages_data)} pages in Neo4j")
                return True
                
        except Exception as e:
            logger.error(f"❌ Error storing content in Neo4j: {e}")
            return False
    
    async def _extract_and_store_features(self, chunks: List[DocumentChunk], 
                                        llm_provider: LLMProvider, domain_context: str) -> bool:
        """Extract features using LLM and store in Neo4j with connection management"""
        try:
            # Group chunks by page for better feature analysis
            pages_content = {}
            for chunk in chunks:
                page_num = chunk.page_number
                if page_num not in pages_content:
                    pages_content[page_num] = {
                        'content': '',
                        'source_file': chunk.source_file,
                        'section_name': chunk.section_name
                    }
                pages_content[page_num]['content'] += f"\n\n{chunk.content}"
            
            # Check for already processed pages to support resume
            source_file = chunks[0].source_file if chunks else "unknown"
            already_processed = await self._get_processed_pages(source_file)
            pages_to_process = {k: v for k, v in pages_content.items() if k not in already_processed}
            
            if already_processed:
                logger.info(f"📋 Resuming processing: {len(already_processed)} pages already processed, {len(pages_to_process)} remaining")
            
            total_features = 0
            batch_size = 10  # Process pages in batches to avoid long connections
            pages_list = list(pages_to_process.items())
            
            # Process in batches with connection refresh
            for i in range(0, len(pages_list), batch_size):
                batch = pages_list[i:i + batch_size]
                batch_features = 0
                
                # Create fresh session for each batch
                session = self.driver.session()
                try:
                    logger.info(f"🔄 Processing batch {i//batch_size + 1}/{(len(pages_list) + batch_size - 1)//batch_size} ({len(batch)} pages)")
                    
                    for page_num, page_data in batch:
                        content = page_data['content'].strip()
                        if len(content) < 100:  # Skip very short content
                            continue
                        
                        # Apply rate limiting
                        await self._apply_rate_limiting(llm_provider)
                        
                        # Extract features
                        features = await self._extract_features_with_llm(
                            content, llm_provider, page_num, domain_context
                        )
                        
                        # Store features in Neo4j with retry logic
                        if features:
                            success = await self._store_features_with_retry(
                                session, features, page_num, page_data, domain_context
                            )
                            if success:
                                batch_features += len(features)
                                logger.info(f"✅ Extracted {len(features)} features from page {page_num}")
                            else:
                                logger.warning(f"⚠️ Failed to store features for page {page_num}")
                        
                        # Periodic connection health check
                        if (page_num % 5) == 0:
                            await self._verify_connection_health()
                    
                    total_features += batch_features
                    logger.info(f"📊 Batch completed: {batch_features} features extracted")
                    
                except Exception as batch_error:
                    logger.error(f"❌ Error in batch processing: {batch_error}")
                    # Continue with next batch
                    
                finally:
                    session.close()
                    
                # Brief pause between batches to avoid overwhelming the connection
                if i + batch_size < len(pages_list):
                    await asyncio.sleep(1)
            
            logger.info(f"🎯 Total features extracted and stored: {total_features}")
            return total_features > 0
            
        except Exception as e:
            logger.error(f"❌ Error extracting features: {e}")
            return False
    
    async def _extract_features_with_llm(self, content: str, llm_provider: LLMProvider, 
                                       page_num: int, domain_context: str) -> List[Dict]:
        """Extract features using specified LLM"""
        
        prompt = f"""
        Analyze this {domain_context} document content and extract key features, capabilities, and concepts.
        
        Content from page {page_num}:
        {content[:4000]}
        
        Extract features in JSON format:
        {{
            "features": [
                {{
                    "name": "Clear, specific feature name",
                    "type": "capability|configuration|process|concept|tool|workflow",
                    "description": "What this feature does and its significance",
                    "importance": "high|medium|low",
                    "category": "Choose appropriate domain category"
                }}
            ]
        }}
        
        Focus on extracting:
        - Core capabilities and functions
        - Configuration options and settings
        - Business processes and workflows
        - Technical concepts and tools
        - Integration points and APIs
        
        Return only valid JSON, no explanation.
        """
        
        try:
            if llm_provider not in self.llm_clients:
                logger.error(f"LLM provider {llm_provider.value} not available")
                return []
            
            client = self.llm_clients[llm_provider]
            
            if llm_provider == LLMProvider.GROQ:
                response = client.chat.completions.create(
                    model="llama-3.1-8b-instant",
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.1,
                    max_tokens=1000
                )
                response_text = response.choices[0].message.content
            
            elif llm_provider == LLMProvider.OPENAI:
                response = client.chat.completions.create(
                    model="gpt-3.5-turbo",  # Use gpt-3.5-turbo for cost-effective document processing
                    messages=[{"role": "user", "content": prompt}],
                    temperature=0.1,
                    max_tokens=1000
                )
                response_text = response.choices[0].message.content
            
            elif llm_provider == LLMProvider.CLAUDE:
                response = client.messages.create(
                    model="claude-3-haiku-20240307",
                    max_tokens=1000,
                    temperature=0.1,
                    messages=[{"role": "user", "content": prompt}]
                )
                response_text = response.content[0].text
            
            elif llm_provider == LLMProvider.GEMINI:
                model = client.GenerativeModel('gemini-1.5-flash')
                response = model.generate_content(prompt)
                response_text = response.text
            
            # Parse JSON response
            try:
                parsed = json.loads(response_text)
                return parsed.get('features', [])
            except json.JSONDecodeError:
                # Try to extract JSON from response
                json_match = re.search(r'\{.*\}', response_text, re.DOTALL)
                if json_match:
                    parsed = json.loads(json_match.group())
                    return parsed.get('features', [])
                else:
                    logger.warning(f"Could not parse LLM response as JSON")
                    return []
            
        except Exception as e:
            logger.error(f"❌ Error extracting features with {llm_provider.value}: {e}")
            return []
    
    async def _create_feature_relationships(self, source_file: str) -> bool:
        """Create intelligent relationships between features with robust connection management and batching"""
        try:
            # First verify connection and refresh if needed
            logger.info("🔄 Refreshing Neo4j connection for relationship creation...")
            await self._ensure_fresh_connection()
            
            # Get feature count first to determine if we should create relationships
            feature_count = await self._get_feature_count(source_file)
            if feature_count == 0:
                logger.warning("⚠️ No features found, skipping relationship creation")
                return False
            
            logger.info(f"📊 Found {feature_count} features, creating relationships...")
            
            # Batch relationship queries with smaller limits and connection refresh
            relationship_queries = [
                {
                    "name": "category-based",
                    "batch_query": """
                    MATCH (f1:Feature {document: $source_file})
                    WHERE f1.category IS NOT NULL
                    WITH DISTINCT f1.category as category
                    SKIP $skip LIMIT $batch_size
                    MATCH (f1:Feature {document: $source_file, category: category})
                    MATCH (f2:Feature {document: $source_file, category: category})
                    WHERE f1 <> f2
                    WITH f1, f2 LIMIT 200
                    MERGE (f1)-[:SAME_CATEGORY]->(f2)
                    RETURN count(*) as relationships
                    """
                },
                {
                    "name": "type-based", 
                    "batch_query": """
                    MATCH (f1:Feature {document: $source_file})
                    WHERE f1.type IS NOT NULL
                    WITH DISTINCT f1.type as type
                    SKIP $skip LIMIT $batch_size
                    MATCH (f1:Feature {document: $source_file, type: type})
                    MATCH (f2:Feature {document: $source_file, type: type})
                    WHERE f1 <> f2
                    WITH f1, f2 LIMIT 200
                    MERGE (f1)-[:SAME_TYPE]->(f2)
                    RETURN count(*) as relationships
                    """
                },
                {
                    "name": "high-priority",
                    "batch_query": """
                    MATCH (f1:Feature {document: $source_file, importance: 'high'})
                    SKIP $skip LIMIT $batch_size
                    MATCH (f2:Feature {document: $source_file, importance: 'high'})
                    WHERE f1 <> f2
                    WITH f1, f2 LIMIT 100
                    MERGE (f1)-[:HIGH_PRIORITY_FEATURE]->(f2)
                    RETURN count(*) as relationships
                    """
                },
                {
                    "name": "page-proximity",
                    "batch_query": """
                    MATCH (f1:Feature {document: $source_file})
                    SKIP $skip LIMIT $batch_size
                    MATCH (f2:Feature {document: $source_file})
                    WHERE f1 <> f2 AND abs(f1.source_page - f2.source_page) <= 2
                    WITH f1, f2 LIMIT 300
                    MERGE (f1)-[:NEARBY_FEATURE]->(f2)
                    RETURN count(*) as relationships
                    """
                }
            ]
            
            total_relationships = 0
            batch_size = 50  # Process in small batches
            
            for query_info in relationship_queries:
                query_relationships = 0
                skip = 0
                
                logger.info(f"🔗 Creating {query_info['name']} relationships...")
                
                while True:
                    try:
                        # Create fresh session for each batch
                        session = self.driver.session()
                        
                        try:
                            result = session.run(
                                query_info['batch_query'], 
                                source_file=source_file,
                                skip=skip,
                                batch_size=batch_size
                            ).single()
                            
                            batch_count = result['relationships'] if result else 0
                            
                            if batch_count == 0:
                                break  # No more relationships to create
                            
                            query_relationships += batch_count
                            skip += batch_size
                            
                            logger.info(f"   📈 Batch {skip//batch_size}: {batch_count} {query_info['name']} relationships")
                            
                            # Brief pause between batches
                            await asyncio.sleep(0.5)
                            
                        finally:
                            session.close()
                            
                        # Refresh connection every few batches
                        if (skip // batch_size) % 5 == 0:
                            await self._verify_connection_health()
                            
                    except Exception as batch_error:
                        logger.warning(f"⚠️ Batch error for {query_info['name']} at skip {skip}: {batch_error}")
                        # Try to refresh connection and continue
                        await self._ensure_fresh_connection()
                        skip += batch_size  # Skip this batch
                        continue
                
                total_relationships += query_relationships
                logger.info(f"   ✅ Total {query_info['name']} relationships: {query_relationships}")
            
            logger.info(f"🔗 Total relationships created: {total_relationships}")
            return total_relationships > 0
                
        except Exception as e:
            logger.error(f"❌ Error creating feature relationships: {e}")
            return False
    
    async def _get_processed_pages(self, source_file: str) -> set:
        """Get list of pages that already have features extracted"""
        try:
            with self.driver.session() as session:
                query = """
                MATCH (f:Feature {document: $source_file})
                RETURN DISTINCT f.source_page as page_number
                """
                result = session.run(query, source_file=source_file)
                processed_pages = {record['page_number'] for record in result if record['page_number'] is not None}
                return processed_pages
        except Exception as e:
            logger.warning(f"Could not check processed pages: {e}")
            return set()
    
    async def _store_features_with_retry(self, session, features: List[Dict], page_num: int, 
                                       page_data: Dict, domain_context: str, max_retries: int = 3) -> bool:
        """Store features with retry logic for connection issues"""
        for attempt in range(max_retries):
            try:
                for feature in features:
                    feature_query = """
                    MERGE (f:Feature {
                        name: $feature_name,
                        document: $source_file
                    })
                    SET f.type = $feature_type,
                        f.description = $description,
                        f.importance = $importance,
                        f.category = $category,
                        f.source_page = $page_number,
                        f.domain_context = $domain_context,
                        f.updated_at = datetime()
                    
                    // Connect to page (bidirectional)
                    WITH f
                    MATCH (p:Page {number: $page_number, document: $source_file})
                    MERGE (p)-[:DESCRIBES_FEATURE]->(f)
                    MERGE (f)-[:FOUND_ON_PAGE]->(p)
                    
                    // Connect to document
                    WITH f, p
                    MATCH (d:Document {name: $source_file})
                    MERGE (d)-[:HAS_FEATURE]->(f)
                    
                    // Connect to chunks on same page
                    WITH f, p
                    MATCH (p)-[:HAS_CHUNK]->(c:DocumentChunk)
                    MERGE (f)-[:SUPPORTED_BY_CHUNK]->(c)
                    """
                    
                    session.run(
                        feature_query,
                        feature_name=feature['name'],
                        feature_type=feature['type'],
                        description=feature['description'],
                        importance=feature['importance'],
                        category=feature['category'],
                        page_number=page_num,
                        source_file=page_data['source_file'],
                        domain_context=domain_context
                    )
                return True
                
            except Exception as e:
                if attempt < max_retries - 1:
                    logger.warning(f"⚠️ Retry {attempt + 1}/{max_retries} for page {page_num}: {e}")
                    await asyncio.sleep(2 ** attempt)  # Exponential backoff
                    # Try to refresh the session
                    try:
                        session.close()
                        session = self.driver.session()
                    except:
                        pass
                else:
                    logger.error(f"❌ Failed to store features for page {page_num} after {max_retries} attempts: {e}")
                    return False
        return False
    
    async def _verify_connection_health(self):
        """Verify Neo4j connection is still healthy"""
        try:
            with self.driver.session() as session:
                session.run("RETURN 1").single()
        except Exception as e:
            logger.warning(f"⚠️ Connection health check failed: {e}")
            # Attempt to reconnect
            await self._ensure_fresh_connection()
    
    async def _ensure_fresh_connection(self):
        """Ensure we have a fresh Neo4j connection"""
        try:
            # Close existing driver if it exists
            if hasattr(self, 'driver') and self.driver:
                try:
                    self.driver.close()
                except:
                    pass
            
            # Get connection details from environment (assuming they're still available)
            import os
            neo4j_uri = os.getenv("NEO4J_URI")
            neo4j_user = os.getenv("NEO4J_USERNAME", "neo4j")
            neo4j_password = os.getenv("NEO4J_PASSWORD")
            
            if not all([neo4j_uri, neo4j_password]):
                logger.error("❌ Neo4j connection details not available for reconnection")
                return False
            
            # Create new driver with timeout settings
            self.driver = GraphDatabase.driver(
                neo4j_uri, 
                auth=(neo4j_user, neo4j_password),
                connection_timeout=30,  # 30 seconds to establish connection
                max_connection_lifetime=1800,  # 30 minutes max connection lifetime
                keep_alive=True,  # Keep connections alive with ping
                connection_acquisition_timeout=60,  # 60 seconds to acquire connection from pool
                max_transaction_retry_time=30  # 30 seconds max retry time
            )
            
            # Test the new connection
            with self.driver.session() as session:
                session.run("RETURN 1").single()
            
            logger.info("✅ Neo4j connection refreshed successfully")
            return True
            
        except Exception as e:
            logger.error(f"❌ Failed to refresh Neo4j connection: {e}")
            return False
    
    async def _get_feature_count(self, source_file: str) -> int:
        """Get the total number of features for a document"""
        try:
            with self.driver.session() as session:
                query = "MATCH (f:Feature {document: $source_file}) RETURN count(f) as count"
                result = session.run(query, source_file=source_file).single()
                return result['count'] if result else 0
        except Exception as e:
            logger.warning(f"Could not get feature count: {e}")
            return 0
    
    async def _reconnect_neo4j(self):
        """Attempt to reconnect to Neo4j - deprecated, use _ensure_fresh_connection instead"""
        return await self._ensure_fresh_connection()
    
    async def _apply_rate_limiting(self, llm_provider: LLMProvider):
        """Apply rate limiting for LLM requests"""
        current_time = time.time()
        
        # Clean old timestamps (older than 1 minute)
        self.request_timestamps[llm_provider] = [
            ts for ts in self.request_timestamps[llm_provider] 
            if current_time - ts < 60
        ]
        
        # Rate limits per provider
        limits = {
            LLMProvider.GROQ: 30,      # 30 requests per minute
            LLMProvider.OPENAI: 500,    # 500 requests per minute
            LLMProvider.CLAUDE: 50,     # 50 requests per minute
            LLMProvider.GEMINI: 15      # 15 requests per minute
        }
        
        limit = limits.get(llm_provider, 10)
        
        if len(self.request_timestamps[llm_provider]) >= limit:
            wait_time = 61 - (current_time - self.request_timestamps[llm_provider][0])
            if wait_time > 0:
                logger.info(f"⏳ Rate limiting: waiting {wait_time:.1f}s for {llm_provider.value}")
                await asyncio.sleep(wait_time)
        
        self.request_timestamps[llm_provider].append(current_time)
    
    def get_statistics(self, source_file: Optional[str] = None) -> Dict[str, Any]:
        """Get Neo4j storage statistics"""
        try:
            with self.driver.session() as session:
                if source_file:
                    # Document-specific stats
                    query = """
                    MATCH (d:Document {name: $source_file})
                    OPTIONAL MATCH (d)-[:HAS_PAGE]->(p:Page)
                    OPTIONAL MATCH (d)-[:CONTAINS_CHUNK]->(c:DocumentChunk)
                    OPTIONAL MATCH (d)-[:HAS_FEATURE]->(f:Feature)
                    OPTIONAL MATCH ()-[r]->() WHERE (startNode(r):Feature OR endNode(r):Feature) 
                                                  AND (startNode(r).document = $source_file OR endNode(r).document = $source_file)
                    RETURN count(DISTINCT p) as pages,
                           count(DISTINCT c) as chunks,
                           count(DISTINCT f) as features,
                           count(DISTINCT r) as relationships
                    """
                    
                    result = session.run(query, source_file=source_file).single()
                    
                    return {
                        "document": source_file,
                        "pages": result['pages'],
                        "chunks": result['chunks'],
                        "features": result['features'],
                        "relationships": result['relationships']
                    }
                else:
                    # Global stats
                    query = """
                    MATCH (d:Document) 
                    OPTIONAL MATCH (p:Page)
                    OPTIONAL MATCH (c:DocumentChunk)
                    OPTIONAL MATCH (f:Feature)
                    OPTIONAL MATCH ()-[r]->()
                    RETURN count(DISTINCT d) as documents,
                           count(DISTINCT p) as pages,
                           count(DISTINCT c) as chunks,
                           count(DISTINCT f) as features,
                           count(DISTINCT r) as relationships
                    """
                    
                    result = session.run(query).single()
                    
                    return {
                        "total_documents": result['documents'],
                        "total_pages": result['pages'],
                        "total_chunks": result['chunks'],
                        "total_features": result['features'],
                        "total_relationships": result['relationships']
                    }
                    
        except Exception as e:
            logger.error(f"❌ Error getting statistics: {e}")
            return {}
    
    async def resume_document_processing(self, file_path: str, 
                                       llm_provider: LLMProvider = LLMProvider.OPENAI,
                                       domain_context: str = "general") -> Dict[str, Any]:
        """
        Resume processing of a document that was previously interrupted
        """
        start_time = time.time()
        source_file = Path(file_path).name
        logger.info(f"🔄 Resuming processing for document: {source_file}")
        
        try:
            # Check if document structure exists
            chunks = await self._get_existing_chunks(source_file)
            if not chunks:
                logger.warning("📋 No existing document structure found. Running full processing...")
                return await self.process_document(file_path, llm_provider, None, domain_context)
            
            logger.info(f"📋 Found existing document structure: {len(chunks)} chunks")
            
            # Resume feature extraction
            logger.info(f"🎯 Resuming feature extraction with {llm_provider.value}...")
            features_success = await self._extract_and_store_features(chunks, llm_provider, domain_context)
            
            # Create relationships if features were extracted
            relationships_success = False
            if features_success:
                logger.info(f"🔗 Creating feature relationships...")
                
                # Ensure we have a fresh connection before heavy relationship operations
                connection_refreshed = await self._ensure_fresh_connection()
                if not connection_refreshed:
                    logger.warning("⚠️ Could not refresh connection, attempting relationships anyway...")
                
                relationships_success = await self._create_feature_relationships(source_file)
            
            processing_time = time.time() - start_time
            
            return {
                "success": features_success and relationships_success,
                "document_type": "resumed",
                "chunks_found": len(chunks),
                "neo4j_features_success": features_success,
                "neo4j_relationships_success": relationships_success,
                "processing_time_seconds": round(processing_time, 2),
                "llm_provider": llm_provider.value,
                "domain_context": domain_context,
                "resume_mode": True
            }
            
        except Exception as e:
            logger.error(f"❌ Error resuming document processing: {e}")
            return {"error": str(e), "success": False, "resume_mode": True}
    
    async def _get_existing_chunks(self, source_file: str) -> List[DocumentChunk]:
        """Retrieve existing document chunks from Neo4j"""
        try:
            with self.driver.session() as session:
                query = """
                MATCH (c:DocumentChunk {source_file: $source_file})
                RETURN c.chunk_id as chunk_id,
                       c.content as content,
                       c.page_number as page_number,
                       c.section_name as section_name,
                       c.source_file as source_file
                ORDER BY c.page_number, c.chunk_id
                """
                
                result = session.run(query, source_file=source_file)
                chunks = []
                
                for record in result:
                    chunks.append(DocumentChunk(
                        chunk_id=record['chunk_id'],
                        content=record['content'],
                        page_number=record['page_number'],
                        section_name=record['section_name'],
                        source_file=record['source_file'],
                        metadata={}
                    ))
                
                return chunks
                
        except Exception as e:
            logger.error(f"❌ Error retrieving existing chunks: {e}")
            return []
    
    def close(self):
        """Close Neo4j connection"""
        if self.driver:
            self.driver.close()
            logger.info("Neo4j connection closed")


# Example usage and testing
if __name__ == "__main__":
    import os
    from dotenv import load_dotenv
    
    load_dotenv()
    
    async def main():
        # Initialize processor
        processor = Neo4jFeatureProcessor(
            neo4j_uri=os.getenv("NEO4J_URI", "bolt://localhost:7687"),
            neo4j_user=os.getenv("NEO4J_USERNAME", "neo4j"),
            neo4j_password=os.getenv("NEO4J_PASSWORD"),
            groq_api_key=os.getenv("GROQ_API_KEY"),
            openai_api_key=os.getenv("OPENAI_API_KEY"),
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY"),
            gemini_api_key=os.getenv("GEMINI_API_KEY")
        )
        
        try:
            # Example: Process a document
            result = await processor.process_document(
                file_path="path/to/your/document.pdf",
                llm_provider=LLMProvider.GROQ,
                max_pages=10,
                domain_context="business_documentation"
            )
            
            print("Processing Result:")
            print(json.dumps(result, indent=2))
            
            # Get statistics
            stats = processor.get_statistics()
            print("\nStorage Statistics:")
            print(json.dumps(stats, indent=2))
            
        finally:
            processor.close()
    
    # Run the example
    # asyncio.run(main())
