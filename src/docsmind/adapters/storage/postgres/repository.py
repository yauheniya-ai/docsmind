"""Writes/reads the domain objects (`domain/documents.py`) to/from Postgres,
via the Core `Table`s in `tables.py`.

This is intentionally broader than the `VectorStore` port in `domain/ports.py`
— `VectorStore` only covers the hybrid-search-relevant subset (`upsert_chunks`,
`hybrid_search`). Writing a `Document`/`DocumentVersion`/`Section`/`Image`
graph on ingest is a separate concern from searching chunks, so it lives here
as its own class rather than being forced into that Protocol. `PostgresRepository`
implements `VectorStore` (see `upsert_chunks`/`hybrid_search` below) as one
part of what it does, not the whole of it.
"""

from __future__ import annotations

import json
from uuid import UUID

from sqlalchemy import Text, bindparam, cast, delete, func, insert, select, text, update
from sqlalchemy.dialects.postgresql import ARRAY
from sqlalchemy.dialects.postgresql import UUID as PGUUID

from docsmind.adapters.storage.postgres.engine import get_sessionmaker
from docsmind.adapters.storage.postgres.tables import (
    chunk_embeddings as chunk_embeddings_table,
)
from docsmind.adapters.storage.postgres.tables import (
    chunks as chunks_table,
)
from docsmind.adapters.storage.postgres.tables import (
    document_versions as document_versions_table,
)
from docsmind.adapters.storage.postgres.tables import (
    documents as documents_table,
)
from docsmind.adapters.storage.postgres.tables import (
    images as images_table,
)
from docsmind.adapters.storage.postgres.tables import (
    sections as sections_table,
)
from docsmind.adapters.storage.postgres.tables import (
    tables as tables_table,
)
from docsmind.config import DocsmindConfig
from docsmind.domain.documents import (
    Chunk,
    Document,
    DocumentStats,
    DocumentVersion,
    ParsedDocument,
)

# How many leading vector components `get_chunks` returns as a preview.
_EMBEDDING_PREVIEW_DIMS = 16


