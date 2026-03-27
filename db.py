from math import radians, cos, sin, sqrt, atan2
import os
import psycopg2
from psycopg2.pool import SimpleConnectionPool
import requests
import hashlib
import secrets
def geocode_location(query, format="json", addressdetails=1, limit=1, polygon_geojson=0):
  """
  Geocodes a location using the Nominatim Search API.
  """
  if not query or not query.strip():
    return []
  base_url = "https://nominatim.openstreetmap.org/search"
  params = {
      "q": query,
      "format": format,
      "addressdetails": addressdetails,
      "limit": limit,
      "polygon_geojson": polygon_geojson,
  }
  headers = {
      "User-Agent": "ReplitEventApp/1.0 (https://replit.com)"
  }

  response = requests.get(base_url, params=params, headers=headers)

  if response.status_code == 200:
      return response.json() if format in ["json", "jsonv2", "geojson"] else response.text
  else:
      response.raise_for_status()


class Event:
    def __init__(self, id, title, description, location, date, creator_email, max_participants, description_image="", creator_username="", creator_pic_url="", time_length="", skill_level="", event_type="tank cleaning"):
        self.id = id
        self.title = title
        self.description = description
        self.location = location
        self.date = date
        self.creator_email = creator_email
        self.max_participants = max_participants
        self.description_image = description_image
        self.creator_username = creator_username
        self.creator_pic_url = creator_pic_url
        self.time_length = time_length
        self.skill_level = skill_level
        self.event_type = event_type

class Account:
    def __init__(self, email, username, password, profile_pic_url, account_type, location="", bio="", login_method="traditional"):
        self.email = email
        self.username = username
        self.password = password
        self.profile_pic_url = profile_pic_url
        self.type = account_type
        self.location = location
        self.bio = bio
        self.login_method = login_method

