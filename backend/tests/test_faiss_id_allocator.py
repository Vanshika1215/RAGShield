"""
Comprehensive Tests for Centralized FAISS ID Allocator & Monotonic Synchronization:

TEST MATRIX:
[1/7] Zero and Negative Count Validation (SQLite Real DB)
[2/7] Empty Database Initial Allocation (SQLite Real DB)
[3/7] Existing Records Sequential Allocation (SQLite Real DB)
[4/7] SQLite Disk Persistence Across Process Restart (SQLite Real DB)
[5/7] PostgreSQL Mock: Sequence Ahead & Lock Acquisition (Mocked PG Dialect)
[6/7] PostgreSQL Mock: Sequence Behind & Advancement (Mocked PG Dialect)
[7/7] PostgreSQL Mock: Allocation Mutual Exclusion via Advisory Lock (Mocked PG Dialect)

NOTE ON TEST REALISM:
Tests [1]-[4] execute directly against the real SQLite storage database on disk.
Tests [5]-[7] execute via mocked SQLAlchemy dialects because no local PostgreSQL
server daemon is running. These verify SQL string generation, parameter binding,
and advisory lock invocation, but do NOT replace live multi-client PostgreSQL stress testing.
"""
import sys
from pathlib import Path
from unittest.mock import MagicMock, call

# Add backend directory to sys.path
backend_dir = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(backend_dir))

from app.core.database import SessionLocal, Base, engine
from app.models.document import Document, DocumentChunk, FAISSIDTracker
from app.core.faiss_id_allocator import (
    allocate_next_faiss_ids,
    sync_faiss_id_sequence,
    FAISS_ID_LOCK_KEY
)