class PostgresRepository:
    def __init__(self, config: DocsmindConfig) -> None:
        self.config = config
        self._sessionmaker = get_sessionmaker(config)

    async def create_document(self, document: Document) -> None:
        async with self._sessionmaker() as session:
            await session.execute(
                insert(documents_table).values(
                    id=document.id,
                    collection=document.collection,
                    title=document.title,
                    tenant_id=document.tenant_id,
                    created_at=document.created_at,
                )
            )
            await session.commit()

    async def create_version(
        self, version: DocumentVersion, *, full_text: str = "", stats: DocumentStats | None = None
    ) -> None:
        async with self._sessionmaker() as session:
            await session.execute(
                insert(document_versions_table).values(
                    id=version.id,
                    document_id=version.document_id,
                    label=version.label,
                    effective_date=version.effective_date,
                    content_hash=version.content_hash,
                    supersedes_id=version.supersedes_id,
                    blob_uri=version.blob_uri,
                    created_at=version.created_at,
                    full_text=full_text or None,
                    char_count=stats.char_count if stats else None,
                    word_count=stats.word_count if stats else None,
                    token_count_estimate=stats.token_count_estimate if stats else None,
                )
            )
            await session.commit()

    async def save_parsed(self, parsed: ParsedDocument) -> None:
        """Bulk-insert everything a `Parser` produced for one version:
        sections first (chunks/images reference them via foreign key), then
        images, then chunks. All in one transaction — a parse that produced
        1000 chunks shouldn't leave the DB with 400 of them if something
        fails partway through.
        """
        async with self._sessionmaker() as session:
            if parsed.sections:
                await session.execute(
                    insert(sections_table),
                    [
                        {
                            "id": s.id,
                            "version_id": s.version_id,
                            "parent_id": s.parent_id,
                            "path": s.path,
                            "heading": s.heading,
                            "number": s.number,
                            "page_start": s.page_start,
                            "page_end": s.page_end,
                            "ordinal": s.ordinal,
                        }
                        for s in parsed.sections
                    ],
                )
            if parsed.images:
                await session.execute(
                    insert(images_table),
                    [
                        {
                            "id": img.id,
                            "version_id": img.version_id,
                            "page_number": img.page_number,
                            "bbox_x0": img.bbox[0],
                            "bbox_y0": img.bbox[1],
                            "bbox_x1": img.bbox[2],
                            "bbox_y1": img.bbox[3],
                            "uri": img.uri,
                            "width": img.width,
                            "height": img.height,
                            "format": img.format,
                            "phash": img.phash,
                            "caption": img.caption,
                            "caption_model": img.caption_model,
                            "captioned_at": img.captioned_at,
                        }
                        for img in parsed.images
                    ],
                )
            if parsed.chunks:
                await session.execute(
                    insert(chunks_table),
                    [self._chunk_row(c) for c in parsed.chunks],
                )
            if parsed.tables:
                await session.execute(
                    insert(tables_table),
                    [
                        {
                            "id": t.id,
                            "version_id": t.version_id,
                            "page_number": t.page_number,
                            "bbox_x0": t.bbox[0],
                            "bbox_y0": t.bbox[1],
                            "bbox_x1": t.bbox[2],
                            "bbox_y1": t.bbox[3],
                            "uri": t.uri,
                            "width": t.width,
                            "height": t.height,
                            "format": t.format,
                            "phash": t.phash,
                        }
                        for t in parsed.tables
                    ],
                )
            await session.commit()

    @staticmethod
    def _chunk_row(chunk: Chunk, embedding: list[float] | None = None) -> dict:
        return {
            "id": chunk.id,
            "version_id": chunk.version_id,
            "section_id": chunk.section_id,
            "chunk_type": chunk.chunk_type.value,
            "content": chunk.content,
            "image_id": chunk.image_id,
            "embedding": embedding,
            "embedding_model": chunk.embedding_model,
            "page_start": chunk.page_start,
            "page_end": chunk.page_end,
        }

    # -- VectorStore port ----------------------------------------------------
    # Everything below satisfies `domain.ports.VectorStore`. Note `upsert_chunks`
    # is for *re-embedding* existing chunk rows (e.g. once captions land, or
    # you switch embedding models) — `save_parsed` above is what inserts the
    # rows in the first place, without embeddings, straight from a parse.

    async def upsert_chunks(self, chunks: list[Chunk], embeddings: list[list[float]]) -> None:
        async with self._sessionmaker() as session:
            for chunk, embedding in zip(chunks, embeddings, strict=True):
                await self._put_embedding(session, chunk.id, chunk.embedding_model or self.config.embedding_model, embedding)
            await session.commit()

    async def hybrid_search(
        self,
        query: str,
        query_embedding: list[float],
        *,
        version_ids: list[UUID] | None = None,
        chunk_types: list[str] | None = None,
        limit: int = 10,
    ) -> list[Chunk]:
        """Keyword (full-text) and vector (cosine) results fused with
        reciprocal rank fusion. Falls back to whichever leg has results."""
        from docsmind.domain.documents import ChunkType
        from docsmind.retrieval.fusion import reciprocal_rank_fusion
        from docsmind.retrieval.keyword import build_tsquery

        pool = max(limit * 3, 20)
        tsquery = build_tsquery(query)
        keyword = (
            await self.keyword_search(tsquery, version_ids=version_ids, limit=pool) if tsquery else []
        )
        vector = await self.vector_search(query_embedding, version_ids=version_ids, limit=pool)
        fused = reciprocal_rank_fusion([keyword, vector], limit=limit * 3 if chunk_types else limit)
        if chunk_types:
            fused = [r for r in fused if r.get("chunk_type", "text") in chunk_types][:limit]
        return [
            Chunk(
                id=r["chunk_id"],
                version_id=r["version_id"],
                chunk_type=ChunkType(r.get("chunk_type", "text")),
                content=r["content"],
                page_start=r["page_start"],
                page_end=r["page_end"],
            )
            for r in fused
        ]

    # -- agent retrieval ------------------------------------------------------
    # Read-only queries the Mind's tools run: keyword (Postgres full-text) and,
    # once chunks have embeddings (see `enrichment/`), vector search. Fusion of
    # the two lives in `retrieval/fusion.py`; the tools call these methods,
    # not SQL.

    async def list_catalog(self, version_ids: list[UUID] | None = None) -> list[dict]:
        """One row per version (optionally restricted), with the page count
        derived from its chunks — what the agent sees as "the register"."""
        pages = (
            select(
                chunks_table.c.version_id,
                func.max(func.coalesce(chunks_table.c.page_end, chunks_table.c.page_start)).label(
                    "page_count"
                ),
            )
            .group_by(chunks_table.c.version_id)
            .subquery()
        )
        stmt = (
            select(
                documents_table.c.id.label("document_id"),
                documents_table.c.title,
                documents_table.c.collection,
                document_versions_table.c.id,
                document_versions_table.c.label,
                document_versions_table.c.created_at,
                document_versions_table.c.word_count,
                document_versions_table.c.content_hash,
                pages.c.page_count,
            )
            .select_from(
                document_versions_table.join(
                    documents_table, documents_table.c.id == document_versions_table.c.document_id
                ).outerjoin(pages, pages.c.version_id == document_versions_table.c.id)
            )
            .order_by(documents_table.c.title, document_versions_table.c.created_at)
        )
        if version_ids is not None:
            stmt = stmt.where(document_versions_table.c.id.in_(version_ids))
        async with self._sessionmaker() as session:
            result = await session.execute(stmt)
            return [dict(row) for row in result.mappings().all()]

    _SEARCH_SQL = text(
        """
        SELECT c.id AS chunk_id, c.version_id, c.page_start, c.page_end, c.content, c.chunk_type,
               ts_rank_cd(c.tsv, q.query, 32) AS rank
        FROM chunks c, to_tsquery('english', :query) AS q(query)
        WHERE c.tsv @@ q.query
          AND (CAST(:filter_versions AS boolean) IS FALSE OR c.version_id = ANY(:version_ids))
        ORDER BY rank DESC, c.page_start
        LIMIT :limit
        """
    ).bindparams(bindparam("version_ids", type_=ARRAY(PGUUID(as_uuid=True))))

    async def keyword_search(
        self, tsquery: str, *, version_ids: list[UUID] | None = None, limit: int = 8
    ) -> list[dict]:
        """Full-text matches ranked by cover density. `tsquery` must already
        be a safe `to_tsquery` expression (see `retrieval.keyword.build_tsquery`)."""
        async with self._sessionmaker() as session:
            result = await session.execute(
                self._SEARCH_SQL,
                {
                    "query": tsquery,
                    "filter_versions": version_ids is not None,
                    "version_ids": version_ids or [],
                    "limit": limit,
                },
            )
            return [dict(row) for row in result.mappings().all()]

    async def grep_chunks(
        self, needle: str, *, version_ids: list[UUID] | None = None, limit: int = 12
    ) -> list[dict]:
        """Case-insensitive literal substring match — for exact phrases,
        clause numbers and identifiers that stemming-based search blurs."""
        escaped = needle.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        stmt = (
            select(
                chunks_table.c.id.label("chunk_id"),
                chunks_table.c.version_id,
                chunks_table.c.page_start,
                chunks_table.c.page_end,
                chunks_table.c.content,
            )
            .where(chunks_table.c.content.ilike(f"%{escaped}%", escape="\\"))
            .order_by(chunks_table.c.version_id, chunks_table.c.page_start)
            .limit(limit)
        )
        if version_ids is not None:
            stmt = stmt.where(chunks_table.c.version_id.in_(version_ids))
        async with self._sessionmaker() as session:
            result = await session.execute(stmt)
            return [dict(row) for row in result.mappings().all()]

    async def get_chunks_for_pages(self, version_id: UUID, start_page: int, end_page: int) -> list[dict]:
        stmt = (
            select(
                chunks_table.c.id.label("chunk_id"),
                chunks_table.c.page_start,
                chunks_table.c.page_end,
                chunks_table.c.content,
            )
            .where(
                chunks_table.c.version_id == version_id,
                chunks_table.c.page_start <= end_page,
                func.coalesce(chunks_table.c.page_end, chunks_table.c.page_start) >= start_page,
            )
            .order_by(chunks_table.c.page_start, chunks_table.c.id)
        )
        async with self._sessionmaker() as session:
            result = await session.execute(stmt)
            return [dict(row) for row in result.mappings().all()]

    # -- vector search + on-demand enrichment ---------------------------------
    # Embeddings and image captions are created on demand (`enrichment/`), so
    # every read here has to cope with "nothing embedded yet".

    _STATUS_SQL = text(
        """
        SELECT v.id AS version_id,
          (SELECT count(*) FROM chunks c
            WHERE c.version_id = v.id AND c.content <> '') AS chunks_total,
          (SELECT count(*) FROM chunks c
            WHERE c.version_id = v.id AND c.content <> ''
              AND EXISTS (SELECT 1 FROM chunk_embeddings e WHERE e.chunk_id = c.id AND e.model = :model)) AS chunks_embedded,
          (SELECT count(*) FROM images i WHERE i.version_id = v.id) AS images_total,
          (SELECT count(*) FROM images i
            WHERE i.version_id = v.id AND i.caption IS NOT NULL) AS images_captioned
        FROM document_versions v
        WHERE CAST(:filter_versions AS boolean) IS FALSE OR v.id = ANY(:version_ids)
        """
    ).bindparams(bindparam("version_ids", type_=ARRAY(PGUUID(as_uuid=True))))

    async def enrichment_status(self, model: str, version_ids: list[UUID] | None = None) -> list[dict]:
        """Per-version counts: embeddable chunks (non-empty text) and how many
        already carry an embedding from `model`; images and how many have a
        caption (an empty caption means "looked at, nothing worth saying")."""
        async with self._sessionmaker() as session:
            result = await session.execute(
                self._STATUS_SQL,
                {"model": model, "filter_versions": version_ids is not None, "version_ids": version_ids or []},
            )
            return [dict(row) for row in result.mappings().all()]

    _TO_EMBED_SQL = text(
        """
        SELECT c.id, c.content
        FROM chunks c
        WHERE c.content <> ''
          AND NOT EXISTS (SELECT 1 FROM chunk_embeddings e WHERE e.chunk_id = c.id AND e.model = :model)
          AND (CAST(:filter_versions AS boolean) IS FALSE OR c.version_id = ANY(:version_ids))
          AND (CAST(:after AS uuid) IS NULL OR c.id > CAST(:after AS uuid))
        ORDER BY c.id
        LIMIT :limit
        """
    ).bindparams(
        bindparam("version_ids", type_=ARRAY(PGUUID(as_uuid=True))),
        bindparam("after", type_=PGUUID(as_uuid=True)),
    )

    async def fetch_chunks_to_embed(
        self,
        model: str,
        *,
        version_ids: list[UUID] | None = None,
        after_id: UUID | None = None,
        limit: int = 200,
    ) -> list[dict]:
        """Chunks that still need an embedding from `model`, ordered by id.
        Pass the last id as `after_id` to page through without writing; when
        writing as you go, just ask for the first page again each time."""
        async with self._sessionmaker() as session:
            result = await session.execute(
                self._TO_EMBED_SQL,
                {
                    "model": model,
                    "filter_versions": version_ids is not None,
                    "version_ids": version_ids or [],
                    "after": after_id,
                    "limit": limit,
                },
            )
            return [dict(row) for row in result.mappings().all()]

    @staticmethod
    async def _put_embedding(session, chunk_id: UUID, model: str, vector: list[float]) -> None:
        """Store (or refresh) the embedding of `chunk_id` from `model`. Other models' embeddings are left alone."""
        await session.execute(
            text(
                "INSERT INTO chunk_embeddings (chunk_id, model, dims, embedding) "
                "VALUES (:chunk_id, :model, :dims, CAST(:embedding AS vector)) "
                "ON CONFLICT (chunk_id, model) DO UPDATE "
                "SET dims = EXCLUDED.dims, embedding = EXCLUDED.embedding, created_at = now()"
            ),
            {
                "chunk_id": chunk_id,
                "model": model,
                "dims": len(vector),
                "embedding": "[" + ",".join(f"{x:.7g}" for x in vector) + "]",
            },
        )

    async def save_embeddings(self, items: list[tuple[UUID, list[float]]], model: str) -> None:
        """Add the embeddings of `model` next to those already stored (one row per chunk and model)."""
        if not items:
            return
        async with self._sessionmaker() as session:
            for cid, vec in items:
                await self._put_embedding(session, cid, model, vec)
            await session.commit()

    async def count_embedded(self, model: str, version_ids: list[UUID] | None = None) -> int:
        stmt = (
            select(func.count())
            .select_from(chunk_embeddings_table.join(chunks_table, chunks_table.c.id == chunk_embeddings_table.c.chunk_id))
            .where(chunk_embeddings_table.c.model == model)
        )
        if version_ids is not None:
            stmt = stmt.where(chunks_table.c.version_id.in_(version_ids))
        async with self._sessionmaker() as session:
            return int((await session.execute(stmt)).scalar_one())

    async def vector_search(
        self,
        embedding: list[float],
        *,
        model: str | None = None,
        version_ids: list[UUID] | None = None,
        limit: int = 10,
    ) -> list[dict]:
        """Nearest chunks by cosine distance, same row shape as `keyword_search`.

        Searches the embeddings of one model (`model`, default the configured one) in `chunk_embeddings`.
        Queries `embedding::halfvec(N)` because that is what the partial HNSW indexes are built on
        (migration 0009) — pgvector indexes cap at 2000 dimensions for `vector` but 4000 for `halfvec`.
        """
        dims = int(self.config.embedding_dimensions)
        model = model or self.config.embedding_model
        literal = "[" + ",".join(f"{x:.7g}" for x in embedding) + "]"
        sql = text(
            f"""
            SELECT c.id AS chunk_id, c.version_id, c.page_start, c.page_end, c.content, c.chunk_type,
                   (e.embedding::halfvec({dims}) <=> CAST(:q AS halfvec({dims}))) AS distance
            FROM chunk_embeddings e
            JOIN chunks c ON c.id = e.chunk_id
            WHERE e.model = :model AND e.dims = :dims
              AND (CAST(:filter_versions AS boolean) IS FALSE OR c.version_id = ANY(:version_ids))
            ORDER BY e.embedding::halfvec({dims}) <=> CAST(:q AS halfvec({dims}))
            LIMIT :limit
            """
        ).bindparams(bindparam("version_ids", type_=ARRAY(PGUUID(as_uuid=True))))
        async with self._sessionmaker() as session:
            result = await session.execute(
                sql,
                {
                    "q": literal,
                    "model": model,
                    "dims": dims,
                    "filter_versions": version_ids is not None,
                    "version_ids": version_ids or [],
                    "limit": limit,
                },
            )
            return [dict(row) for row in result.mappings().all()]

    async def fetch_images_to_caption(
        self, *, version_ids: list[UUID] | None = None, after_id: UUID | None = None, limit: int = 200
    ) -> list[dict]:
        stmt = (
            select(
                images_table.c.id,
                images_table.c.version_id,
                images_table.c.page_number,
                images_table.c.uri,
                images_table.c.width,
                images_table.c.height,
                images_table.c.format,
            )
            .where(images_table.c.caption.is_(None))
            .order_by(images_table.c.id)
            .limit(limit)
        )
        if version_ids is not None:
            stmt = stmt.where(images_table.c.version_id.in_(version_ids))
        if after_id is not None:
            stmt = stmt.where(images_table.c.id > after_id)
        async with self._sessionmaker() as session:
            result = await session.execute(stmt)
            return [dict(row) for row in result.mappings().all()]

    async def save_caption(self, image_id: UUID, caption: str, model: str) -> None:
        """Record a caption and make it searchable: the image's chunk gets the
        caption as its content (the generated `tsv` follows) and loses any old
        embedding so the next embed run picks it up. An empty caption just
        marks the image as handled (too small, or decorative)."""
        async with self._sessionmaker() as session:
            await session.execute(
                images_table.update()
                .where(images_table.c.id == image_id)
                .values(caption=caption, caption_model=model, captioned_at=func.now())
            )
            if caption:
                image_chunks = select(chunks_table.c.id).where(
                    chunks_table.c.image_id == image_id, chunks_table.c.chunk_type == "image"
                )
                # the content changed, so embeddings of the old content (any model) no longer describe it
                await session.execute(delete(chunk_embeddings_table).where(chunk_embeddings_table.c.chunk_id.in_(image_chunks)))
                await session.execute(
                    chunks_table.update()
                    .where(chunks_table.c.image_id == image_id, chunks_table.c.chunk_type == "image")
                    .values(content=caption, embedding=None, embedding_model=None)
                )
            await session.commit()

    # -- read helpers, mainly for sanity-checking what actually landed -------

    async def count_chunks(self, version_id: UUID) -> int:
        async with self._sessionmaker() as session:
            result = await session.execute(
                select(chunks_table.c.id).where(chunks_table.c.version_id == version_id)
            )
            return len(result.fetchall())

    async def list_versions(self) -> list[dict]:
        """One row per ingested `DocumentVersion`, joined back to its
        `Document` — this is how you find a `version_id` to pass to
        `get_sections`/`get_chunks`/`get_full_text` without already knowing it."""
        async with self._sessionmaker() as session:
            stmt = (
                select(
                    documents_table.c.id.label("document_id"),
                    documents_table.c.title,
                    documents_table.c.collection,
                    document_versions_table.c.id,
                    document_versions_table.c.label,
                    document_versions_table.c.created_at,
                    document_versions_table.c.char_count,
                    document_versions_table.c.word_count,
                )
                .select_from(
                    document_versions_table.join(
                        documents_table, documents_table.c.id == document_versions_table.c.document_id
                    )
                )
                .order_by(document_versions_table.c.created_at)
            )
            result = await session.execute(stmt)
            return [dict(row) for row in result.mappings().all()]

    async def get_version(self, version_id: UUID) -> dict | None:
        """Metadata for one version, joined back to its parent `Document` —
        everything the detail view needs besides full text/outline/chunks."""
        async with self._sessionmaker() as session:
            stmt = (
                select(
                    documents_table.c.id.label("document_id"),
                    documents_table.c.title,
                    documents_table.c.collection,
                    document_versions_table.c.id,
                    document_versions_table.c.label,
                    document_versions_table.c.created_at,
                    document_versions_table.c.char_count,
                    document_versions_table.c.word_count,
                    document_versions_table.c.token_count_estimate,
                    document_versions_table.c.blob_uri,
                )
                .select_from(
                    document_versions_table.join(
                        documents_table, documents_table.c.id == document_versions_table.c.document_id
                    )
                )
                .where(document_versions_table.c.id == version_id)
            )
            result = await session.execute(stmt)
            row = result.mappings().first()
            return dict(row) if row else None

    async def get_version_by_content_hash(self, content_hash: str) -> dict | None:
        """Look up an already-ingested version by its file content hash —
        used *before* parsing to detect "this exact file is already here"
        without wastefully re-extracting images/tables first. Returns the
        same shape as `get_version` (joined back to the parent `Document`)."""
        async with self._sessionmaker() as session:
            stmt = (
                select(
                    documents_table.c.id.label("document_id"),
                    documents_table.c.title,
                    documents_table.c.collection,
                    document_versions_table.c.id,
                    document_versions_table.c.label,
                    document_versions_table.c.created_at,
                )
                .select_from(
                    document_versions_table.join(
                        documents_table, documents_table.c.id == document_versions_table.c.document_id
                    )
                )
                .where(document_versions_table.c.content_hash == content_hash)
            )
            result = await session.execute(stmt)
            row = result.mappings().first()
            return dict(row) if row else None

    async def delete_version(self, version_id: UUID) -> bool:
        """Delete one `DocumentVersion` and everything that hangs off it
        (sections/images/tables/chunks all have `ON DELETE CASCADE` back to
        `document_versions` — see migrations 0001-0003). Useful for clearing
        out a version that was ingested before a pipeline fix (e.g. the
        image-dedup / table-persistence fixes) so it can be cleanly
        re-ingested. Does *not* delete the parent `Document` row, even if
        this was its only version — `documents` rows are cheap and harmless
        to leave orphaned, and deleting them too would cascade-delete any
        sibling versions.

        Returns True if a row was deleted, False if `version_id` didn't exist.
        """
        async with self._sessionmaker() as session:
            result = await session.execute(
                delete(document_versions_table).where(document_versions_table.c.id == version_id)
            )
            await session.commit()
            return result.rowcount > 0

    async def update_version_metadata(
        self,
        version_id: UUID,
        *,
        title: str | None = None,
        collection: str | None = None,
        label: str | None = None,
    ) -> bool:
        """Rename what is normally given at ingest time: the version `label` (on the version) and the
        `title` / `collection` (on its parent document). A value of None is left as it is. Returns
        False if `version_id` does not exist."""
        async with self._sessionmaker() as session:
            found = (
                await session.execute(
                    select(document_versions_table.c.document_id).where(document_versions_table.c.id == version_id)
                )
            ).first()
            if found is None:
                return False
            document_fields = {k: v for k, v in (("title", title), ("collection", collection)) if v is not None}
            if document_fields:
                await session.execute(
                    update(documents_table).where(documents_table.c.id == found[0]).values(**document_fields)
                )
            if label is not None:
                await session.execute(
                    update(document_versions_table).where(document_versions_table.c.id == version_id).values(label=label)
                )
            await session.commit()
            return True

    async def get_full_text(self, version_id: UUID) -> str | None:
        async with self._sessionmaker() as session:
            result = await session.execute(
                select(document_versions_table.c.full_text).where(
                    document_versions_table.c.id == version_id
                )
            )
            row = result.first()
            return row[0] if row else None

    async def get_normalized_text(self, version_id: UUID) -> str | None:
        async with self._sessionmaker() as session:
            result = await session.execute(
                select(document_versions_table.c.normalized_text).where(
                    document_versions_table.c.id == version_id
                )
            )
            row = result.first()
            return row[0] if row else None

    async def set_normalized_text(self, version_id: UUID, text: str) -> None:
        async with self._sessionmaker() as session:
            await session.execute(
                update(document_versions_table)
                .where(document_versions_table.c.id == version_id)
                .values(normalized_text=text)
            )
            await session.commit()

    async def get_sections(self, version_id: UUID) -> list[dict]:
        """The saved section tree for one version, in document order — the
        same shape `examples/parse_pdf_demo.py` prints, but read back from
        Postgres instead of a fresh parse."""
        async with self._sessionmaker() as session:
            stmt = (
                select(sections_table)
                .where(sections_table.c.version_id == version_id)
                .order_by(sections_table.c.ordinal)
            )
            result = await session.execute(stmt)
            return [dict(row) for row in result.mappings().all()]

    async def get_chunks(self, version_id: UUID, *, page: int | None = None) -> list[dict]:
        """Chunks for one version, in page order. Pass `page` to see only
        one page's chunk(s) — most pages are exactly one chunk; a dense page
        may be several.

        Embedded chunks also carry `embedding_model`, `embedding_dims` and a
        short `embedding_preview` (the first few components); the full vector
        is served by `get_chunk_embedding`, so listing stays small."""
        async with self._sessionmaker() as session:
            stmt = (
                select(
                    chunks_table.c.id,
                    chunks_table.c.chunk_type,
                    chunks_table.c.content,
                    chunks_table.c.image_id,
                    chunks_table.c.page_start,
                    chunks_table.c.page_end,
                    chunk_embeddings_table.c.model.label("embedding_model"),
                    # pgvector's text form ("[0.1,0.2,...]") is valid JSON.
                    cast(chunk_embeddings_table.c.embedding, Text).label("embedding_text"),
                )
                .select_from(
                    chunks_table.outerjoin(
                        chunk_embeddings_table,
                        (chunk_embeddings_table.c.chunk_id == chunks_table.c.id)
                        & (chunk_embeddings_table.c.model == self.config.embedding_model),
                    )
                )
                .where(chunks_table.c.version_id == version_id)
                .order_by(chunks_table.c.page_start)
            )
            if page is not None:
                stmt = stmt.where(chunks_table.c.page_start == page)
            result = await session.execute(stmt)
            rows = []
            for row in result.mappings().all():
                item = dict(row)
                raw = item.pop("embedding_text")
                if raw is None:
                    item["embedding_dims"] = None
                    item["embedding_preview"] = None
                else:
                    vector = json.loads(raw)
                    item["embedding_dims"] = len(vector)
                    item["embedding_preview"] = vector[:_EMBEDDING_PREVIEW_DIMS]
                rows.append(item)
            return rows

    async def get_chunk_embedding(self, version_id: UUID, chunk_id: UUID) -> list[float] | None:
        """The full embedding vector of one chunk from the configured model, or None if it has none."""
        async with self._sessionmaker() as session:
            stmt = (
                select(cast(chunk_embeddings_table.c.embedding, Text))
                .select_from(chunk_embeddings_table.join(chunks_table, chunks_table.c.id == chunk_embeddings_table.c.chunk_id))
                .where(
                    chunks_table.c.version_id == version_id,
                    chunks_table.c.id == chunk_id,
                    chunk_embeddings_table.c.model == self.config.embedding_model,
                )
            )
            raw = (await session.execute(stmt)).scalar_one_or_none()
            return None if raw is None else json.loads(raw)

    async def get_images(self, version_id: UUID) -> list[dict]:
        """Saved images for one version, in page order — `uri` is a
        `file://...` (or other `BlobStore`-specific) URI; the server layer
        resolves these into servable URLs, not this repository."""
        async with self._sessionmaker() as session:
            stmt = (
                select(images_table)
                .where(images_table.c.version_id == version_id)
                .order_by(images_table.c.page_number)
            )
            result = await session.execute(stmt)
            return [dict(row) for row in result.mappings().all()]

    async def get_tables(self, version_id: UUID) -> list[dict]:
        """Saved extracted tables (rendered as images) for one version, in
        page order."""
        async with self._sessionmaker() as session:
            stmt = (
                select(tables_table)
                .where(tables_table.c.version_id == version_id)
                .order_by(tables_table.c.page_number)
            )
            result = await session.execute(stmt)
            return [dict(row) for row in result.mappings().all()]