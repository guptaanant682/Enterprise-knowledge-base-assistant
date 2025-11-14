#!/usr/bin/env python3
"""
Migration script to add visibility column to documents table
"""
from sqlalchemy import create_engine, text
from config import settings
import sys

def migrate():
    """Add visibility column to documents table"""
    try:
        engine = create_engine(settings.DATABASE_URL)
        
        with engine.connect() as conn:
            # Check if column already exists
            result = conn.execute(text("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name='documents' AND column_name='visibility'
            """))
            
            if result.fetchone():
                print("✅ Column 'visibility' already exists in documents table")
                return
            
            # Add visibility column with default value
            print("Adding 'visibility' column to documents table...")
            conn.execute(text("""
                ALTER TABLE documents 
                ADD COLUMN visibility VARCHAR DEFAULT 'shared'
            """))
            conn.commit()
            
            print("✅ Successfully added 'visibility' column to documents table")
            print("   Default value: 'shared'")
            
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        sys.exit(1)

if __name__ == "__main__":
    migrate()
