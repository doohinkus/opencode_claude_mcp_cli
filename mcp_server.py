import json
from pydantic import Field
from mcp.server.fastmcp import FastMCP
from mcp.server.fastmcp.prompts import base

mcp = FastMCP("DocumentMCP", log_level="ERROR")


docs = {
    "deposition.md": "This deposition covers the testimony of Angela Smith, P.E.",
    "report.pdf": "The report details the state of a 20m condenser tower.",
    "financials.docx": "These financials outline the project's budget and expenditures.",
    "outlook.pdf": "This document presents the projected future performance of the system.",
    "plan.md": "The plan outlines the steps for the project's implementation.",
    "spec.txt": "These specifications define the technical requirements for the equipment.",
}

@mcp.tool(
    name="read_doc_contents",
    description="Read the contents of a document and returns its contents as a string."
)
def read_document(
    doc_id: str = Field(description="Id of the document to read")
):
    if doc_id not in docs:
        raise ValueError(f"Doc with {doc_id} not found")
    
    return docs[doc_id]

@mcp.tool(
    name="edit_document",
    description="Edit a document by replacing a string in the document's content with a new string."
)

def edit_document(
    doc_id: str = Field(description="Id of the document to be edited"),
    old_str: str = Field(description="The text to replace. Must match exactly, including whitespace."),
    new_str: str = Field(description="The new text to insert in place of the old text.")
):
    if doc_id not in docs:
        raise ValueError(f"Doc with {doc_id} not found")
    
    docs[doc_id] = docs[doc_id].replace(old_str, new_str) 


@mcp.resource(uri="docs://documents", name="Document IDs", description="List of all document IDs", mime_type="application/json")
def list_doc_ids() -> str:
    return json.dumps(list(docs.keys()))


@mcp.resource(uri="docs://documents/{doc_id}", name="Document content", description="Content of a specific document")
def get_doc_content(doc_id: str) -> str:
    if doc_id not in docs:
        raise ValueError(f"Document {doc_id} not found")
    return docs[doc_id]


@mcp.prompt(
    name='format',
    description='rewrites the contents of the document in github markdown format.'
)
def format_documment(
      doc_id: str = Field(description="Id of the document to format")
) -> list[base.Message]:
    prompt = f"""
    Your goal is to reformat the content of the DOCUMENT in github markdown syntax.

    DOCUMENT:
    <document_id>
    {doc_id}
    </document_id>
    - Use the 'read_document' tool to read the contents of the DOCUMENT.
    - Add headers, bullet points, tables, etc. as neccessary.
    - Use the 'edit_document' tool to edit the DOCUMENT.
    """

    return [base.UserMessage(prompt)]

# TODO: Write a prompt to summarize a doc


if __name__ == "__main__":
    mcp.run(transport="stdio")
