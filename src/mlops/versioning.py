import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path
import yaml


def compute_sha256(file_path: Path) -> str:
    hasher = hashlib.sha256()
    with file_path.open("rb") as f:
        for chunk in iter(lambda: f.read(8192), b""):
            hasher.update(chunk)
    return hasher.hexdigest()


def parse_frontmatter(md_text: str) -> tuple[dict, str]:
    """Extrait l'en-tête YAML et le corps markdown d'un document."""
    if not md_text.startswith("---"):
        raise ValueError("En-tête YAML manquant dans le document.")
    parts = md_text.split("---", 2)
    if len(parts) < 3:
        raise ValueError("Délimiteur '---' incomplet dans le document.")
    meta = yaml.safe_load(parts[1]) or {}
    body = parts[2].strip()
    required = {"doc_id", "title", "origin", "source_ref", "category", "version"}
    missing = required - set(meta.keys())
    if missing:
        raise ValueError(f"Métadonnées manquantes : {sorted(missing)}")
    if meta["origin"] not in {"real_public", "synthetic"}:
        raise ValueError(f"Valeur 'origin' invalide : {meta['origin']}")
    return meta, body


def build_corpus_manifest(config_path: str = "configs/rag_config.yaml") -> dict:
    cfg = yaml.safe_load(Path(config_path).read_text(encoding="utf-8"))
    manifest = {
        "corpus_version": cfg["corpus_version"],
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "documents": [],
        "structured_sources": [],
    }

    combined_hashes = []
    for raw_dir in cfg["raw_dirs"]:
        for path in sorted(Path(raw_dir).glob("*.md")):
            text = path.read_text(encoding="utf-8")
            meta, body = parse_frontmatter(text)
            file_hash = compute_sha256(path)
            combined_hashes.append(file_hash)
            manifest["documents"].append({
                "path": path.as_posix(),
                "sha256": file_hash,
                "char_count": len(body),
                "metadata": meta,
            })

    grid_path = Path(cfg["structured_rate_grid"])
    grid_data = json.loads(grid_path.read_text(encoding="utf-8"))
    grid_hash = compute_sha256(grid_path)
    combined_hashes.append(grid_hash)
    manifest["structured_sources"].append({
        "path": grid_path.as_posix(),
        "sha256": grid_hash,
        "version": grid_data["metadata"]["version"],
        "origin": grid_data["metadata"]["origin"],
    })

    global_hash = hashlib.sha256("".join(combined_hashes).encode("utf-8")).hexdigest()
    manifest["corpus_fingerprint"] = global_hash[:16]

    out_path = Path("data/manifests/corpus_manifest.json")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(manifest, indent=2, ensure_ascii=False), encoding="utf-8")
    return manifest


if __name__ == "__main__":
    m = build_corpus_manifest()
    print(
        f"[MLOps] Manifest généré : version={m['corpus_version']} | "
        f"fingerprint={m['corpus_fingerprint']} | "
        f"docs={len(m['documents'])} | structured={len(m['structured_sources'])}"
    )