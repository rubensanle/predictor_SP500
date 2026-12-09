"""Biblioteca de conocimiento: documentos clasificados, búsqueda con citas, duplicados, caducidad y contradicciones.

Cada documento guarda de dónde viene, qué tipo de información contiene y qué uso puede tener para el modelo.
La información aportada por usuarios se trata SIEMPRE como contenido no confiable: se guarda y se cita, pero sus
instrucciones nunca se ejecutan y su clasificación inicial es «pendiente de verificación» salvo fuente oficial.

Visibilidad: `account_id = NULL` es la biblioteca base compartida (de solo lectura para los usuarios); cualquier otro
documento es privado de su cuenta. La búsqueda es BM25 sobre fragmentos (sin servicios externos).
"""
from __future__ import annotations

import hashlib
import math
import re
import unicodedata
from collections import Counter
from datetime import datetime, timezone
from urllib.parse import urlparse

from sqlalchemy import and_, delete, insert, or_, select, update

from src.assistant import db
from src.utils.config import get_config

DOC_TYPES = ("articulo", "informe", "paper", "dato_oficial", "noticia", "opinion", "libro", "carta_inversor",
             "nota_usuario", "transcripcion", "web", "otro")
INFO_CLASSES = ("hecho_verificado", "dato_oficial", "investigacion", "opinion", "hipotesis", "interpretacion",
                "pendiente_verificacion", "contradictoria")
INFO_CLASS_LABEL = {"hecho_verificado": "Hecho verificado", "dato_oficial": "Dato oficial",
                    "investigacion": "Investigación", "opinion": "Opinión", "hipotesis": "Hipótesis",
                    "interpretacion": "Interpretación", "pendiente_verificacion": "Pendiente de verificación",
                    "contradictoria": "Información contradictoria"}
CATEGORIES = ("macro", "tipos", "inflacion", "empleo", "sentimiento", "volatilidad", "resultados", "geopolitica",
              "tecnico", "valoracion", "credito", "liquidez", "inversores", "otro")
RELIABILITY = ("alta", "media", "baja", "desconocida")
MODEL_UTILITY = ("ninguna", "contexto", "posible_variable", "en_laboratorio", "incorporada", "descartada")
VERIFICATION = ("sin_verificar", "parcialmente_verificada", "verificada", "refutada")
EXPERIMENT_STATUS = ("no_aplica", "propuesta", "en_curso", "aprobada", "rechazada")

_OFFICIAL = ("federalreserve.gov", "bls.gov", "bea.gov", "treasury.gov", "sec.gov", "census.gov", "ecb.europa.eu",
             "europa.eu", "ine.es", "bde.es", "imf.org", "oecd.org", "bis.org", "stlouisfed.org", "worldbank.org",
             "boe.es", "cnmv.es", "eurostat.ec.europa.eu", "newyorkfed.org", "cbo.gov")
_ACADEMIC = ("nber.org", "ssrn.com", "arxiv.org", "jstor.org", "sciencedirect.com", "aeaweb.org", "wiley.com",
             "springer.com", "tandfonline.com", "repec.org", "cfainstitute.org")
_PRESS = ("reuters.com", "bloomberg.com", "ft.com", "wsj.com", "economist.com", "apnews.com", "cnbc.com",
          "expansion.com", "cincodias.elpais.com", "elpais.com", "eleconomista.es", "nytimes.com", "barrons.com",
          "marketwatch.com", "spglobal.com", "morningstar.com", "vanguard.com", "blackrock.com")
_LOW = ("reddit.com", "x.com", "twitter.com", "youtube.com", "tiktok.com", "facebook.com", "instagram.com",
        "t.me", "medium.com", "seekingalpha.com", "stocktwits.com", "forocoches.com", "investing.com")

_STOP = set("""a al algo ante antes como con contra cual cuando de del desde donde durante e el ella ellas ellos en
entre era es esa ese eso esta este esto estos fue ha han hasta hay la las le les lo los mas me mi muy no nos o os
otra otro para pero por porque que se sea segun ser si sin sobre su sus tambien te tiene tu un una uno unos y ya
the of and to in is it that for on as with by be are was this from at or an not have has but which their its they
""".split())


class LibraryError(ValueError):
    pass


def _cfg() -> dict:
    return (get_config().get("assistant", {}) or {}).get("library", {}) or {}


# ---------------------------------------------------------------------------------------------- texto
def fold(s: str) -> str:
    s = unicodedata.normalize("NFKD", s.lower())
    return "".join(ch for ch in s if not unicodedata.combining(ch))