class Database:
    _pool = None

    @staticmethod
    def hash_password(password):
        """Hash a password using SHA-256 with a random salt"""
        # Generate a random salt
        salt = secrets.token_hex(32)
        # Create password hash
        password_hash = hashlib.sha256((password + salt).encode()).hexdigest()
        # Return salt and hash combined
        return f"{salt}${password_hash}"

    @staticmethod
    def verify_password(password, stored_hash):
        """Verify a password against its hash"""
        try:
            salt, hash_part = stored_hash.split('$', 1)
            # Hash the provided password with the stored salt
            password_hash = hashlib.sha256((password + salt).encode()).hexdigest()
            return password_hash == hash_part
        except ValueError:
            # Handle old plain text passwords by direct comparison
            return password == stored_hash

    @classmethod
    def init_pool(cls):
        if cls._pool is None:
            database_url = os.environ['DATABASE_URL']
            # Use connection pooling optimized for Neon (Replit's PostgreSQL provider)
            pooled_url = database_url.replace('.us-east-2', '-pooler.us-east-2')
            try:
                cls._pool = SimpleConnectionPool(
                    1, 10,  # Reduced pool size for better connection management
                    pooled_url,
                    keepalives_idle=600,
                    keepalives_interval=30,
                    keepalives_count=3,
                    connect_timeout=10
                )
                print("Database connection pool initialized successfully")
            except Exception as e:
                print(f"Failed to initialize pooled connection, falling back to direct connection: {e}")
                # Fall back to direct connection if pooled connection fails
                cls._pool = SimpleConnectionPool(
                    1, 10,
                    database_url,
                    keepalives_idle=600,
                    keepalives_interval=30,
                    keepalives_count=3,
                    connect_timeout=10
                )

    @classmethod
    def get_conn(cls, max_retries=3):
        if cls._pool is None:
            cls.init_pool()
        
        # Add retry logic
        retry_count = 0
        while retry_count < max_retries:
            try:
                conn = cls._pool.getconn()
                # Test the connection with a simple query
                with conn.cursor() as cur:
                    cur.execute("SELECT 1")
                return conn
            except (psycopg2.OperationalError, psycopg2.InterfaceError) as e:
                retry_count += 1
                print(f"Database connection error: {e}. Retrying ({retry_count}/{max_retries})...")
                if retry_count >= max_retries:
                    print("Max retries reached. Reinitializing connection pool...")
                    # If we've reached max retries, recreate the pool
                    try:
                        if cls._pool:
                            cls._pool.closeall()
                    except:
                        pass
                    cls._pool = None
                    cls.init_pool()
                    if retry_count == max_retries:
                        # One final attempt with the new pool
                        try:
                            conn = cls._pool.getconn()
                            with conn.cursor() as cur:
                                cur.execute("SELECT 1")
                            return conn
                        except Exception as final_e:
                            print(f"Final connection attempt failed: {final_e}")
                            raise
                # Small delay before retry
                import time
                time.sleep(1)

    @classmethod
    def put_conn(cls, conn):
        try:
            if cls._pool is not None and conn is not None:
                # Check if connection is still valid before returning to pool
                if conn.closed == 0:
                    cls._pool.putconn(conn)
                else:
                    print("Connection was closed, not returning to pool")
        except Exception as e:
            print(f"Error returning connection to pool: {e}")
            # If there's an error returning the connection, try to close it
            try:
                if conn and conn.closed == 0:
                    conn.close()
            except:
                pass

    @staticmethod
    def initialize_tables():
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                # Create personal events table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS personal_events (
                        id SERIAL PRIMARY KEY,
                        title TEXT NOT NULL,
                        description TEXT,
                        location TEXT,
                        date TEXT NOT NULL,
                        user_email TEXT REFERENCES accounts(email),
                        color TEXT DEFAULT '#4CAF50'
                    )
                """)
                
                # Create creator notifications table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS creator_notifications (
                        id SERIAL PRIMARY KEY,
                        message TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        creator_email TEXT REFERENCES accounts(email),
                        event_id INTEGER REFERENCES events(id)
                    )
                """)
                
                # Create check-in tokens table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS checkin_tokens (
                        id SERIAL PRIMARY KEY,
                        token TEXT UNIQUE NOT NULL,
                        event_id INTEGER REFERENCES events(id),
                        participant_email TEXT REFERENCES accounts(email),
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        used BOOLEAN DEFAULT FALSE,
                        expires_at TIMESTAMP
                    )
                """)
                
                # Create attendance records table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS attendance_records (
                        id SERIAL PRIMARY KEY,
                        event_id INTEGER REFERENCES events(id),
                        participant_email TEXT REFERENCES accounts(email),
                        checkin_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        status TEXT DEFAULT 'present',
                        token_id INTEGER REFERENCES checkin_tokens(id)
                    )
                """)
                # Create reviews table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS reviews (
                        id SERIAL PRIMARY KEY,
                        organizer_email TEXT REFERENCES accounts(email),
                        reviewer_email TEXT REFERENCES accounts(email),
                        rating INTEGER CHECK (rating >= 1 AND rating <= 5),
                        comment TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                    )
                """)
                # Create notifications table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS notifications (
                        id SERIAL PRIMARY KEY,
                        message TEXT,
                        created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                        creator_email TEXT REFERENCES accounts(email)
                    )
                """)
                # Create accounts table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS accounts (
                        email TEXT PRIMARY KEY,
                        username TEXT UNIQUE,
                        password TEXT,
                        profile_pic_url TEXT,
                        account_type TEXT,
                        location TEXT,
                        bio TEXT DEFAULT '',
                        login_method TEXT DEFAULT 'traditional'
                    )
                """)

                # Create events table
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS events (
                        id SERIAL PRIMARY KEY,
                        title TEXT,
                        description TEXT,
                        location TEXT,
                        date TEXT,
                        creator_email TEXT REFERENCES accounts(email),
                        max_participants INTEGER,
                        description_image TEXT,
                        time_length TEXT,
                        skill_level TEXT,
                        event_type TEXT DEFAULT 'tank cleaning'
                    )
                """)

                # Create participants table for many-to-many relationship
                cur.execute("""
                    CREATE TABLE IF NOT EXISTS event_participants (
                        event_id INTEGER REFERENCES events(id),
                        participant_email TEXT REFERENCES accounts(email),
                        PRIMARY KEY (event_id, participant_email)
                    )
                """)
                conn.commit()
        finally:
            Database.put_conn(conn)

    @staticmethod
    def create_account(email, username, password, profile_pic_url, account_type, location="", bio="", login_method="traditional"):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                # Hash the password before storing
                hashed_password = Database.hash_password(password)
                cur.execute("INSERT INTO accounts (email, username, password, profile_pic_url, account_type, location, bio, login_method) VALUES (%s, %s, %s, %s, %s, %s, %s, %s)",
                          (email, username, hashed_password, profile_pic_url, account_type, location, bio, login_method))
                conn.commit()
                return True
        except psycopg2.IntegrityError:
            conn.rollback()
            return False
        finally:
            Database.put_conn(conn)

    @staticmethod
    def find_account_by_email(email):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM accounts WHERE email = %s", (email,))
                result = cur.fetchone()
                if result:
                    # Handle cases where login_method might not exist yet (for existing accounts)
                    login_method = result[7] if len(result) > 7 else "traditional"
                    return Account(result[0], result[1], result[2], result[3], result[4], result[5], result[6], login_method)
                return None
        finally:
            Database.put_conn(conn)

    @staticmethod
    def find_account_by_username(username):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM accounts WHERE username = %s", (username,))
                result = cur.fetchone()
                if result:
                    # Handle cases where login_method might not exist yet (for existing accounts)
                    login_method = result[7] if len(result) > 7 else "traditional"
                    return Account(result[0], result[1], result[2], result[3], result[4], result[5], result[6], login_method)
                return None
        finally:
            Database.put_conn(conn)

    @staticmethod
    def create_event(title, description, location, date, creator_email, max_participants, description_image="", time_length="", skill_level="", event_type="tank cleaning"):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO events (title, description, location, date, creator_email, max_participants, description_image, time_length, skill_level, event_type)
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s) RETURNING id
                """, (title, description, location, date, creator_email, max_participants, description_image, time_length, skill_level, event_type))
                event_id = cur.fetchone()[0]
                conn.commit()
                return str(event_id)
        finally:
            Database.put_conn(conn)

    @staticmethod
    def leave_event(event_id, participant_email):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    DELETE FROM event_participants 
                    WHERE event_id = %s AND participant_email = %s
                """, (event_id, participant_email))
                conn.commit()
                return True
        finally:
            Database.put_conn(conn)

    @staticmethod
    def create_creator_notification(message, creator_email, event_id):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO creator_notifications (message, creator_email, event_id)
                    VALUES (%s, %s, %s) RETURNING id
                """, (message, creator_email, event_id))
                notification_id = cur.fetchone()[0]
                conn.commit()
                return str(notification_id)
        finally:
            Database.put_conn(conn)

    @staticmethod
    def create_event_notification(message, creator_email, event_id):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO creator_notifications (message, creator_email, event_id)
                    VALUES (%s, %s, %s)
                """, (message, creator_email, event_id))
                conn.commit()
                return True
        except Exception as e:
            print(f"Error creating event notification: {e}")
            return False
        finally:
            Database.put_conn(conn)

    @staticmethod
    def get_creator_notifications(creator_email, limit=5):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT cn.id, cn.message, cn.created_at, cn.event_id, e.title
                    FROM creator_notifications cn
                    JOIN events e ON cn.event_id = e.id
                    WHERE cn.creator_email = %s
                    ORDER BY cn.created_at DESC
                    LIMIT %s
                """, (creator_email, limit))
                return cur.fetchall()
        finally:
            Database.put_conn(conn)

    @staticmethod
    def join_event(event_id, participant_email):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                # Check if event exists and has space
                cur.execute("""
                    SELECT COUNT(*) FROM event_participants WHERE event_id = %s
                """, (event_id,))
                current_participants = cur.fetchone()[0]

                cur.execute("SELECT max_participants FROM events WHERE id = %s", (event_id,))
                max_participants = cur.fetchone()[0]

                if current_participants >= max_participants:
                    return False

                try:
                    # Get creator email and participant username
                    cur.execute("SELECT creator_email FROM events WHERE id = %s", (event_id,))
                    creator_email = cur.fetchone()[0]
                    # Get username if exists, otherwise use email
                    cur.execute("SELECT username FROM accounts WHERE email = %s", (participant_email,))
                    result = cur.fetchone()
                    username = result[0] if result else participant_email
                    
                    # Insert participant
                    cur.execute("""
                        INSERT INTO event_participants (event_id, participant_email)
                        VALUES (%s, %s)
                    """, (event_id, participant_email))
                    
                    # Create notification
                    message = f"{username} has joined your event"
                    Database.create_creator_notification(message, creator_email, event_id)
                    
                    # Generate check-in token
                    token = Database.generate_checkin_token(event_id, participant_email)
                    
                    conn.commit()
                    return True
                except psycopg2.IntegrityError:
                    conn.rollback()
                    return False
        finally:
            Database.put_conn(conn)

    @staticmethod
    def haversine(lat1, lon1, lat2, lon2):
        # Radius of Earth in kilometers
        R = 6371.0
        # Convert latitude and longitude from degrees to radians
        lat1, lon1, lat2, lon2 = map(radians, [lat1, lon1, lat2, lon2])
        # Differences in coordinates
        dlat = lat2 - lat1
        dlon = lon2 - lon1
        # Haversine formula
        a = sin(dlat / 2)**2 + cos(lat1) * cos(lat2) * sin(dlon / 2)**2
        c = 2 * atan2(sqrt(a), sqrt(1 - a))
        return R * c

    @staticmethod
    def get_events_by_location(location, radius_km=50):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                print("Location:", location)
                user_geocode_results = geocode_location(location)

                if not user_geocode_results:
                    print("Geocoding failed: No results for user location.")
                    return []

                user_lat = float(user_geocode_results[0]["lat"])
                user_lon = float(user_geocode_results[0]["lon"])
                print(f"User location: {location} -> Lat: {user_lat}, Lon: {user_lon}")

                # Fetch all events and their locations
                cur.execute("SELECT id, title, description, location, date, creator_email, max_participants, description_image, time_length, skill_level FROM events")
                events = []
                for row in cur.fetchall():
                    event_id = row[0]
                    event_location = row[3]
                    event_geocode_results = geocode_location(event_location)

                    if not event_geocode_results:
                        print(f"Skipping event ID {event_id}: Failed to geocode event location: {event_location}")
                        continue

                    event_lat = float(event_geocode_results[0]["lat"])
                    event_lon = float(event_geocode_results[0]["lon"])
                    print(f"Event ID {event_id}: {event_location} -> Lat: {event_lat}, Lon: {event_lon}")

                    # Calculate the distance
                    distance = Database.haversine(user_lat, user_lon, event_lat, event_lon)
                    print(f"Distance to event ID {event_id}: {distance:.2f} km")

                    if distance <= radius_km:
                        print(f"Event ID {event_id} is within the radius of {radius_km} km.")
                        events.append(Event(
                            str(row[0]), row[1], row[2], row[3], row[4],
                            row[5], row[6], row[7], "", "", row[8], row[9]
                        ))
                    else:
                        print(f"Event ID {event_id} is outside the radius of {radius_km} km.")

                print(f"Total events found: {len(events)}")
                return events
        finally:
            Database.put_conn(conn)

    @staticmethod
    def get_event(event_id):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT * FROM events WHERE id = %s", (event_id,))
                row = cur.fetchone()
                if row:
                    return Event(
                        str(row[0]), row[1], row[2], row[3], row[4],
                        row[5], row[6], row[7], "", "", row[8] if len(row) > 8 else "",
                        row[9] if len(row) > 9 else ""
                    )
                return None
        finally:
            Database.put_conn(conn)
    @staticmethod
    def create_notification(message, creator_email):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO notifications (message, creator_email)
                    VALUES (%s, %s) RETURNING id
                """, (message, creator_email))
                notification_id = cur.fetchone()[0]
                conn.commit()
                return str(notification_id)
        finally:
            Database.put_conn(conn)

    @staticmethod
    def get_notifications(limit=5):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, message, created_at, creator_email 
                    FROM notifications 
                    ORDER BY created_at DESC 
                    LIMIT %s
                """, (limit,))
                return cur.fetchall()
        finally:
            Database.put_conn(conn)


    @staticmethod
    def add_review(organizer_email, reviewer_email, rating, comment):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO reviews (organizer_email, reviewer_email, rating, comment)
                    VALUES (%s, %s, %s, %s)
                """, (organizer_email, reviewer_email, rating, comment))
                conn.commit()
                return True
        finally:
            Database.put_conn(conn)

    @staticmethod
    def get_organizer_reviews(organizer_email):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT r.rating, r.comment, r.created_at, a.username, a.profile_pic_url 
                    FROM reviews r
                    JOIN accounts a ON r.reviewer_email = a.email
                    WHERE r.organizer_email = %s
                    ORDER BY r.created_at DESC
                """, (organizer_email,))
                return cur.fetchall()
        finally:
            Database.put_conn(conn)

    @staticmethod
    def get_event_participants(event_id):
        """Get all participants of an event with their email and username"""
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT a.email, a.username 
                    FROM event_participants ep
                    JOIN accounts a ON ep.participant_email = a.email
                    WHERE ep.event_id = %s
                """, (event_id,))
                return cur.fetchall()
        finally:
            Database.put_conn(conn)
            
    @staticmethod
    def delete_event(event_id, creator_email):
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                # Verify creator owns the event
                cur.execute("SELECT creator_email, title FROM events WHERE id = %s", (event_id,))
                result = cur.fetchone()
                if not result or result[0] != creator_email:
                    return False
                    
                event_title = result[1]
                
                # Get participants before deleting
                participants = Database.get_event_participants(event_id)
                
                # Delete related records
                cur.execute("DELETE FROM event_participants WHERE event_id = %s", (event_id,))
                cur.execute("DELETE FROM creator_notifications WHERE event_id = %s", (event_id,))
                cur.execute("DELETE FROM events WHERE id = %s", (event_id,))
                
                # Create notification for all participants
                for participant_email, username in participants:
                    notification_message = f"Event '{event_title}' has been cancelled by the organizer."
                    Database.create_notification(notification_message, creator_email)
                
                conn.commit()
                return participants, event_title
        except Exception:
            conn.rollback()
            return False
        finally:
            Database.put_conn(conn)

    @staticmethod
    def clear_events():
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                # First delete from event_participants due to foreign key constraint
                cur.execute("DELETE FROM event_participants")
                # Then delete from events
                cur.execute("DELETE FROM events")
                conn.commit()
                return True
        finally:
            Database.put_conn(conn)

    

    @staticmethod
    def update_bios():
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE accounts 
                    SET bio = ''
                    WHERE account_type = 'aquarium'
                """)
                conn.commit()
                return True
        finally:
            Database.put_conn(conn)
            
    @staticmethod
    def get_user_registered_events(user_email):
        """Get all events that a user has registered for"""
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT e.id, e.title, e.description, e.location, e.date, 
                           e.creator_email, e.max_participants, e.description_image,
                           a.username as creator_name
                    FROM events e
                    JOIN event_participants ep ON e.id = ep.event_id
                    JOIN accounts a ON e.creator_email = a.email
                    WHERE ep.participant_email = %s
                    ORDER BY e.date ASC
                """, (user_email,))
                
                events = []
                for row in cur.fetchall():
                    events.append(Event(
                        str(row[0]), row[1], row[2], row[3], row[4],
                        row[5], row[6], row[7], row[8]
                    ))
                return events
        finally:
            Database.put_conn(conn)
            
    @staticmethod
    def create_personal_event(title, description, location, date, user_email, color="#4CAF50"):
        """Create a personal event for a user"""
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    INSERT INTO personal_events (title, description, location, date, user_email, color)
                    VALUES (%s, %s, %s, %s, %s, %s) RETURNING id
                """, (title, description, location, date, user_email, color))
                event_id = cur.fetchone()[0]
                conn.commit()
                return str(event_id)
        finally:
            Database.put_conn(conn)
            
    @staticmethod
    def get_personal_events(user_email):
        """Get all personal events for a user"""
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, title, description, location, date, color
                    FROM personal_events
                    WHERE user_email = %s
                    ORDER BY date ASC
                """, (user_email,))
                
                events = []
                for row in cur.fetchall():
                    events.append({
                        "id": str(row[0]),
                        "title": row[1],
                        "description": row[2],
                        "location": row[3],
                        "date": row[4],
                        "color": row[5],
                        "is_personal": True
                    })
                return events
        finally:
            Database.put_conn(conn)
            
    @staticmethod
    def delete_personal_event(event_id, user_email):
        """Delete a personal event"""
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    DELETE FROM personal_events
                    WHERE id = %s AND user_email = %s
                """, (event_id, user_email))
                conn.commit()
                return cur.rowcount > 0
        finally:
            Database.put_conn(conn)
            
    @staticmethod
    def update_personal_event(event_id, title, description, location, date, user_email, color):
        """Update a personal event"""
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    UPDATE personal_events
                    SET title = %s, description = %s, location = %s, date = %s, color = %s
                    WHERE id = %s AND user_email = %s
                """, (title, description, location, date, color, event_id, user_email))
                conn.commit()
                return cur.rowcount > 0
        finally:
            Database.put_conn(conn)
            
    @staticmethod
    def generate_checkin_token(event_id, participant_email):
        """Generate a unique check-in token for a participant"""
        import uuid
        from datetime import datetime, timedelta
        
        # Get event date to calculate expiration
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("SELECT date FROM events WHERE id = %s", (event_id,))
                event_date_str = cur.fetchone()[0]
                
                # Try to parse the event date
                event_date = None
                try:
                    if 'T' in event_date_str:
                        event_date = datetime.strptime(event_date_str.replace('T', ' '), '%Y-%m-%d %H:%M:%S')
                    else:
                        event_date = datetime.strptime(event_date_str, '%Y-%m-%d %H:%M:%S')
                except ValueError:
                    # If parsing fails, token expires in 30 days
                    event_date = datetime.now() + timedelta(days=30)
                
                # Set expiration to one day after event date
                expires_at = event_date + timedelta(days=1)
                
                # Generate a unique token
                token = str(uuid.uuid4())
                
                # Store the token
                cur.execute("""
                    INSERT INTO checkin_tokens (token, event_id, participant_email, expires_at)
                    VALUES (%s, %s, %s, %s)
                    RETURNING id
                """, (token, event_id, participant_email, expires_at))
                
                token_id = cur.fetchone()[0]
                conn.commit()
                return token
        except Exception as e:
            print(f"Error generating token: {e}")
            conn.rollback()
            return None
        finally:
            Database.put_conn(conn)
    
    @staticmethod
    def validate_checkin_token(token, event_id, participant_email):
        """Validate a check-in token and mark it as used if valid"""
        conn = Database.get_conn()
        try:
            with conn.cursor() as cur:
                cur.execute("""
                    SELECT id, used, expires_at 
                    FROM checkin_tokens 
                    WHERE token = %s AND event_id = %s AND participant_email = %s
                """, (token, event_id, participant_email))
                
                result = cur.fetchone()
                if not result:
                    return None, "Invalid token"
                
                token_id, used, expires_at = result
                
                if used:
                    return None, "Token already used"
                
                if expires_at and expires_at < datetime.now():
                    return None, "Token expired"
                
                # Mark token as used
                cur.execute("""
                    UPDATE checkin_tokens SET used = TRUE WHERE id = %s
                """, (token_id,))
                
                # Create attendance record
                cur.execute("""
                    INSERT INTO attendance_records 
                    (event_id, participant_email, token_id) 
                    VALUES (%s, %s, %s)
                    RETURNING id
                """, (event_id, participant_email, token_id))
                
                attendance_id = cur.fetchone()[0]
                conn.commit()
                return attendance_id, "Check-in successful"
        except Exception as e:
            print(f"Error validating token: {e}")
            conn.rollback()
            return None, f"Error: {str(e)}"
        finally:
            Database.put_conn(conn)