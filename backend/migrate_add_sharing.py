"""
Migration script to add document sharing and visibility features
"""
from sqlalchemy import create_engine, text
from config import settings
import sys

def run_migration():
    """Add visibility column and document_shares table"""
    engine = create_engine(settings.DATABASE_URL)

    with engine.connect() as conn:
        try:
            print("Starting migration...")

            # Add visibility column to documents table
            print("1. Adding visibility column to documents table...")
            conn.execute(text("""
                ALTER TABLE documents
                ADD COLUMN IF NOT EXISTS visibility VARCHAR DEFAULT 'shared';
            """))
            conn.commit()
            print("   ✓ Visibility column added")

            # Create document_shares table
            print("2. Creating document_shares table...")
            conn.execute(text("""
                CREATE TABLE IF NOT EXISTS document_shares (
                    id SERIAL PRIMARY KEY,
                    document_id INTEGER NOT NULL REFERENCES documents(id) ON DELETE CASCADE,
                    shared_with_user_id INTEGER NOT NULL REFERENCES users(id),
                    permission VARCHAR DEFAULT 'view',
                    created_at TIMESTAMP WITH TIME ZONE DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(document_id, shared_with_user_id)
                );
            """))
            conn.commit()
            print("   ✓ document_shares table created")

            # Create index for performance
            print("3. Creating indexes...")
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_document_shares_document
                ON document_shares(document_id);
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_document_shares_user
                ON document_shares(shared_with_user_id);
            """))
            conn.execute(text("""
                CREATE INDEX IF NOT EXISTS idx_documents_visibility
                ON documents(visibility);
            """))
            conn.commit()
            print("   ✓ Indexes created")

            # Update existing documents to 'shared' visibility
            print("4. Setting existing documents to 'shared' visibility...")
            result = conn.execute(text("""
                UPDATE documents
                SET visibility = 'shared'
                WHERE visibility IS NULL;
            """))
            conn.commit()
            print(f"   ✓ Updated {result.rowcount} documents")

            print("\n✅ Migration completed successfully!")
            return True

        except Exception as e:
            print(f"\n❌ Migration failed: {e}")
            conn.rollback()
            return False

if __name__ == "__main__":
    success = run_migration()
    sys.exit(0 if success else 1)
