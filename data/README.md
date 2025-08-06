# Data Directory

This directory contains:

- `salesforce_docs/` - Raw Salesforce documentation files
- `embeddings/` - Processed embedding files (if cached locally)

## Sample Documentation

The ingestion script will create sample Salesforce documentation files here if none exist. In a production environment, you would:

1. Download official Salesforce documentation
2. Extract content from Salesforce Help site
3. Process internal Salesforce org documentation
4. Add custom documentation specific to your organization

## File Formats Supported

- **JSON**: Structured documentation with title, content, metadata
- **Markdown**: Documentation in Markdown format
- **HTML**: Web documentation (will be parsed and cleaned)
- **Text**: Plain text documentation

## Organization

Documents are organized by category:
- `custom_objects/` - Custom object documentation
- `custom_fields/` - Custom field documentation  
- `automation/` - Workflow, Process Builder, Flow documentation
- `apex/` - Apex development documentation
- `lightning/` - Lightning development documentation
- `admin/` - Admin and configuration documentation