def tokenize(s: str) -> list[str]:
    toks = re.findall(r"[a-z0-9]{2,}", fold(s or ""))
    out = []
    for t in toks:
        if t in _STOP:
            continue
        if len(t) > 4 and t.endswith("es"):
            t = t[:-2]
        elif len(t) > 3 and t.endswith("s"):
            t = t[:-1]
        out.append(t)
    return out


def normalize_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "")).strip()


def content_hash(text: str) -> str:
    return hashlib.sha256(fold(normalize_text(text)).encode("utf-8")).hexdigest()


def chunk_text(text: str, size: int | None = None, overlap: int | None = None) -> list[str]:
    cfg = _cfg()
    size = int(size or cfg.get("chunk_chars", 1200))
    overlap = int(overlap if overlap is not None else cfg.get("chunk_overlap", 200))
    text = (text or "").strip()
    if len(text) <= size:
        return [text] if text else []
    chunks, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            cut = max(text.rfind("\n", start + size // 2, end), text.rfind(". ", start + size // 2, end))
            if cut > start:
                end = cut + 1
        chunks.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [c for c in chunks if c]


# ---------------------------------------------------------------------------------------------- fiabilidad
def source_reliability(url: str | None = None, source_name: str | None = None) -> tuple[str, str]:
    """Heurística inicial de fiabilidad de la fuente (el usuario o el administrador pueden corregirla)."""
    host = (urlparse(url).hostname or "").lower() if url else ""
    if host:
        def match(lst):
            return any(host == d or host.endswith("." + d) for d in lst)
        if match(_OFFICIAL) or host.endswith(".gov") or host.endswith(".gob.es"):
            return "alta", f"Fuente oficial ({host})."
        if match(_ACADEMIC) or host.endswith(".edu"):
            return "alta", f"Fuente académica o profesional ({host}); conviene revisar si está publicada con revisión."
        if match(_PRESS):
            return "media", f"Medio o entidad financiera reconocida ({host}): buena para hechos recientes; sus " \
                            "opiniones y previsiones siguen siendo opiniones."
        if match(_LOW):
            return "baja", f"Red social, foro o plataforma abierta ({host}): no verificada por terceros."
        return "desconocida", f"Fuente no catalogada ({host})."
    if source_name:
        return "desconocida", "Sin URL: fiabilidad por determinar."
    return "desconocida", "Aportado por el usuario sin fuente identificada."


def is_stale(category: str, published_at: str | None, ingested_at: str | None, now: datetime | None = None) -> bool:
    months = (_cfg().get("stale_months") or {}).get(category, 12)
    if not months:
        return False
    ref = published_at or ingested_at
    if not ref:
        return False
    try:
        d = datetime.fromisoformat(str(ref)[:10]).replace(tzinfo=timezone.utc)
    except ValueError:
        return False
    now = now or datetime.now(timezone.utc)
    return (now - d).days > months * 30.4


# ---------------------------------------------------------------------------------------------- alta / edición
def _visible(account_id: int | None):
    t = db.documents.c
    return or_(t.account_id.is_(None), t.account_id == account_id) if account_id is not None else t.account_id.is_(None)


def _check(value, allowed, name):
    if value not in allowed:
        raise LibraryError(f"{name} no válido: {value}. Opciones: {', '.join(allowed)}")


def add_document(account_id: int | None, title: str, text: str, *, source_name: str | None = None,
                 url: str | None = None, author: str | None = None, published_at: str | None = None,
                 doc_type: str = "otro", info_class: str | None = None, category: str = "otro",
                 related_variables: list[str] | None = None, model_utility: str = "contexto",
                 summary: str | None = None, tags: list[str] | None = None, source_reliability_override: str | None = None,
                 verification_status: str | None = None, engine=None) -> dict:
    cfg = _cfg()
    text = (text or "").strip()
    if not text:
        raise LibraryError("El documento no tiene texto")
    max_chars = int(cfg.get("max_document_chars", 400_000))
    truncated = len(text) > max_chars
    text = text[:max_chars]
    title = normalize_text(title)[:300] or "Sin título"
    _check(doc_type, DOC_TYPES, "Tipo de documento")
    _check(category, CATEGORIES, "Categoría")
    _check(model_utility, MODEL_UTILITY, "Utilidad para el modelo")
    rel, note = source_reliability(url, source_name)
    if source_reliability_override:
        _check(source_reliability_override, RELIABILITY, "Fiabilidad")
        rel, note = source_reliability_override, "Fiabilidad indicada manualmente."
    if info_class is None:
        info_class = "dato_oficial" if (rel == "alta" and doc_type == "dato_oficial") else "pendiente_verificacion"
    _check(info_class, INFO_CLASSES, "Clase de información")
    verification_status = verification_status or "sin_verificar"
    _check(verification_status, VERIFICATION, "Estado de verificación")
    h = content_hash(text)
    eng = engine or db.get_engine()
    with eng.begin() as c:
        t = db.documents.c
        same_owner = t.account_id.is_(None) if account_id is None else t.account_id == account_id
        dup = c.execute(select(t.id, t.title).where(and_(same_owner, t.content_hash == h,
                                                          t.archived.is_(False)))).first()
        if dup:
            return {"id": int(dup.id), "created": False, "duplicate_of": int(dup.id),
                    "message": f"Ya estaba en la biblioteca como «{dup.title}»."}
    near = find_near_duplicate(account_id, text, engine=eng)
    with eng.begin() as c:
        res = c.execute(insert(db.documents).values(
            account_id=account_id, title=title, source_name=(source_name or "")[:200] or None,
            url=(url or "")[:1000] or None, author=(author or "")[:200] or None,
            published_at=(published_at or "")[:32] or None, ingested_at=db.now_utc(), doc_type=doc_type,
            info_class=info_class, category=category, source_reliability=rel, reliability_note=note,
            related_variables_json=db.dumps(related_variables or []), model_utility=model_utility,
            verification_status=verification_status, experiment_status="no_aplica", content_hash=h,
            near_duplicate_of=near["id"] if near else None, contradicts_json=db.dumps([]),
            summary=(summary or "")[:4000] or None, text=text, tags_json=db.dumps(tags or []), archived=False))
        doc_id = int(res.inserted_primary_key[0])
        chunks = chunk_text(text)
        if chunks:
            c.execute(insert(db.chunks), [{"document_id": doc_id, "account_id": account_id, "idx": i, "text": ch}
                                          for i, ch in enumerate(chunks)])
    _INDEX_CACHE.clear()
    out = {"id": doc_id, "created": True, "chunks": len(chunks), "source_reliability": rel,
           "reliability_note": note, "info_class": info_class, "truncated": truncated}
    if near:
        out["near_duplicate_of"] = near
    return out


def find_near_duplicate(account_id: int | None, text: str, engine=None) -> dict | None:
    """Documento visible más parecido si supera el umbral de similitud (TF-IDF, coseno)."""
    thr = float(_cfg().get("near_duplicate_threshold", 0.85))
    eng = engine or db.get_engine()
    with eng.connect() as c:
        rows = c.execute(select(db.documents.c.id, db.documents.c.title, db.documents.c.text)
                         .where(and_(_visible(account_id), db.documents.c.archived.is_(False)))
                         .order_by(db.documents.c.id.desc()).limit(2000)).fetchall()
    if not rows:
        return None
    vecs = _tfidf_vectors([r.text[:20000] for r in rows] + [text[:20000]])
    query = vecs.pop()
    if not query:
        return None
    sims = [_cosine(query, v) for v in vecs]
    i = max(range(len(sims)), key=sims.__getitem__)
    if sims[i] >= thr:
        return {"id": int(rows[i].id), "title": rows[i].title, "similarity": round(float(sims[i]), 3)}
    return None


_TFIDF_TOKEN = re.compile(r"(?u)\b\w\w+\b")


def _tfidf_vectors(corpus: list[str]) -> list[dict]:
    """TF-IDF con normalización L2, igual que el TfidfVectorizer por defecto de scikit-learn (idf suavizado), pero
    sin dependencias: la app publicada no instala scikit-learn."""
    docs = [Counter(_TFIDF_TOKEN.findall(fold(t))) for t in corpus]
    n = len(docs)
    df = Counter()
    for d in docs:
        df.update(d.keys())
    idf = {w: math.log((1 + n) / (1 + c)) + 1.0 for w, c in df.items()}
    out = []
    for d in docs:
        v = {w: tf * idf[w] for w, tf in d.items()}
        norm = math.sqrt(sum(x * x for x in v.values()))
        out.append({w: x / norm for w, x in v.items()} if norm else {})
    return out


def _cosine(a: dict, b: dict) -> float:
    if len(a) > len(b):
        a, b = b, a
    return sum(x * b.get(w, 0.0) for w, x in a.items())


_EDITABLE = {"title", "source_name", "url", "author", "published_at", "doc_type", "info_class", "category",
             "source_reliability", "reliability_note", "model_utility", "verification_status", "experiment_status",
             "summary", "related_variables", "tags"}


def update_document(account_id: int, doc_id: int, is_admin: bool = False, engine=None, **fields) -> None:
    """Corrige la clasificación de un documento propio (la biblioteca base solo la edita un administrador)."""
    bad = set(fields) - _EDITABLE
    if bad:
        raise LibraryError(f"Campos no editables: {', '.join(sorted(bad))}")
    checks = {"doc_type": DOC_TYPES, "info_class": INFO_CLASSES, "category": CATEGORIES,
              "source_reliability": RELIABILITY, "model_utility": MODEL_UTILITY,
              "verification_status": VERIFICATION, "experiment_status": EXPERIMENT_STATUS}
    vals = {}
    for k, v in fields.items():
        if k in checks:
            _check(v, checks[k], k)
        if k in ("related_variables", "tags"):
            vals[f"{k}_json"] = db.dumps(list(v or []))
        else:
            vals[k] = v
    eng = engine or db.get_engine()
    with eng.begin() as c:
        row = c.execute(select(db.documents.c.account_id).where(db.documents.c.id == doc_id)).first()
        if row is None or (row.account_id is None and not is_admin) or (
                row.account_id is not None and row.account_id != account_id):
            raise LibraryError("Documento no encontrado o sin permiso para editarlo")
        if vals:
            c.execute(update(db.documents).where(db.documents.c.id == doc_id).values(**vals))


def mark_contradiction(account_id: int, doc_a: int, doc_b: int, note: str, engine=None) -> None:
    """Registra que dos documentos se contradicen (en ambos sentidos) y los marca como contradictorios."""
    eng = engine or db.get_engine()
    with eng.begin() as c:
        rows = {r.id: r for r in c.execute(select(db.documents).where(and_(
            db.documents.c.id.in_([doc_a, doc_b]), _visible(account_id)))).fetchall()}
        if len(rows) != 2:
            raise LibraryError("Documentos no encontrados")
        for me, other in ((doc_a, doc_b), (doc_b, doc_a)):
            r = rows[me]
            if r.account_id is None:
                continue  # la biblioteca base no se modifica desde una cuenta
            lst = db.loads(r.contradicts_json, []) or []
            lst = [x for x in lst if x.get("doc_id") != other] + [{"doc_id": other, "note": note[:500],
                                                                  "at": db.now_utc()}]
            c.execute(update(db.documents).where(db.documents.c.id == me).values(
                contradicts_json=db.dumps(lst), info_class="contradictoria"))


def list_documents(account_id: int | None, include_shared: bool = True, include_archived: bool = False,
                   engine=None) -> list[dict]:
    eng = engine or db.get_engine()
    t = db.documents.c
    cond = _visible(account_id) if include_shared else (t.account_id == account_id)
    if not include_archived:
        cond = and_(cond, t.archived.is_(False))
    cols = [x for x in db.documents.c if x.name != "text"]
    with eng.connect() as c:
        rows = c.execute(select(*cols).where(cond).order_by(t.id.desc())).fetchall()
    return [_doc_view(dict(r._mapping)) for r in rows]


def get_document(account_id: int | None, doc_id: int, engine=None) -> dict | None:
    eng = engine or db.get_engine()
    with eng.connect() as c:
        r = c.execute(select(db.documents).where(and_(db.documents.c.id == doc_id, _visible(account_id)))).first()
    return _doc_view(dict(r._mapping)) if r else None


def _doc_view(d: dict) -> dict:
    d["related_variables"] = db.loads(d.pop("related_variables_json", None), []) or []
    d["tags"] = db.loads(d.pop("tags_json", None), []) or []
    d["contradicts"] = db.loads(d.pop("contradicts_json", None), []) or []
    d["shared"] = d.get("account_id") is None
    d["stale"] = is_stale(d.get("category", "otro"), d.get("published_at"), d.get("ingested_at"))
    d["info_class_label"] = INFO_CLASS_LABEL.get(d.get("info_class"), d.get("info_class"))
    return d


def archive_document(account_id: int, doc_id: int, archived: bool = True, engine=None) -> bool:
    eng = engine or db.get_engine()
    with eng.begin() as c:
        res = c.execute(update(db.documents).where(and_(db.documents.c.id == doc_id,
                                                        db.documents.c.account_id == account_id))
                        .values(archived=archived))
    _INDEX_CACHE.clear()
    return res.rowcount > 0


def delete_document(account_id: int, doc_id: int, engine=None) -> bool:
    eng = engine or db.get_engine()
    with eng.begin() as c:
        own = c.execute(select(db.documents.c.id).where(and_(db.documents.c.id == doc_id,
                                                              db.documents.c.account_id == account_id))).first()
        if not own:
            return False
        c.execute(delete(db.chunks).where(db.chunks.c.document_id == doc_id))
        c.execute(delete(db.documents).where(db.documents.c.id == doc_id))
    _INDEX_CACHE.clear()
    return True


# ---------------------------------------------------------------------------------------------- búsqueda BM25
class _BM25:
    def __init__(self, docs: list[list[str]], k1: float = 1.5, b: float = 0.75):
        self.k1, self.b = k1, b
        self.tf = [Counter(d) for d in docs]
        self.len = [len(d) for d in docs]
        self.avg = (sum(self.len) / len(self.len)) if self.len else 0.0
        df = Counter()
        for d in self.tf:
            df.update(d.keys())
        n = len(docs)
        self.idf = {w: math.log(1 + (n - f + 0.5) / (f + 0.5)) for w, f in df.items()}

    def scores(self, q: list[str]) -> list[float]:
        out = []
        for tf, ln in zip(self.tf, self.len):
            s = 0.0
            for w in q:
                f = tf.get(w)
                if f:
                    s += self.idf[w] * f * (self.k1 + 1) / (f + self.k1 * (1 - self.b + self.b * ln / (self.avg or 1)))
            out.append(s)
        return out


_INDEX_CACHE: dict = {}


def _index(account_id: int | None, engine) -> tuple[list, _BM25]:
    with engine.connect() as c:
        stamp = c.execute(select(db.chunks.c.id).order_by(db.chunks.c.id.desc()).limit(1)).scalar()
    key = (id(engine), account_id, stamp)
    if key in _INDEX_CACHE:
        return _INDEX_CACHE[key]
    d, ch = db.documents.c, db.chunks.c
    with engine.connect() as c:
        rows = c.execute(select(ch.document_id, ch.idx, ch.text, d.title).join(
            db.documents, db.documents.c.id == ch.document_id).where(
            and_(_visible(account_id), d.archived.is_(False)))).fetchall()
    rows = [dict(r._mapping) for r in rows]
    bm = _BM25([tokenize(r["title"] + " " + r["text"]) for r in rows])
    if len(_INDEX_CACHE) > 32:
        _INDEX_CACHE.clear()
    _INDEX_CACHE[key] = (rows, bm)
    return rows, bm


def search(account_id: int | None, query: str, k: int = 6, category: str | None = None,
           info_class: str | None = None, engine=None) -> list[dict]:
    """Fragmentos más relevantes con los metadatos necesarios para citarlos ([D<id>§<n>])."""
    eng = engine or db.get_engine()
    q = tokenize(query)
    if not q:
        return []
    rows, bm = _index(account_id, eng)
    if not rows:
        return []
    scored = sorted(zip(bm.scores(q), range(len(rows))), reverse=True)
    docs_cache: dict[int, dict] = {}
    out, per_doc = [], Counter()
    for s, i in scored:
        if s <= 0 or len(out) >= max(1, min(k, 20)):
            break
        r = rows[i]
        did = r["document_id"]
        if per_doc[did] >= 2:
            continue
        if did not in docs_cache:
            docs_cache[did] = get_document(account_id, did, engine=eng) or {}
        meta = docs_cache[did]
        if category and meta.get("category") != category:
            continue
        if info_class and meta.get("info_class") != info_class:
            continue
        per_doc[did] += 1
        out.append({"cite": f"D{did}§{r['idx']}", "document_id": did, "chunk": r["idx"], "score": round(s, 3),
                    "title": meta.get("title"), "author": meta.get("author"), "source": meta.get("source_name"),
                    "url": meta.get("url"), "published_at": meta.get("published_at"),
                    "doc_type": meta.get("doc_type"), "info_class": meta.get("info_class_label"),
                    "source_reliability": meta.get("source_reliability"),
                    "verification_status": meta.get("verification_status"), "stale": meta.get("stale"),
                    "shared_base_library": meta.get("shared"), "contradicts": meta.get("contradicts"),
                    "text": r["text"]})
    return out
