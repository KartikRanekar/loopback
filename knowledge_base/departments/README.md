# Department knowledge base

Place approved, non-confidential institutional policy and service documents into the
relevant department folder. Use only documents the institution is authorized to use.

Suggested folders:
- `financial_aid/`
- `student_accounts/`
- `registrar/`

Supported ingestion formats planned: PDF, DOCX, TXT and Markdown.

For every source document, ingestion should retain metadata such as:
- `department`
- `document_title`
- `source_filename`
- `document_version`
- `effective_date`
- `reviewed_at`
- `access_scope`
- `source_uri` (when applicable)

Do not ingest real student records, personal data, or documents whose redistribution
or use is not authorized. The vector store is for institutional knowledge, not case records.
