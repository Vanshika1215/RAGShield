import logging
from typing import List
from sqlalchemy import text, func
from sqlalchemy.orm import Session
from ..models.document import DocumentChunk, FAISSIDTracker

logger = logging.getLogger(__name__)

# Stable 32-bit integer identifier for PostgreSQL transactional advisory lock
# Guarantees mutual exclusion between allocation and sequence synchronization
FAISS_ID_LOCK_KEY: int = 894371029

def sync_faiss_id_sequence(db: Session) -> int:
    """
    Monotonically synchronizes the FAISS ID allocation sequence with the database.
    
    CRITICAL ARCHITECTURAL GUARANTEES:
    1. NEVER MOVES BACKWARDS: The sequence only advances forward. If the sequence is
       already ahead of the database maximum, it is left untouched.
    2. PREVENTS ID REUSE ACROSS RESTARTS & DELETIONS: 
       - In PostgreSQL: The sequence state is preserved.
       - In SQLite: The high-water mark is persisted to disk in the `faiss_id_tracker` table.
       Deleting the highest records will NEVER recycle those IDs.
    3. MUTUAL EXCLUSION & MULTI-WORKER SAFETY:
       In PostgreSQL, acquires `pg_advisory_xact_lock(FAISS_ID_LOCK_KEY)`. This shares
       the exact same lock key with `allocate_next_faiss_ids()`, completely eliminating
       races between `setval()` and `nextval()`.
    
    Returns:
        The current projected next FAISS ID (integer).
    """
    max_db_id = db.query(func.max(DocumentChunk.faiss_id)).scalar() or 0
    dialect = db.bind.dialect.name if db.bind else "sqlite"

    if dialect == "postgresql":
        # Acquire advisory lock to prevent races with concurrent allocations or multi-worker boots
        db.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": FAISS_ID_LOCK_KEY})

        # Inspect current sequence state without consuming an ID
        seq_row = db.execute(text("SELECT last_value, is_called FROM faiss_id_seq")).first()
        if seq_row:
            last_val = int(seq_row[0])
            is_called = bool(seq_row[1])
            current_seq_next = last_val if not is_called else last_val + 1
        else:
            current_seq_next = 1

        target_next = max(max_db_id + 1, current_seq_next, 1)

        # Advance the sequence ONLY if database records exist ahead of the sequence
        if target_next > current_seq_next:
            db.execute(
                text("SELECT setval('faiss_id_seq', :val, false)"),
                {"val": target_next}
            )
            db.commit()
            logger.info(f"Advanced PostgreSQL faiss_id_seq forward: next ID will be {target_next}.")
            return target_next
        else:
            db.commit()
            logger.info(
                f"PostgreSQL faiss_id_seq is already ahead (next ID: {current_seq_next}, "
                f"DB max: {max_db_id}). Sequence was NOT moved backwards."
            )
            return current_seq_next
    else:
        # SQLite: Persist high-water mark directly to disk via faiss_id_tracker table
        tracker = db.query(FAISSIDTracker).filter(FAISSIDTracker.id == 1).first()
        if not tracker:
            tracker = FAISSIDTracker(id=1, next_faiss_id=max(max_db_id + 1, 1))
            db.add(tracker)
        else:
            tracker.next_faiss_id = max(tracker.next_faiss_id, max_db_id + 1, 1)
        db.commit()
        next_id = tracker.next_faiss_id
        logger.debug(f"SQLite FAISS ID tracker synced to disk: next ID will be {next_id}.")
        return next_id

def allocate_next_faiss_ids(db: Session, count: int) -> List[int]:
    """
    Allocates `count` unique, positive 64-bit integer IDs for FAISS indexing.
    
    - PostgreSQL (Primary / Production):
      Acquires `pg_advisory_xact_lock(FAISS_ID_LOCK_KEY)` and executes atomic `nextval('faiss_id_seq')`
      via `generate_series`.
      
      NON-TRANSACTIONAL CONCURRENCY NOTE:
      PostgreSQL sequences are atomic and non-blocking, but strictly NON-TRANSACTIONAL.
      Once nextval() consumes an ID, that number is permanently spent and will NEVER
      be rolled back, even if the enclosing database transaction aborts or fails.
      Furthermore, under concurrent ingestion across multiple transactions, IDs within
      a single batch are not guaranteed to be strictly consecutive due to interleaving.
      FAISS IndexIDMap2 supports arbitrary non-consecutive int64 IDs without issue.
      
    - SQLite (Local Dev / Offline Testing Only):
      Uses the persistent `faiss_id_tracker` disk table to guarantee that IDs are never recycled,
      even across process restarts.
      
      LIMITATION NOTE:
      SQLite uses local file locking and is intended strictly for single-process local
      development and unit testing. Multi-worker distributed deployments must use PostgreSQL.
    
    Returns:
        List of integer IDs allocated for this transaction.
    """
    if count <= 0:
        return []

    dialect = db.bind.dialect.name if db.bind else "sqlite"

    if dialect == "postgresql":
        # Acquire advisory lock to guarantee synchronization and allocation mutual exclusion
        db.execute(text("SELECT pg_advisory_xact_lock(:lock_id)"), {"lock_id": FAISS_ID_LOCK_KEY})
        sql = text("SELECT nextval('faiss_id_seq') FROM generate_series(1, :count)")
        raw_ids = db.execute(sql, {"count": count}).scalars().all()
        allocated = [int(i) for i in raw_ids]
    else:
        # SQLite persistent disk allocation
        max_db_id = db.query(func.max(DocumentChunk.faiss_id)).scalar() or 0
        tracker = db.query(FAISSIDTracker).filter(FAISSIDTracker.id == 1).first()
        if not tracker:
            tracker = FAISSIDTracker(id=1, next_faiss_id=max(max_db_id + 1, 1))
            db.add(tracker)
            db.flush()

        start_id = max(tracker.next_faiss_id, max_db_id + 1, 1)
        allocated = [start_id + i for i in range(count)]
        tracker.next_faiss_id = allocated[-1] + 1
        db.commit()

    # Validation: Ensure all IDs are unique and strictly positive
    if len(set(allocated)) != count:
        raise ValueError(
            f"CRITICAL: Allocated ID collision detected! Expected {count} unique IDs, got {len(set(allocated))}."
        )
    if any(i <= 0 for i in allocated):
        raise ValueError(f"CRITICAL: Invalid non-positive ID allocated: {allocated}")

    return allocated
