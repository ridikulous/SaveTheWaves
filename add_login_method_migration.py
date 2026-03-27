
from db import Database

def migrate_add_login_method():
    """Add login_method column to existing accounts table and set values"""
    conn = Database.get_conn()
    try:
        with conn.cursor() as cur:
            # Check if login_method column already exists
            cur.execute("""
                SELECT column_name 
                FROM information_schema.columns 
                WHERE table_name = 'accounts' AND column_name = 'login_method'
            """)
            
            if not cur.fetchone():
                print("Adding login_method column to accounts table...")
                
                # Add the column with default value
                cur.execute("""
                    ALTER TABLE accounts 
                    ADD COLUMN login_method TEXT DEFAULT 'traditional'
                """)
                
                # Update existing accounts based on their password patterns
                cur.execute("""
                    UPDATE accounts 
                    SET login_method = 'google' 
                    WHERE password LIKE 'google_oauth_%'
                """)
                
                cur.execute("""
                    UPDATE accounts 
                    SET login_method = 'passkey' 
                    WHERE password LIKE 'passkey_auth_%'
                """)
                
                # Clean up the passwords for OAuth/Passkey users
                cur.execute("""
                    UPDATE accounts 
                    SET password = 'google_placeholder' 
                    WHERE login_method = 'google'
                """)
                
                cur.execute("""
                    UPDATE accounts 
                    SET password = 'passkey_placeholder' 
                    WHERE login_method = 'passkey'
                """)
                
                conn.commit()
                print("Migration completed successfully!")
                
                # Show results
                cur.execute("SELECT login_method, COUNT(*) FROM accounts GROUP BY login_method")
                results = cur.fetchall()
                print("Account types after migration:")
                for login_method, count in results:
                    print(f"  {login_method}: {count} accounts")
            else:
                print("login_method column already exists, skipping migration")
                
    except Exception as e:
        conn.rollback()
        print(f"Migration failed: {e}")
        raise
    finally:
        Database.put_conn(conn)

if __name__ == "__main__":
    migrate_add_login_method()
