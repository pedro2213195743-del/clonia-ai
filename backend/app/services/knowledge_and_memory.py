"""Centro de Conocimiento Avanzado (PDF, Word DOCX, Excel XLSX, CSV, TXT, Imágenes, Versionado v1..vN, Resolución de Conflictos) y 4 Memorias con Expiración."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import math
import re
from collections import Counter
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import docx
import openpyxl
import pypdf
from PIL import Image

from ..database import new_id, utc_now_iso

ALLOWED_FOLDERS = {
    "Productos",
    "Servicios",
    "Precios",
    "Promociones",
    "Clientes",
    "Políticas",
    "Garantías",
    "Procesos",
    "Inventarios",
    "Información personal",
}

PRICE_MENTION_RE = re.compile(
    r"([A-Za-zÁÉÍÓÚÑáéíóúñ0-9\-_ ]{3,40})\s*[:\-=]\s*\$\s*([0-9][0-9,]*(?:\.[0-9]{1,2})?)"
)


def extract_text_from_bytes(file_bytes: bytes, file_format: str) -> str:
    fmt = file_format.lower().lstrip(".")
    if fmt == "pdf":
        reader = pypdf.PdfReader(io.BytesIO(file_bytes))
        pages = [page.extract_text() or "" for page in reader.pages]
        return "\n".join(pages).strip()
    if fmt in ("docx", "word"):
        document = docx.Document(io.BytesIO(file_bytes))
        lines: List[str] = [p.text.strip() for p in document.paragraphs if p.text and p.text.strip()]
        for table in document.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells if c.text and c.text.strip()]
                if cells:
                    lines.append(" | ".join(cells))
        return "\n".join(lines).strip()
    if fmt in ("xlsx", "excel"):
        wb = openpyxl.load_workbook(io.BytesIO(file_bytes), data_only=True)
        lines = []
        for sheet in wb.worksheets:
            lines.append(f"[Hoja: {sheet.title}]")
            for row in sheet.iter_rows(values_only=True):
                vals = [str(cell).strip() for cell in row if cell is not None and str(cell).strip()]
                if vals:
                    lines.append(" | ".join(vals))
        return "\n".join(lines).strip()
    if fmt == "csv":
        decoded = file_bytes.decode("utf-8", errors="replace")
        reader_csv = csv.reader(io.StringIO(decoded))
        return "\n".join(" | ".join(c.strip() for c in r if c.strip()) for r in reader_csv if any(r))
    if fmt in ("png", "jpg", "jpeg", "webp"):
        img = Image.open(io.BytesIO(file_bytes))
        info_desc = img.info.get("Description") or img.info.get("Comment") or ""
        return (
            f"[Imagen verificada {img.format} {img.width}x{img.height}px modo={img.mode}] {info_desc}".strip()
        )
    return file_bytes.decode("utf-8", errors="replace").strip()


def chunk_text(text: str, max_chars: int = 550) -> List[str]:
    paragraphs = [p.strip() for p in re.split(r"\n{1,2}", text) if p.strip()]
    chunks: List[str] = []
    current = ""
    for p in paragraphs:
        if len(current) + len(p) + 1 <= max_chars:
            current = f"{current}\n{p}".strip()
        else:
            if current:
                chunks.append(current)
            if len(p) <= max_chars:
                current = p
            else:
                for idx in range(0, len(p), max_chars):
                    chunks.append(p[idx : idx + max_chars])
                current = ""
    if current:
        chunks.append(current)
    return chunks or ([text[:max_chars]] if text else [])


def _tokenize(text: str) -> List[str]:
    return re.findall(r"[a-záéíóúñü0-9]{2,}", text.lower())


def _cosine_similarity(a: Counter, b: Counter) -> float:
    if not a or not b:
        return 0.0
    common = set(a.keys()) & set(b.keys())
    num = sum(a[k] * b[k] for k in common)
    den = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
    return num / den if den else 0.0


def detect_price_contradictions(
    conn: Any,
    organization_id: str,
    new_text: str,
    new_title: str,
    exclude_document_id: Optional[str] = None,
) -> List[str]:
    new_prices = {
        m.group(1).strip().lower(): m.group(2).replace(",", "")
        for m in PRICE_MENTION_RE.finditer(new_text)
    }
    if not new_prices:
        return []
    query = """
        SELECT kd.id AS doc_id, kd.title, dc.content
        FROM document_chunks dc
        JOIN knowledge_documents kd ON kd.id = dc.document_id AND dc.version_number = kd.current_version
        WHERE dc.organization_id = ? AND kd.processing_status != 'error'
    """
    params: List[Any] = [organization_id]
    if exclude_document_id:
        query += " AND kd.id != ?"
        params.append(exclude_document_id)
    rows = conn.execute(query, tuple(params)).fetchall()

    conflicts: List[str] = []
    for r in rows:
        for m in PRICE_MENTION_RE.finditer(r["content"]):
            item_key = m.group(1).strip().lower()
            existing_val = m.group(2).replace(",", "")
            if item_key in new_prices and new_prices[item_key] != existing_val:
                conflicts.append(
                    f"Contradicción en '{item_key}': '{r['title']}' indica ${existing_val} pero '{new_title}' indica ${new_prices[item_key]}."
                )
    return list(dict.fromkeys(conflicts))


def ingest_document(
    conn: Any,
    organization_id: str,
    uploaded_by: str,
    folder: str,
    title: str,
    file_format: str,
    source_reference: str,
    raw_bytes: bytes,
    confidentiality_level: str = "internal",
    authorized_clone_ids: Optional[List[str]] = None,
    valid_from: Optional[str] = None,
    valid_until: Optional[str] = None,
) -> Dict[str, Any]:
    if folder not in ALLOWED_FOLDERS:
        raise ValueError(f"Carpeta no válida. Opciones permitidas: {sorted(ALLOWED_FOLDERS)}")
    extracted = extract_text_from_bytes(raw_bytes, file_format)
    if not extracted:
        raise ValueError("No se pudo extraer contenido legible del documento.")

    conflicts = detect_price_contradictions(conn, organization_id, extracted, title)
    status = "conflict_detected" if conflicts else "indexed"
    conflict_notes = " | ".join(conflicts) if conflicts else None

    doc_id = new_id()
    now = utc_now_iso()
    checksum = hashlib.sha256(raw_bytes).hexdigest()
    auth_clones_json = json.dumps(authorized_clone_ids or [])

    conn.execute(
        """
        INSERT INTO knowledge_documents
        (id, organization_id, uploaded_by, folder, title, file_format, source_reference,
         confidentiality_level, authorized_clone_ids, valid_from, valid_until,
         processing_status, conflict_notes, current_version, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
        """,
        (
            doc_id,
            organization_id,
            uploaded_by,
            folder,
            title,
            file_format.lower(),
            source_reference,
            confidentiality_level,
            auth_clones_json,
            valid_from,
            valid_until,
            status,
            conflict_notes,
            now,
            now,
        ),
    )

    conn.execute(
        """
        INSERT INTO document_versions
        (id, document_id, version_number, checksum_sha256, storage_key, extracted_text, created_by, created_at)
        VALUES (?, ?, 1, ?, ?, ?, ?, ?)
        """,
        (new_id(), doc_id, checksum, f"s3://clonia-docs/{organization_id}/{doc_id}/v1", extracted, uploaded_by, now),
    )

    chunks = chunk_text(extracted)
    for idx, ch in enumerate(chunks):
        conn.execute(
            """
            INSERT INTO document_chunks
            (id, organization_id, document_id, version_number, chunk_index, content, metadata, created_at)
            VALUES (?, ?, ?, 1, ?, ?, ?, ?)
            """,
            (
                new_id(),
                organization_id,
                doc_id,
                idx,
                ch,
                json.dumps({"title": title, "folder": folder, "version": 1}, ensure_ascii=False),
                now,
            ),
        )

    approval_id = None
    if conflicts:
        approval_id = new_id()
        conn.execute(
            """
            INSERT INTO approvals
            (id, organization_id, action_category, requested_action, reason, recipient_display,
             consequences, context_snapshot, status, expires_at, created_at)
            VALUES (?, ?, 'knowledge_conflict', ?, ?, 'Administrador de Base de Conocimiento',
                    'El clon retendrá respuestas automáticas sobre el dato en conflicto hasta confirmar versión vigente.',
                    ?, 'pendiente', ?, ?)
            """,
            (
                approval_id,
                organization_id,
                f"Confirmar documento vigente ante conflicto en '{title}'",
                conflict_notes,
                json.dumps({"document_id": doc_id, "conflicts": conflicts}, ensure_ascii=False),
                now,
                now,
            ),
        )

    return {
        "document_id": doc_id,
        "title": title,
        "folder": folder,
        "version_number": 1,
        "chunks_indexed": len(chunks),
        "processing_status": status,
        "conflicts": conflicts,
        "approval_id": approval_id,
    }


def add_document_version(
    conn: Any,
    organization_id: str,
    document_id: str,
    updated_by: str,
    file_format: str,
    raw_bytes: bytes,
) -> Dict[str, Any]:
    """Crea una nueva versión auditable del documento conservando el historial completo."""
    doc = conn.execute(
        "SELECT * FROM knowledge_documents WHERE id = ? AND organization_id = ?",
        (document_id, organization_id),
    ).fetchone()
    if not doc:
        raise ValueError("Documento no encontrado en esta organización.")

    extracted = extract_text_from_bytes(raw_bytes, file_format)
    if not extracted:
        raise ValueError("No se pudo extraer texto de la nueva versión.")

    next_ver = int(doc["current_version"]) + 1
    conflicts = detect_price_contradictions(
        conn, organization_id, extracted, doc["title"], exclude_document_id=document_id
    )
    status = "conflict_detected" if conflicts else "indexed"
    now = utc_now_iso()
    checksum = hashlib.sha256(raw_bytes).hexdigest()

    conn.execute(
        """
        UPDATE knowledge_documents
        SET current_version = ?, file_format = ?, processing_status = ?, conflict_notes = ?, updated_at = ?
        WHERE id = ?
        """,
        (next_ver, file_format.lower(), status, " | ".join(conflicts) if conflicts else None, now, document_id),
    )
    conn.execute(
        """
        INSERT INTO document_versions
        (id, document_id, version_number, checksum_sha256, storage_key, extracted_text, created_by, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            new_id(),
            document_id,
            next_ver,
            checksum,
            f"s3://clonia-docs/{organization_id}/{document_id}/v{next_ver}",
            extracted,
            updated_by,
            now,
        ),
    )
    chunks = chunk_text(extracted)
    for idx, ch in enumerate(chunks):
        conn.execute(
            """
            INSERT INTO document_chunks
            (id, organization_id, document_id, version_number, chunk_index, content, metadata, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                new_id(),
                organization_id,
                document_id,
                next_ver,
                idx,
                ch,
                json.dumps({"title": doc["title"], "folder": doc["folder"], "version": next_ver}, ensure_ascii=False),
                now,
            ),
        )
    return {
        "document_id": document_id,
        "version_number": next_ver,
        "chunks_indexed": len(chunks),
        "processing_status": status,
        "conflicts": conflicts,
    }


def resolve_document_conflict(conn: Any, organization_id: str, document_id: str, keep_active: bool = True) -> Dict[str, Any]:
    doc = conn.execute(
        "SELECT id, title FROM knowledge_documents WHERE id = ? AND organization_id = ?",
        (document_id, organization_id),
    ).fetchone()
    if not doc:
        raise ValueError("Documento no encontrado.")
    new_status = "indexed" if keep_active else "error"
    now = utc_now_iso()
    conn.execute(
        "UPDATE knowledge_documents SET processing_status = ?, conflict_notes = NULL, updated_at = ? WHERE id = ?",
        (new_status, now, document_id),
    )
    return {"document_id": document_id, "processing_status": new_status}


def semantic_search_knowledge(
    conn: Any,
    organization_id: str,
    query: str,
    clone_id: Optional[str] = None,
    top_k: int = 4,
) -> List[Dict[str, Any]]:
    q_vec = Counter(_tokenize(query))
    today_str = datetime.now(timezone.utc).date().isoformat()
    rows = conn.execute(
        """
        SELECT dc.id, dc.document_id, dc.version_number, dc.content, kd.title, kd.folder,
               kd.source_reference, kd.authorized_clone_ids, kd.processing_status, kd.conflict_notes,
               kd.valid_until
        FROM document_chunks dc
        JOIN knowledge_documents kd ON kd.id = dc.document_id AND dc.version_number = kd.current_version
        WHERE dc.organization_id = ? AND kd.processing_status != 'error'
        """,
        (organization_id,),
    ).fetchall()

    scored: List[Dict[str, Any]] = []
    for r in rows:
        if r["valid_until"] and str(r["valid_until"]) < today_str:
            continue
        allowed_clones = json.loads(r["authorized_clone_ids"] or "[]")
        if allowed_clones and clone_id and clone_id not in allowed_clones:
            continue
        sim = _cosine_similarity(q_vec, Counter(_tokenize(r["content"] + " " + r["title"])))
        if sim > 0.05:
            scored.append(
                {
                    "chunk_id": r["id"],
                    "document_id": r["document_id"],
                    "version_number": r["version_number"],
                    "title": r["title"],
                    "folder": r["folder"],
                    "source_reference": r["source_reference"],
                    "processing_status": r["processing_status"],
                    "conflict_notes": r["conflict_notes"],
                    "content": r["content"],
                    "score": round(sim, 4),
                }
            )
    scored.sort(key=lambda x: x["score"], reverse=True)
    return scored[:top_k]


def save_memory(
    conn: Any,
    organization_id: str,
    memory_scope: str,
    memory_key: str,
    memory_value: str,
    contact_id: Optional[str] = None,
    conversation_id: Optional[str] = None,
    expires_at: Optional[str] = None,
) -> Dict[str, Any]:
    if memory_scope not in ("personal", "commercial", "customer", "temporal"):
        raise ValueError("Tipo de memoria inválido.")
    if memory_scope == "customer" and not contact_id:
        raise ValueError("La memoria de cliente requiere obligatoriamente contact_id para aislamiento.")
    if memory_scope == "temporal" and not conversation_id:
        raise ValueError("La memoria temporal requiere conversation_id.")
    mem_id = new_id()
    now = utc_now_iso()
    conn.execute(
        """
        INSERT INTO memories
        (id, organization_id, memory_scope, contact_id, conversation_id, memory_key, memory_value, is_active, expires_at, created_at, updated_at)
        VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?, ?, ?)
        """,
        (mem_id, organization_id, memory_scope, contact_id, conversation_id, memory_key, memory_value, expires_at, now, now),
    )
    return {"id": mem_id, "memory_scope": memory_scope, "memory_key": memory_key}


def update_or_deactivate_memory(
    conn: Any,
    organization_id: str,
    memory_id: str,
    new_value: Optional[str] = None,
    is_active: Optional[bool] = None,
) -> Dict[str, Any]:
    row = conn.execute(
        "SELECT * FROM memories WHERE id = ? AND organization_id = ?",
        (memory_id, organization_id),
    ).fetchone()
    if not row:
        raise ValueError("Memoria no encontrada en esta organización.")
    val = new_value if new_value is not None else row["memory_value"]
    act = (1 if is_active else 0) if is_active is not None else int(row["is_active"])
    conn.execute(
        "UPDATE memories SET memory_value = ?, is_active = ?, updated_at = ? WHERE id = ?",
        (val, act, utc_now_iso(), memory_id),
    )
    return {"id": memory_id, "memory_value": val, "is_active": bool(act)}


def get_isolated_memories(
    conn: Any,
    organization_id: str,
    contact_id: Optional[str] = None,
    conversation_id: Optional[str] = None,
    include_personal_owner: bool = False,
) -> Dict[str, List[Dict[str, str]]]:
    """Recupera memorias activas no expiradas garantizando aislamiento estricto entre clientes."""
    now_iso = utc_now_iso()
    exp_clause = "AND (expires_at IS NULL OR expires_at > ?)"
    result: Dict[str, List[Dict[str, str]]] = {
        "commercial": [],
        "customer": [],
        "temporal": [],
        "personal": [],
    }
    comm_rows = conn.execute(
        f"SELECT id, memory_key, memory_value FROM memories WHERE organization_id = ? AND memory_scope = 'commercial' AND is_active = 1 {exp_clause}",
        (organization_id, now_iso),
    ).fetchall()
    result["commercial"] = [dict(r) for r in comm_rows]

    if include_personal_owner:
        pers_rows = conn.execute(
            f"SELECT id, memory_key, memory_value FROM memories WHERE organization_id = ? AND memory_scope = 'personal' AND is_active = 1 {exp_clause}",
            (organization_id, now_iso),
        ).fetchall()
        result["personal"] = [dict(r) for r in pers_rows]

    if contact_id:
        cust_rows = conn.execute(
            f"SELECT id, memory_key, memory_value FROM memories WHERE organization_id = ? AND memory_scope = 'customer' AND contact_id = ? AND is_active = 1 {exp_clause}",
            (organization_id, contact_id, now_iso),
        ).fetchall()
        result["customer"] = [dict(r) for r in cust_rows]

    if conversation_id:
        temp_rows = conn.execute(
            f"SELECT id, memory_key, memory_value FROM memories WHERE organization_id = ? AND memory_scope = 'temporal' AND conversation_id = ? AND is_active = 1 {exp_clause}",
            (organization_id, conversation_id, now_iso),
        ).fetchall()
        result["temporal"] = [dict(r) for r in temp_rows]

    return result
