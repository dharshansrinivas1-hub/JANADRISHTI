-- Janadrishti Phase 3 Verified RAG Upgrade Migration (MySQL utf8mb4)
-- Extends knowledge_documents and knowledge_chunks with lifecycle verification,
-- effective/superseded dates, OCR status, chunk token metadata, and embedding tracking.

USE janadrishti_db;

ALTER TABLE knowledge_documents ADD COLUMN document_category VARCHAR(80) DEFAULT 'sakala_rule';
ALTER TABLE knowledge_documents ADD COLUMN department VARCHAR(150) DEFAULT NULL;
ALTER TABLE knowledge_documents ADD COLUMN service_name VARCHAR(180) DEFAULT NULL;
ALTER TABLE knowledge_documents ADD COLUMN publication_date VARCHAR(20) DEFAULT NULL;
ALTER TABLE knowledge_documents ADD COLUMN expiry_or_superseded_date VARCHAR(20) DEFAULT NULL;
ALTER TABLE knowledge_documents ADD COLUMN superseded_by_doc_id INT DEFAULT NULL;
ALTER TABLE knowledge_documents ADD COLUMN uploaded_by INT DEFAULT NULL;
ALTER TABLE knowledge_documents ADD COLUMN source_classification VARCHAR(60) DEFAULT 'VERIFIED_PUBLIC_GOVERNMENT';
ALTER TABLE knowledge_documents ADD COLUMN ocr_used BOOLEAN DEFAULT FALSE;
ALTER TABLE knowledge_documents ADD COLUMN ocr_quality_status VARCHAR(60) DEFAULT 'NOT_NEEDED';
ALTER TABLE knowledge_documents ADD COLUMN ingestion_error TEXT DEFAULT NULL;
ALTER TABLE knowledge_documents ADD COLUMN chunk_count INT DEFAULT 0;
ALTER TABLE knowledge_documents ADD COLUMN embedding_model VARCHAR(80) DEFAULT NULL;
ALTER TABLE knowledge_documents ADD COLUMN embedding_status VARCHAR(40) DEFAULT 'PENDING';

ALTER TABLE knowledge_chunks ADD COLUMN department VARCHAR(150) DEFAULT NULL;
ALTER TABLE knowledge_chunks ADD COLUMN service_name VARCHAR(180) DEFAULT NULL;
ALTER TABLE knowledge_chunks ADD COLUMN document_category VARCHAR(80) DEFAULT NULL;
ALTER TABLE knowledge_chunks ADD COLUMN verification_status VARCHAR(50) DEFAULT 'PENDING_VERIFICATION';
ALTER TABLE knowledge_chunks ADD COLUMN effective_date VARCHAR(20) DEFAULT NULL;
ALTER TABLE knowledge_chunks ADD COLUMN token_count INT DEFAULT 0;
ALTER TABLE knowledge_chunks ADD COLUMN embedding_model VARCHAR(80) DEFAULT NULL;
ALTER TABLE knowledge_chunks ADD COLUMN embedding_dim INT DEFAULT 0;
ALTER TABLE knowledge_chunks ADD COLUMN chunk_hash VARCHAR(64) DEFAULT NULL;
