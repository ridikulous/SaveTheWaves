
import os
from db import Database

def migrate_database():
    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            # Check if time_length column exists
            cur.execute("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name = 'events' AND column_name = 'time_length'
            """)
            if not cur.fetchone():
                print("Adding time_length column to events table...")
                cur.execute("""
                    ALTER TABLE events 
                    ADD COLUMN time_length TEXT DEFAULT '2hrs'
                """)
            
            # Check if skill_level column exists
            cur.execute("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name = 'events' AND column_name = 'skill_level'
            """)
            if not cur.fetchone():
                print("Adding skill_level column to events table...")
                cur.execute("""
                    ALTER TABLE events 
                    ADD COLUMN skill_level TEXT DEFAULT '3hrs of experience'
                """)
                
            # Check if event_type column exists
            cur.execute("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name = 'events' AND column_name = 'event_type'
            """)
            if not cur.fetchone():
                print("Adding event_type column to events table...")
                cur.execute("""
                    ALTER TABLE events 
                    ADD COLUMN event_type TEXT DEFAULT 'tank cleaning'
                """)
            
            # Update existing records
            print("Updating existing events with default values...")
            cur.execute("""
                UPDATE events
                SET time_length = '2hrs', skill_level = '3hrs of experience', event_type = 'tank cleaning'
                WHERE time_length IS NULL OR skill_level IS NULL OR event_type IS NULL
            """)
            
            conn.commit()
            print("Migration completed successfully!")
    except Exception as e:
        conn.rollback()
        print(f"Migration failed: {e}")
    finally:
        Database.put_conn(conn)

if __name__ == "__main__":
    migrate_database()