def run_allocator_tests():
    print("=" * 75)
    print("RAGShield: FAISS ID Allocator & Monotonic Synchronization Test Suite")
    print("=" * 75)

    # 0. Clean and initialize database
    Base.metadata.create_all(bind=engine)
    db = SessionLocal()
    db.query(DocumentChunk).delete()
    db.query(Document).delete()
    db.query(FAISSIDTracker).delete()
    db.commit()

    try:
        # [1/7] Zero and Negative Count Handling
        print("[1/7] [SQLite REAL] Testing zero and negative count handling...")
        assert allocate_next_faiss_ids(db, 0) == [], "Zero count must return empty list"
        assert allocate_next_faiss_ids(db, -10) == [], "Negative count must return empty list"
        print("      PASS: allocate_next_faiss_ids handled non-positive counts safely.")

        # [2/7] Empty Database Initial Allocation
        print("[2/7] [SQLite REAL] Testing empty database allocation & tracker initialization...")
        next_id_empty = sync_faiss_id_sequence(db)
        assert next_id_empty == 1, f"Expected next ID to be 1 on empty DB, got {next_id_empty}"
        batch_1 = allocate_next_faiss_ids(db, 3)
        assert batch_1 == [1, 2, 3], f"Expected [1, 2, 3], got {batch_1}"
        
        # Verify tracker was created on disk
        tracker_row = db.query(FAISSIDTracker).filter(FAISSIDTracker.id == 1).first()
        assert tracker_row is not None, "faiss_id_tracker row must exist on disk"
        assert tracker_row.next_faiss_id == 4, f"Expected tracker next_faiss_id=4, got {tracker_row.next_faiss_id}"
        print(f"      PASS: Allocated {batch_1}. Persistent tracker on disk set to {tracker_row.next_faiss_id}.")

        # Store chunks for batch 1
        doc1 = Document(filename="doc1.pdf", original_name="doc1.pdf")
        db.add(doc1)
        db.flush()
        chunks1 = [
            DocumentChunk(document_id=doc1.id, chunk_index=i, content=f"Chunk {i}", faiss_id=f_id)
            for i, f_id in enumerate(batch_1)
        ]
        db.add_all(chunks1)
        db.commit()

        # [3/7] Existing Records Sequential Allocation
        print("[3/7] [SQLite REAL] Testing continuation with existing records...")
        next_id_existing = sync_faiss_id_sequence(db)
        assert next_id_existing == 4
        batch_2 = allocate_next_faiss_ids(db, 2)
        assert batch_2 == [4, 5], f"Expected [4, 5], got {batch_2}"
        
        doc2 = Document(filename="doc2.pdf", original_name="doc2.pdf")
        db.add(doc2)
        db.flush()
        chunks2 = [
            DocumentChunk(document_id=doc2.id, chunk_index=i, content=f"Chunk {i}", faiss_id=f_id)
            for i, f_id in enumerate(batch_2)
        ]
        db.add_all(chunks2)
        db.commit()
        print(f"      PASS: Batch 2 allocated {batch_2} cleanly continuing sequence.")

        # [4/7] SQLite Disk Persistence Across Process Restart (Highest IDs Deleted)
        print("[4/7] [SQLite REAL] Testing persistence across process restart after highest IDs deleted...")
        # Delete doc2 (which held IDs 4 and 5)
        db.delete(doc2)
        db.commit()
        
        # Simulate complete process termination: close DB session entirely
        db.close()
        
        # Reopen brand-new session from disk (simulating new application process boot)
        fresh_db = SessionLocal()
        
        # Verify database max is now 3, but faiss_id_tracker on disk still has 6
        disk_tracker = fresh_db.query(FAISSIDTracker).filter(FAISSIDTracker.id == 1).first()
        assert disk_tracker.next_faiss_id == 6, f"Expected tracker on disk to preserve 6, got {disk_tracker.next_faiss_id}"
        
        # Run startup sync on fresh session
        synced_next = sync_faiss_id_sequence(fresh_db)
        assert synced_next == 6, f"Expected next ID to stay at 6 (never move backwards), got {synced_next}"

        # Allocate next batch: must allocate [6, 7] and NEVER reuse deleted 4 or 5
        batch_3 = allocate_next_faiss_ids(fresh_db, 2)
        assert batch_3 == [6, 7], f"Expected [6, 7], got {batch_3}"
        assert set(batch_3).isdisjoint({4, 5}), "CRITICAL ERROR: Deleted IDs were recycled!"
        print(f"      PASS: Allocated {batch_3}. IDs 4 and 5 were NOT recycled after simulated restart.")

        # Clean up doc1
        fresh_db.delete(doc1)
        fresh_db.commit()
        fresh_db.close()

        # [5/7] PostgreSQL Mock: Sequence Ahead & Lock Acquisition
        print("[5/7] [PostgreSQL MOCK] Testing PostgreSQL sequence ahead & advisory lock acquisition...")
        mock_pg_ahead = MagicMock()
        mock_pg_ahead.bind.dialect.name = "postgresql"
        # DB max is 50, but sequence current next value is already 100
        mock_pg_ahead.query.return_value.scalar.return_value = 50
        mock_pg_ahead.execute.return_value.first.return_value = (99, True)  # last_val=99, is_called=True -> next is 100

        result_ahead = sync_faiss_id_sequence(mock_pg_ahead)
        assert result_ahead == 100
        
        # Verify advisory lock was acquired
        executed_sqls = [str(call_args[0][0]) for call_args in mock_pg_ahead.execute.call_args_list]
        assert any("pg_advisory_xact_lock" in s for s in executed_sqls), "pg_advisory_xact_lock MUST be acquired!"
        # Verify setval was NOT called (monotonic safety)
        assert not any("setval" in s for s in executed_sqls), "setval must NOT be called when sequence is ahead!"
        print("      PASS: PostgreSQL advisory lock acquired; sequence was NOT moved backwards.")

        # [6/7] PostgreSQL Mock: Sequence Behind & Safe Advancement
        print("[6/7] [PostgreSQL MOCK] Testing PostgreSQL sequence behind (Safe forward advancement)...")
        mock_pg_behind = MagicMock()
        mock_pg_behind.bind.dialect.name = "postgresql"
        # DB max is 200, but sequence is at 10
        mock_pg_behind.query.return_value.scalar.return_value = 200
        mock_pg_behind.execute.return_value.first.return_value = (10, True)

        result_behind = sync_faiss_id_sequence(mock_pg_behind)
        assert result_behind == 201
        
        executed_sqls_behind = [str(call_args[0][0]) for call_args in mock_pg_behind.execute.call_args_list]
        assert any("pg_advisory_xact_lock" in s for s in executed_sqls_behind)
        assert any("setval" in s for s in executed_sqls_behind), "setval MUST be called to advance sequence forward!"
        print("      PASS: PostgreSQL sequence advanced forward to 201 safely under advisory lock.")

        # [7/7] PostgreSQL Mock: Allocation Mutual Exclusion via Advisory Lock
        print("[7/7] [PostgreSQL MOCK] Testing allocate_next_faiss_ids acquires matching advisory lock...")
        mock_pg_alloc = MagicMock()
        mock_pg_alloc.bind.dialect.name = "postgresql"
        mock_pg_alloc.execute.return_value.scalars.return_value.all.return_value = [501, 502, 503]

        allocated_pg = allocate_next_faiss_ids(mock_pg_alloc, 3)
        assert allocated_pg == [501, 502, 503]
        
        alloc_sqls = [str(call_args[0][0]) for call_args in mock_pg_alloc.execute.call_args_list]
        assert any("pg_advisory_xact_lock" in s for s in alloc_sqls), "allocate_next_faiss_ids MUST acquire advisory lock!"
        assert any("generate_series" in s for s in alloc_sqls)
        print(f"      PASS: Allocation acquired advisory lock ({FAISS_ID_LOCK_KEY}) and allocated {allocated_pg}.")

    finally:
        pass

    print("=" * 75)
    print("ALL 7 FAISS ID ALLOCATOR TESTS PASSED SUCCESSFULLY!")
    print("=" * 75)

if __name__ == "__main__":
    run_allocator_tests()
