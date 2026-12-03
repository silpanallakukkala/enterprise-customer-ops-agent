import hashlib
import re
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer


ROOT_DIR = Path(__file__).resolve().parents[1]
POLICY_DIR = ROOT_DIR / "data" / "policies"
CHROMA_DIR = ROOT_DIR / "data" / "chroma_db"
EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
COLLECTION_NAME = "customer_policy_docs"


def split_markdown_sections(markdown_text: str) -> list[tuple[str, str]]:
    sections: list[tuple[str, str]] = []
    current_section = "Document"
    paragraph_lines: list[str] = []

    for line in markdown_text.splitlines():
        heading = re.match(r"^#{1,6}\s+(.+?)\s*$", line)
        if heading:
            if paragraph_lines:
                sections.append((current_section, "\n".join(paragraph_lines).strip()))
                paragraph_lines = []
            current_section = heading.group(1)
            continue
        if line.strip():
            paragraph_lines.append(line.strip())

    if paragraph_lines:
        sections.append((current_section, "\n".join(paragraph_lines).strip()))
    return [(section, text) for section, text in sections if text]


def ingest_policies() -> int:
    POLICY_DIR.mkdir(parents=True, exist_ok=True)
    CHROMA_DIR.mkdir(parents=True, exist_ok=True)

    markdown_files = sorted(POLICY_DIR.glob("*.md"))
    if not markdown_files:
        raise FileNotFoundError(f"No policy markdown files found in {POLICY_DIR}")

    model = SentenceTransformer(EMBEDDING_MODEL)
    client = chromadb.PersistentClient(path=str(CHROMA_DIR))
    collection = client.get_or_create_collection(
        name=COLLECTION_NAME,
        metadata={"hnsw:space": "cosine"},
    )

    ids: list[str] = []
    documents: list[str] = []
    metadatas: list[dict[str, str]] = []

    for policy_file in markdown_files:
        for section, text in split_markdown_sections(policy_file.read_text(encoding="utf-8")):
            digest = hashlib.sha256(
                f"{policy_file.name}|{section}|{text}".encode("utf-8")
            ).hexdigest()[:16]
            ids.append(f"{policy_file.stem}-{digest}")
            documents.append(text)
            metadatas.append({"source": policy_file.name, "section": section})

    embeddings = model.encode(documents, normalize_embeddings=True, show_progress_bar=False)
    collection.upsert(
        ids=ids,
        embeddings=embeddings.tolist(),
        documents=documents,
        metadatas=metadatas,
    )

    print(f"Ingested {len(documents)} policy chunks into {CHROMA_DIR}")
    return len(documents)


if __name__ == "__main__":
    ingest_policies()

