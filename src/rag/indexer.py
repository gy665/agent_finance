import json
from pathlib import Path
import yaml
from langchain_community.vectorstores import FAISS
from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_text_splitters import MarkdownHeaderTextSplitter, RecursiveCharacterTextSplitter

from src.mlops.versioning import build_corpus_manifest, parse_frontmatter


# 1. Configuration
def load_config(config_path: str) -> dict:
    """Charge la configuration du pipeline RAG."""
    config_file = Path(config_path)
    return yaml.safe_load(config_file.read_text(encoding="utf-8"))


# 2. Chargement des fichiers
def load_markdown_files(raw_dirs: list[str]) -> list[Path]:
    """Récupère tous les fichiers Markdown du corpus."""
    files = []
    for raw_dir in raw_dirs:
        directory = Path(raw_dir)
        files.extend(sorted(directory.glob("*.md")))
    return files


# 3. Extraction du contenu et des métadonnées
def extract_document_metadata(path: Path) -> tuple[dict, str]:
    """Extrait le frontmatter YAML et le contenu Markdown."""
    raw_text = path.read_text(encoding="utf-8")
    metadata, body = parse_frontmatter(raw_text)
    return metadata, body


# 4. Initialisation des splitters
def create_header_splitter():
    """Initialise le splitter structurel Markdown."""
    return MarkdownHeaderTextSplitter(
        headers_to_split_on=[
            ("##", "section"),
            ("###", "sous_section"),
        ],
        strip_headers=False,
    )


def create_text_splitter(cfg: dict):
    """Initialise le splitter basé sur la taille des chunks."""
    return RecursiveCharacterTextSplitter(
        chunk_size=cfg["chunking"]["chunk_size"],
        chunk_overlap=cfg["chunking"]["chunk_overlap"],
        separators=cfg["chunking"]["separators"],
    )


# 5. Découpage structurel et en chunks
def split_by_headers(body: str, header_splitter) -> list[Document]:
    """Découpe le document selon les titres Markdown."""
    return header_splitter.split_text(body)


def split_into_chunks(sections_docs: list[Document], text_splitter) -> list[Document]:
    """Découpe les sections longues en petits chunks."""
    return text_splitter.split_documents(sections_docs)


# 6. Enrichissement des chunks
def enrich_chunks_metadata(
    chunks: list[Document],
    metadata: dict,
    path: Path,
) -> list[Document]:
    """Ajoute le contexte documentaire et les métadonnées à chaque chunk."""
    enriched_chunks = []
    for idx, chunk in enumerate(chunks):
        section_name = chunk.metadata.get("section", "Général")
        contextual_text = (
            f"[Document: {metadata['title']} | "
            f"ID: {metadata['doc_id']} | "
            f"Origine: {metadata['origin']} | "
            f"Section: {section_name}]\n"
            f"{chunk.page_content}"
        )
        chunk_metadata = {
            "doc_id": metadata["doc_id"],
            "title": metadata["title"],
            "origin": metadata["origin"],
            "source_ref": metadata["source_ref"],
            "category": metadata["category"],
            "version": metadata["version"],
            "section": section_name,
            "chunk_id": f"{metadata['doc_id']}#chunk_{idx}",
            "path": path.as_posix(),
        }
        enriched_chunks.append(
            Document(page_content=contextual_text, metadata=chunk_metadata)
        )
    return enriched_chunks


# 7. Pipeline complet de chargement et chunking
def load_and_chunk_documents(cfg: dict) -> list[Document]:
    """Exécute le chargement, le découpage et l'enrichissement sur tout le corpus."""
    header_splitter = create_header_splitter()
    text_splitter = create_text_splitter(cfg)

    all_chunks = []
    files = load_markdown_files(cfg["raw_dirs"])

    for path in files:
        metadata, body = extract_document_metadata(path)
        sections = split_by_headers(body, header_splitter)
        chunks = split_into_chunks(sections, text_splitter)
        enriched_chunks = enrich_chunks_metadata(chunks, metadata, path)
        all_chunks.extend(enriched_chunks)

    return all_chunks


# 8. Modèle d'embedding (Bi-encodeur)
def load_embedding_model(cfg: dict):
    """Charge le bi-encodeur HuggingFace."""
    return HuggingFaceEmbeddings(
        model_name=cfg["models"]["bi_encoder"],
        model_kwargs={"device": cfg["models"]["device"]},
        encode_kwargs={"normalize_embeddings": True},
    )


# 9. Index FAISS
def create_faiss_index(chunks: list[Document], embeddings):
    """Génère les embeddings et construit l'index FAISS."""
    return FAISS.from_documents(chunks, embeddings)


def save_faiss_index(vectorstore, output_dir: str) -> Path:
    """Sauvegarde l'index FAISS localement."""
    out_dir = Path(output_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    vectorstore.save_local(str(out_dir))
    return out_dir


def save_index_metadata(
    out_dir: Path,
    manifest: dict,
    cfg: dict,
    num_chunks: int,
) -> None:
    """Sauvegarde les informations de versioning de l'index."""
    index_meta = {
        "corpus_version": manifest["corpus_version"],
        "corpus_fingerprint": manifest["corpus_fingerprint"],
        "num_chunks": num_chunks,
        "rag_config": cfg,
    }
    metadata_path = out_dir / "index_meta.json"
    metadata_path.write_text(
        json.dumps(index_meta, indent=2, ensure_ascii=False),
        encoding="utf-8",
    )


# 10. Orchestration du pipeline
def build_faiss_index(config_path: str = "configs/rag_config.yaml") -> None:
    cfg = load_config(config_path)
    manifest = build_corpus_manifest(config_path)

    print("[RAG] Chargement et découpage du corpus...")
    chunks = load_and_chunk_documents(cfg)
    print(
        f"[RAG] {len(chunks)} chunks générés "
        f"(fingerprint={manifest['corpus_fingerprint']})."
    )

    print(f"[RAG] Chargement du bi-encodeur : {cfg['models']['bi_encoder']}...")
    embeddings = load_embedding_model(cfg)

    print("[RAG] Création de l'index FAISS...")
    vectorstore = create_faiss_index(chunks, embeddings)

    out_dir = save_faiss_index(vectorstore, cfg["index_output_dir"])
    save_index_metadata(out_dir, manifest, cfg, len(chunks))
    print(f"[RAG] Index FAISS sauvegardé dans : {out_dir}")


if __name__ == "__main__":
    build_faiss_index()