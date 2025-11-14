"""
Clean database script - Removes all users, documents, and data
"""
from sqlalchemy import create_engine, text
from config import settings
import sys
import os
import shutil

def clean_database():
    """Delete all data from database and file system"""
    engine = create_engine(settings.DATABASE_URL)

    with engine.connect() as conn:
        try:
            print("🗑️  Starting database cleanup...\n")

            # Delete from tables in correct order (respect foreign keys)
            print("1. Deleting audit logs...")
            result = conn.execute(text("DELETE FROM audit_logs;"))
            conn.commit()
            print(f"   ✓ Deleted {result.rowcount} audit logs")

            print("2. Deleting user sessions...")
            result = conn.execute(text("DELETE FROM user_sessions;"))
            conn.commit()
            print(f"   ✓ Deleted {result.rowcount} sessions")

            print("3. Deleting chat messages...")
            result = conn.execute(text("DELETE FROM chat_messages;"))
            conn.commit()
            print(f"   ✓ Deleted {result.rowcount} chat messages")

            print("4. Deleting document shares...")
            result = conn.execute(text("DELETE FROM document_shares;"))
            conn.commit()
            print(f"   ✓ Deleted {result.rowcount} document shares")

            print("5. Deleting document embeddings...")
            result = conn.execute(text("DELETE FROM document_embeddings;"))
            conn.commit()
            print(f"   ✓ Deleted {result.rowcount} embeddings")

            print("6. Deleting documents...")
            result = conn.execute(text("DELETE FROM documents;"))
            conn.commit()
            print(f"   ✓ Deleted {result.rowcount} documents")

            print("7. Deleting all users...")
            result = conn.execute(text("DELETE FROM users;"))
            conn.commit()
            print(f"   ✓ Deleted {result.rowcount} users")

            print("8. Deleting system settings...")
            result = conn.execute(text("DELETE FROM system_settings;"))
            conn.commit()
            print(f"   ✓ Deleted {result.rowcount} settings")

            # Reset sequences
            print("\n9. Resetting ID sequences...")
            tables = ['users', 'documents', 'chat_messages', 'document_embeddings',
                     'document_shares', 'user_sessions', 'audit_logs', 'system_settings']
            for table in tables:
                try:
                    conn.execute(text(f"ALTER SEQUENCE {table}_id_seq RESTART WITH 1;"))
                except:
                    pass
            conn.commit()
            print("   ✓ Sequences reset")

            print("\n✅ Database cleaned successfully!")
            return True

        except Exception as e:
            print(f"\n❌ Database cleanup failed: {e}")
            conn.rollback()
            return False

def clean_files():
    """Delete uploaded files and ChromaDB data"""
    try:
        print("\n🗑️  Cleaning file system...\n")

        # Clean uploads directory
        upload_dir = "./uploads"
        if os.path.exists(upload_dir):
            file_count = len([f for f in os.listdir(upload_dir) if os.path.isfile(os.path.join(upload_dir, f))])
            for filename in os.listdir(upload_dir):
                file_path = os.path.join(upload_dir, filename)
                if os.path.isfile(file_path):
                    os.unlink(file_path)
            print(f"1. ✓ Deleted {file_count} uploaded files")
        else:
            print("1. ℹ️  Uploads directory doesn't exist")

        # Clean ChromaDB directory
        chroma_dir = "./chroma_db"
        if os.path.exists(chroma_dir):
            shutil.rmtree(chroma_dir)
            os.makedirs(chroma_dir)
            print("2. ✓ Cleaned ChromaDB vector database")
        else:
            os.makedirs(chroma_dir)
            print("2. ✓ Created fresh ChromaDB directory")

        # Clean chroma_data if exists
        chroma_data_dir = "./chroma_data"
        if os.path.exists(chroma_data_dir):
            shutil.rmtree(chroma_data_dir)
            print("3. ✓ Cleaned ChromaDB data directory")

        print("\n✅ File system cleaned successfully!")
        return True

    except Exception as e:
        print(f"\n❌ File system cleanup failed: {e}")
        return False

if __name__ == "__main__":
    print("=" * 60)
    print("DATABASE & FILE SYSTEM CLEANUP")
    print("=" * 60)
    print("\n⚠️  WARNING: This will delete ALL data!")
    print("   - All users")
    print("   - All documents")
    print("   - All chat history")
    print("   - All uploaded files")
    print("   - All vector embeddings")
    print("\n" + "=" * 60 + "\n")

    db_success = clean_database()
    file_success = clean_files()

    if db_success and file_success:
        print("\n" + "=" * 60)
        print("🎉 CLEANUP COMPLETE!")
        print("=" * 60)
        print("\nYour system is now fresh and clean.")
        print("You can create new users and upload documents.\n")
        sys.exit(0)
    else:
        print("\n" + "=" * 60)
        print("⚠️  CLEANUP FAILED")
        print("=" * 60)
        print("\nSome errors occurred. Check logs above.\n")
        sys.exit(1)
