import os
import shutil
from tabulate import tabulate
from datetime import datetime, date, time
from getpass import getpass
import hashlib
import uuid
import psycopg2
from psycopg2 import sql
from psycopg2.errors import UniqueViolation, OperationalError

#postgrsql
DB_HOST = "localhost"
DB_NAME = "GROCALITY_DB"
DB_USER = "postgres"
DB_PASSWORD = "1906"


def get_db():
    """Connect to the PostgreSQL database and return a connection object."""
    try:
        conn = psycopg2.connect(
            host=DB_HOST,
            database=DB_NAME,
            user=DB_USER,
            password=DB_PASSWORD
        )
        return conn
    except OperationalError as e:
        print(f"Erroar: Could not connect to the PostgreSQL database. Check your credentials and server status. Details: {e}")
        # Re-raise the exception to stop the application if connection fails
        raise

def hash_password(password):
    """Hash a password for secure storage."""
    salt = uuid.uuid4().hex
    return hashlib.sha512(str(password + salt).encode('utf-8')).hexdigest(), salt

def check_password(hashed_password, salt, user_password):
    """Check a hashed password against a plain password."""
    return hashed_password == hashlib.sha512(str(user_password + salt).encode('utf-8')).hexdigest()

def setup_db():
    """Set up the database tables and create a default admin user if none exists."""
    print("Attempting to connect to PostgreSQL...")
    try:
        conn = get_db()
        cur = conn.cursor()
        print("Database connection successful. Setting up tables...")
    except Exception:
        return

    # users table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS users(
        id SERIAL PRIMARY KEY,
        username TEXT UNIQUE,
        password_hash TEXT,
        password_salt TEXT,
        fullname TEXT,
        email TEXT,
        phone TEXT,
        role TEXT CHECK(role IN ('user','vendor','admin')),
        location TEXT,
        address TEXT
    )
    """)

    # vendors table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS vendors(
        id SERIAL PRIMARY KEY,
        user_id INTEGER UNIQUE REFERENCES users(id) ON DELETE CASCADE,
        shop_name TEXT,
        email TEXT,
        phone TEXT,
        business_type TEXT,
        location TEXT,
        approved INTEGER DEFAULT 0
    )
    """)

    # plants table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS plants(
        id SERIAL PRIMARY KEY,
        vendor_id INTEGER REFERENCES vendors(id) ON DELETE CASCADE,
        name TEXT,
        price REAL,
        stock INTEGER DEFAULT 0
    )
    """)

    # accessories table 
    cur.execute("""
    CREATE TABLE IF NOT EXISTS accessories(
        id SERIAL PRIMARY KEY,
        vendor_id INTEGER REFERENCES vendors(id) ON DELETE CASCADE,
        name TEXT,
        description TEXT,
        price REAL,
        stock INTEGER DEFAULT 0
    )
    """)

    # services table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS services(
        id SERIAL PRIMARY KEY,
        vendor_id INTEGER REFERENCES vendors(id) ON DELETE CASCADE,
        service_name TEXT,
        hourly_rate REAL DEFAULT 0,
        base_price REAL DEFAULT 0,
        availability INTEGER DEFAULT 1,
        recommended_workers INTEGER DEFAULT 1,
        recommended_hours INTEGER DEFAULT 1,
        max_per_day INTEGER DEFAULT 10,
        travel_charge REAL DEFAULT 0,
        notes TEXT
    )
    """)

    # cart table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS cart(
        id SERIAL PRIMARY KEY,
        user_id INTEGER REFERENCES users(id) ON DELETE CASCADE,
        item_type TEXT CHECK(item_type IN ('plants','services','accessories')),
        item_id INTEGER,
        quantity INTEGER DEFAULT 1
    )
    """)

    # bookings table 
    cur.execute("""
    CREATE TABLE IF NOT EXISTS bookings(
        id SERIAL PRIMARY KEY,
        user_id INTEGER,
        item_type TEXT,
        item_id INTEGER,
        quantity INTEGER DEFAULT 1,
        unit_price REAL,
        total_price REAL,
        payment_method TEXT,
        payment_ref TEXT,
        booked_at TEXT,
        status TEXT DEFAULT 'Pending',
        scheduled_date TEXT,
        scheduled_time TEXT,
        hours REAL DEFAULT 0,
        labourers INTEGER DEFAULT 0,
        recommended_workers INTEGER DEFAULT 0,
        advance_percent REAL DEFAULT 0,
        advance_paid REAL DEFAULT 0,
        vendor_note TEXT,
        vendor_id INTEGER
    )
    """)

    # deliveries table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS deliveries (
        id SERIAL PRIMARY KEY,
        booking_id INTEGER NOT NULL REFERENCES bookings(id) ON DELETE CASCADE,
        vendor_id INTEGER NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
        status TEXT DEFAULT 'Pending',
        delivery_date TEXT
    )
    """)

    # vendor_ratings table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS vendor_ratings(
        id SERIAL PRIMARY KEY,
        vendor_id INTEGER NOT NULL REFERENCES vendors(id) ON DELETE CASCADE,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        rating INTEGER NOT NULL,
        comment TEXT,
        rated_at TEXT NOT NULL,
        UNIQUE(vendor_id, user_id)
    )
    """)

    # item_ratings table 
    cur.execute("""
    CREATE TABLE IF NOT EXISTS item_ratings(
        id SERIAL PRIMARY KEY,
        item_type TEXT CHECK(item_type IN ('plants', 'accessories')),
        item_id INTEGER NOT NULL,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        rating INTEGER NOT NULL,
        comment TEXT,
        rated_at TEXT NOT NULL,
        UNIQUE(item_type, item_id, user_id)
    )
    """)

    # service_ratings table
    cur.execute("""
    CREATE TABLE IF NOT EXISTS service_ratings(
        id SERIAL PRIMARY KEY,
        service_id INTEGER NOT NULL REFERENCES services(id) ON DELETE CASCADE,
        user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
        rating INTEGER NOT NULL,
        comment TEXT,
        rated_at TEXT NOT NULL,
        UNIQUE(service_id, user_id)
    )
    """)

    # admin 
    cur.execute("SELECT 1 FROM users WHERE username=%s", ("admin",))
    if not cur.fetchone():
        hashed_pass, salt = hash_password("admin123")
        cur.execute("""
            INSERT INTO users(username,password_hash,password_salt,fullname,email,phone,role,location,address)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, ("admin", hashed_pass, salt, "Grocality Admin", "admin@grocality.com", "0000000000", "admin", None, None))
        print("Default admin user created.")

    conn.commit()
    conn.close()

# helpers
def center_string(s, width=None):
    """Centers a string based on terminal width or a given width."""
    if width is None:
        try:
            width = shutil.get_terminal_size().columns
        except:
            width = 80
    return str(s).center(width)

def print_table(rows, headers):
    """Prints a table using the tabulate library, centered in the terminal."""
    if rows:
        table = tabulate(rows, headers=headers, tablefmt="fancy_grid", stralign="center", numalign="center")
        for line in table.splitlines():
            print(center_string(line))
    else:
        print(center_string("No data available."))

def ask_int(prompt, min_val=None, allow_blank=False):
    """Asks for an integer with optional minimum value validation."""
    while True:
        val = input(prompt).strip()
        if allow_blank and val == "":
            return None
        try:
            iv = int(val)
            if min_val is not None and iv < min_val:
                print(f"Enter a number >= {min_val}")
                continue
            return iv
        except ValueError:
            print("Please enter a valid integer.")

def ask_float(prompt, min_val=None, allow_blank=False):
    """Asks for a float with optional minimum value validation."""
    while True:
        val = input(prompt).strip()
        if allow_blank and val == "":
            return None
        try:
            fv = float(val)
            if min_val is not None and fv < min_val:
                print(f"Enter a number >= {min_val}")
                continue
            return fv
        except ValueError:
            print("Please enter a valid number.")

def process_payment(user, amount_due, require_advance_percent=None):
    """
    Simulates a payment process for a booking.
    Returns (method, ref, paid_amount, advance_percent)
    """
    print("\n=== PAYMENT ===")
    print(f"Amount due (full booking): Rs. {amount_due:.2f}")
    if require_advance_percent is None:
        print("Do you want to pay now or pay advance?")
        print("1) Pay full now")
        print("2) Pay advance (choose percent)")
        print("3) Cash on delivery/service (pay remaining at completion)")
        choice = input("Choice (1/2/3): ").strip()
    else:
        print(f"Advance required: {require_advance_percent}% (you will pay only advance now)")
        choice = "2"

    paid_amount = 0.0
    chosen_percent = 100.0

    if choice == "1":
        chosen_percent = 100.0
    elif choice == "2":
        if require_advance_percent is not None:
            chosen_percent = float(require_advance_percent)
        else:
            chosen_percent = ask_float("Enter advance percent to pay now (e.g., 20 for 20%): ", min_val=0)
            if chosen_percent is None:
                chosen_percent = 0.0
    else:
        chosen_percent = 0.0

    paid_amount = (chosen_percent / 100.0) * amount_due
    # payment method
    method = "None"
    ref = ""
    if paid_amount > 0:
        print(f"Amount to pay now: Rs. {paid_amount:.2f}")
        print("1) UPI")
        print("2) Card")
        print("3) Wallet / Other")
        pm = input("Choose payment method (1/2/3): ").strip()
        if pm == "1":
            method = "UPI"
            upi = input("Enter UPI ID (or blank to simulate): ").strip()
            txn = input("Enter UPI txn ref (or leave blank to simulate): ").strip()
            ref = txn if txn else f"UPI-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            print("UPI payment recorded.")
        elif pm == "2":
            method = "Card"
            last4 = input("Enter last 4 digits of card (or leave blank to simulate): ").strip()
            auth = input("Enter auth/OTP reference (or blank to simulate): ").strip()
            ref = auth if auth else f"CARD-{last4}-{datetime.now().strftime('%H%M%S')}"
            print("Card payment recorded.")
        else:
            method = "Wallet"
            ref = f"WALLET-{datetime.now().strftime('%Y%m%d%H%M%S')}"
            print("Wallet/other payment recorded.")
    else:
        method = "Cash"
        ref = f"CASH-{datetime.now().strftime('%Y%m%d')}"
        print("No advance paid. Cash on service selected.")

    return method, ref, round(paid_amount, 2), chosen_percent

# USER AUTHENTICATE
def signup():
    """Handles the user signup process."""
    print("\n=== SIGNUP ===")
    role = ""
    while role not in ("user", "vendor"):
        role = input("Signup as (user/vendor): ").strip().lower()
    username = input("Username: ").strip()
    while True:
        password = getpass("Password: ").strip()
        confirm_password = getpass("Confirm Password: ").strip()
        if password != confirm_password:
            print("Passwords do not match, try again.")
        else:
            break
    fullname = input("Full Name: ").strip()
    email = input("Email: ").strip()
    phone = input("Phone: ").strip()
    location = input("Enter your location: ").strip()
    address = input("Enter your address: ").strip()
    
    conn = None
    try:
        conn = get_db()
        cur = conn.cursor()
        hashed_pass, salt = hash_password(password)
        
        # PostgreSQL: Use RETURNING id to get the new ID
        cur.execute("""
            INSERT INTO users(username, password_hash, password_salt, fullname, email, phone, role, location, address)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id
        """, (username, hashed_pass, salt, fullname, email, phone, role, location, address))
        user_id = cur.fetchone()[0] # Get the returned ID
        
        if role == "vendor":
            shop_name = input("Enter your shop name: ").strip()
            business_type = input("Enter your business type (e.g., Nursery, Landscaping, Services): ").strip()
            # PostgreSQL: Use RETURNING id to get the new ID
            cur.execute("""
                INSERT INTO vendors(user_id, shop_name, email, phone, business_type, location)
                VALUES(%s,%s,%s,%s,%s,%s) RETURNING id
            """, (user_id, shop_name, email, phone, business_type, location))
            vendor_id = cur.fetchone()[0] # Get the returned ID
            
        conn.commit()
        print("Signup successful.")
    except UniqueViolation:
        conn.rollback()
        print(f"Error: Username '{username}' already exists.")
    except Exception as e:
        if conn: conn.rollback()
        print(f"An unexpected error occurred during signup: {e}")
    finally:
        if conn: conn.close()

def login():
    """Handles the user login process."""
    print("\n=== LOGIN ===")
    username = input("Username: ").strip()
    password = getpass("Password: ").strip()
    
    conn = None
    try:
        conn = get_db()
        cur = conn.cursor()
        # Use %s placeholder
        cur.execute("SELECT id, username, password_hash, password_salt, fullname, email, phone, role, location, address FROM users WHERE username=%s", (username,))
        user_row = cur.fetchone()
        
        if user_row and check_password(user_row[2], user_row[3], password):
            user_data = {
                "id": user_row[0],
                "username": user_row[1],
                "fullname": user_row[4],
                "email": user_row[5],
                "phone": user_row[6],
                "role": user_row[7],
                "location": user_row[8],
                "address": user_row[9]
            }
            if user_data["role"] == "vendor":
                cur.execute("SELECT id FROM vendors WHERE user_id=%s", (user_data["id"],))
                vendor_row = cur.fetchone()
                if vendor_row:
                    user_data["vendor_id"] = vendor_row[0]
            
            return user_data
        else:
            print("Invalid login!")
            return None
    except Exception as e:
        print(f"An unexpected error occurred during login: {e}")
        return None
    finally:
        if conn: conn.close()

#rating
def rate_vendor(user, cur, conn):
    """Allows a user to rate a vendor they have a completed booking with."""
    print("\n--- RATE A VENDOR ---")
    cur.execute("""
        SELECT DISTINCT v.id, v.shop_name
        FROM bookings b
        JOIN vendors v ON b.vendor_id = v.id
        WHERE b.user_id = %s AND b.status IN ('Completed', 'Delivered')
    """, (user["id"],))
    vendors_to_rate = cur.fetchall()

    if not vendors_to_rate:
        print("You have no completed or delivered bookings to rate a vendor.")
        return

    print_table(vendors_to_rate, ["Vendor ID", "Shop Name"])
    vendor_id = ask_int("Enter the Vendor ID you want to rate: ", min_val=1)
    valid_vendor = any(v[0] == vendor_id for v in vendors_to_rate)
    if not valid_vendor:
        print("Invalid Vendor ID or you have not completed a booking from this vendor.")
        return

    rating = ask_int("Enter your rating (1-5): ", min_val=1)
    if rating < 1 or rating > 5:
        print("Rating must be between 1 and 5. Rating submission cancelled.")
        return
    comment = input("Enter a comment (optional): ").strip()
    
    try:
        # PostgreSQL: Use ON CONFLICT DO UPDATE SET for upsert
        cur.execute("""
            INSERT INTO vendor_ratings(vendor_id, user_id, rating, comment, rated_at)
            VALUES(%s, %s, %s, %s, %s)
            ON CONFLICT (vendor_id, user_id) DO UPDATE
            SET rating = EXCLUDED.rating,
                comment = EXCLUDED.comment,
                rated_at = EXCLUDED.rated_at
        """, (vendor_id, user["id"], rating, comment, datetime.now().isoformat()))
        conn.commit()
        print("Thank you for your rating!")
    except Exception as e:
        conn.rollback()
        print(f"An error occurred: {e}")

def rate_item(user, cur, conn):
    """Allows a user to rate a product (plant or accessory) they have booked."""
    print("\n--- RATE A PRODUCT ---")
    cur.execute("""
        SELECT b.id, b.item_type, b.item_id, b.quantity
        FROM bookings b
        WHERE b.user_id = %s AND b.status IN ('Completed', 'Delivered') AND b.item_type IN ('plants', 'accessories')
    """, (user["id"],))
    items_to_rate = cur.fetchall()

    if not items_to_rate:
        print("You have no completed product bookings to rate.")
        return

    display_rows = []
    for booking_id, item_type, item_id, quantity in items_to_rate:
        if item_type == 'plants':
            cur.execute("SELECT name FROM plants WHERE id=%s", (item_id,))
            name = cur.fetchone()[0]
        else:
            cur.execute("SELECT name FROM accessories WHERE id=%s", (item_id,))
            name = cur.fetchone()[0]
        display_rows.append((booking_id, item_type, item_id, name, quantity))

    print_table(display_rows, ["Booking ID", "Type", "Item ID", "Name", "Qty"])
    booking_id = ask_int("Enter the Booking ID of the item you want to rate: ", min_val=1)

    selected_item = next((item for item in items_to_rate if item[0] == booking_id), None)
    if not selected_item:
        print("Invalid Booking ID.")
        return
    _, item_type, item_id, _ = selected_item
    
    rating = ask_int("Enter your rating (1-5): ", min_val=1)
    if rating < 1 or rating > 5:
        print("Rating must be between 1 and 5. Rating submission cancelled.")
        return
    comment = input("Enter a comment (optional): ").strip()

    try:
        cur.execute("""
            INSERT INTO item_ratings(item_type, item_id, user_id, rating, comment, rated_at)
            VALUES(%s, %s, %s, %s, %s, %s)
            ON CONFLICT (item_type, item_id, user_id) DO UPDATE
            SET rating = EXCLUDED.rating,
                comment = EXCLUDED.comment,
                rated_at = EXCLUDED.rated_at
        """, (item_type, item_id, user["id"], rating, comment, datetime.now().isoformat()))
        conn.commit()
        print("Thank you for your rating!")
    except Exception as e:
        conn.rollback()
        print(f"An error occurred: {e}")

def rate_service(user, cur, conn):
    """Allows a user to rate a service they have a completed booking for."""
    print("\n--- RATE A SERVICE ---")
    cur.execute("""
        SELECT b.id, b.item_id, s.service_name
        FROM bookings b
        JOIN services s ON b.item_id = s.id
        WHERE b.user_id = %s AND b.status IN ('Completed', 'Delivered') AND b.item_type = 'services'
    """, (user["id"],))
    services_to_rate = cur.fetchall()

    if not services_to_rate:
        print("You have no completed service bookings to rate.")
        return

    print_table(services_to_rate, ["Booking ID", "Service ID", "Service Name"])
    booking_id = ask_int("Enter the Booking ID of the service you want to rate: ", min_val=1)

    selected_service = next((service for service in services_to_rate if service[0] == booking_id), None)
    if not selected_service:
        print("Invalid Booking ID.")
        return

    _, service_id, _ = selected_service
    rating = ask_int("Enter your rating (1-5): ", min_val=1)
    if rating < 1 or rating > 5:
        print("Rating must be between 1 and 5. Rating submission cancelled.")
        return
    comment = input("Enter a comment (optional): ").strip()
    
    try:
        cur.execute("""
            INSERT INTO service_ratings(service_id, user_id, rating, comment, rated_at)
            VALUES(%s, %s, %s, %s, %s)
            ON CONFLICT (service_id, user_id) DO UPDATE
            SET rating = EXCLUDED.rating,
                comment = EXCLUDED.comment,
                rated_at = EXCLUDED.rated_at
        """, (service_id, user["id"], rating, comment, datetime.now().isoformat()))
        conn.commit()
        print("Thank you for your rating!")
    except Exception as e:
        conn.rollback()
        print(f"An error occurred: {e}")


# user menu
def user_menu(user):
    """The main menu for a regular user."""
    while True:
        print("\n--- USER MENU ---")
        print("1. View Plants")
        print("2. View Services")
        print("3. View Accessories")
        print("4. Cart & Booking")
        print("5. View Profile")
        print("6. View Purchase History")
        print("7. View Vendors & Ratings")
        print("8. Rate a Vendor")
        print("9. Rate a Product")
        print("10. Rate a Service")
        print("11. Back")
        choice = input("Choice: ").strip()
        
        conn = None
        try:
            conn = get_db()
            cur = conn.cursor()
            
            if choice == "1":
                search_query = input("Search for plants (or press Enter to view all): ").strip()
                if search_query:
                    cur.execute("""
                        SELECT p.id, p.name, p.price, p.stock, v.location, v.shop_name
                        FROM plants p
                        JOIN vendors v ON v.id = p.vendor_id
                        WHERE v.approved = 1 AND p.name ILIKE %s
                        ORDER BY CASE WHEN v.location=%s THEN 0 ELSE 1 END, p.name
                    """, (f"%{search_query}%", user["location"]))
                else:
                    cur.execute("""
                        SELECT p.id, p.name, p.price, p.stock, v.location, v.shop_name
                        FROM plants p
                        JOIN vendors v ON v.id = p.vendor_id
                        WHERE v.approved = 1
                        ORDER BY CASE WHEN v.location=%s THEN 0 ELSE 1 END, p.name
                    """, (user["location"],))
                rows = cur.fetchall()
                print_table(rows, ["Plant ID", "Name", "Price (Rs.)", "Stock", "Location", "Vendor"])
            elif choice == "2":
                search_query = input("Search for services (or press Enter to view all): ").strip()
                if search_query:
                    cur.execute("""
                        SELECT s.id, s.service_name, s.hourly_rate, s.base_price, s.availability, s.recommended_workers, s.recommended_hours, s.travel_charge, v.location, v.shop_name
                        FROM services s
                        JOIN vendors v ON v.id = s.vendor_id
                        WHERE v.approved = 1 AND s.service_name ILIKE %s
                        ORDER BY CASE WHEN v.location=%s THEN 0 ELSE 1 END, s.service_name
                    """, (f"%{search_query}%", user["location"]))
                else:
                    cur.execute("""
                        SELECT s.id, s.service_name, s.hourly_rate, s.base_price, s.availability, s.recommended_workers, s.recommended_hours, s.travel_charge, v.location, v.shop_name
                        FROM services s
                        JOIN vendors v ON v.id = s.vendor_id
                        WHERE v.approved = 1
                        ORDER BY CASE WHEN v.location=%s THEN 0 ELSE 1 END, s.service_name
                    """, (user["location"],))
                rows = cur.fetchall()
                display_rows = []
                for r in rows:
                    sid, name, hourly, base, avail, rec_w, rec_h, travel, loc, shop = r
                    price_info = f"₹{hourly}/hr/head" if hourly and hourly > 0 else (f"₹{base} fixed" if base and base > 0 else "Contact")
                    display_rows.append((sid, name, price_info, "Available" if avail == 1 else "Not Available", f"{rec_w} recommended / {rec_h} hrs", f"Travel ₹{travel}", loc, shop))
                print_table(display_rows, ["Service ID","Name","Price Info","Availability","Recommendation","Travel","Location","Vendor"])
            elif choice == "3":
                search_query = input("Search for accessories (or press Enter to view all): ").strip()
                if search_query:
                    cur.execute("""
                        SELECT a.id, a.name, a.description, a.price, a.stock, v.location, v.shop_name
                        FROM accessories a
                        JOIN vendors v ON v.id = a.vendor_id
                        WHERE v.approved = 1 AND a.name ILIKE %s
                        ORDER BY CASE WHEN v.location=%s THEN 0 ELSE 1 END, a.name
                    """, (f"%{search_query}%", user["location"]))
                else:
                    cur.execute("""
                        SELECT a.id, a.name, a.description, a.price, a.stock, v.location, v.shop_name
                        FROM accessories a
                        JOIN vendors v ON v.id = a.vendor_id
                        WHERE v.approved = 1
                        ORDER BY CASE WHEN v.location=%s THEN 0 ELSE 1 END, a.name
                    """, (user["location"],))
                rows = cur.fetchall()
                print_table(rows, ["Accessory ID", "Name", "Description", "Price (Rs.)", "Stock", "Location", "Vendor"])
            elif choice == "4":
                cart_and_booking_menu(user, cur, conn)
            elif choice == "5":
                cur.execute("""
                    SELECT fullname, username, email, phone, role, location, address
                    FROM users WHERE id=%s
                """, (user["id"],))
                row = cur.fetchone()
                if row:
                    print_table([row], ["Full Name","Username","Email","Phone","Role","Location","Address"])
                else:
                    print("Profile not found!")
            elif choice == "6":
                cur.execute("""
                    SELECT b.id, b.item_type, b.item_id, b.quantity, b.total_price, b.status, b.booked_at, d.delivery_date, v.shop_name
                    FROM bookings b
                    JOIN vendors v ON b.vendor_id = v.id
                    LEFT JOIN deliveries d ON b.id = d.booking_id
                    WHERE b.user_id = %s
                    ORDER BY b.booked_at DESC
                """, (user["id"],))
                rows = cur.fetchall()
                display_rows = []
                for r in rows:
                    bid, itype, iid, qty, total, status, booked_at, del_date, shop_name = r
                    name = f"ItemID:{iid}"
                    if itype == 'plants':
                        cur.execute("SELECT name FROM plants WHERE id=%s", (iid,))
                        tmp = cur.fetchone()
                        name = tmp[0] if tmp else name
                    elif itype == 'accessories':
                        cur.execute("SELECT name FROM accessories WHERE id=%s", (iid,))
                        tmp = cur.fetchone()
                        name = tmp[0] if tmp else name
                    else: # services
                        cur.execute("SELECT service_name FROM services WHERE id=%s", (iid,))
                        tmp = cur.fetchone()
                        name = tmp[0] if tmp else name
                    del_info = del_date or "-"
                    display_rows.append((bid, itype, name, qty, f"₹{total:.2f}", status, booked_at[:10], del_info, shop_name))
                print_table(display_rows, ["Booking ID", "Type", "Details", "Qty", "Total Price", "Status", "Booked Date", "Delivery Date", "Vendor"])
            elif choice == "7":
                cur.execute("""
                    SELECT v.id, v.shop_name, v.business_type, v.location, AVG(r.rating)
                    FROM vendors v
                    LEFT JOIN vendor_ratings r ON v.id = r.vendor_id
                    WHERE v.approved = 1
                    GROUP BY v.id
                """)
                vendors = cur.fetchall()
                if vendors:
                    rows_to_print = []
                    for vid, name, btype, loc, avg_rate in vendors:
                        avg = f"{avg_rate:.1f}" if avg_rate is not None else "No Ratings"
                        rows_to_print.append((vid, name, btype, loc, avg))
                    print_table(rows_to_print, ["Vendor ID", "Shop Name", "Business Type", "Location", "Avg. Rating"])
                    vendor_id = ask_int("Enter Vendor ID to view reviews (0 to skip): ", min_val=0)
                    if vendor_id != 0:
                        cur.execute("""
                            SELECT r.rating, r.comment, u.username, r.rated_at
                            FROM vendor_ratings r
                            JOIN users u ON u.id = r.user_id
                            WHERE r.vendor_id=%s
                            ORDER BY r.rated_at DESC
                        """, (vendor_id,))
                        reviews = cur.fetchall()
                        if reviews:
                            print(f"\nReviews for Vendor ID {vendor_id}:")
                            print_table(reviews, ["Rating", "Comment", "Rated By", "Rated At"])
                        else:
                            print(f"No reviews found for Vendor ID {vendor_id}.")
                else:
                    print(center_string("No approved vendors available."))
            elif choice == "8":
                rate_vendor(user, cur, conn)
            elif choice == "9":
                rate_item(user, cur, conn)
            elif choice == "10":
                rate_service(user, cur, conn)
            elif choice == "11":
                break
            
        except Exception as e:
            if conn: conn.rollback()
            print(f"An error occurred in User Menu: {e}")
        finally:
            if conn: conn.close()

# cart bookings
def cart_and_booking_menu(user, cur, conn):
    """Handles cart management and the booking process for a user."""
    while True:
        print("\n--- CART & BOOKING MENU ---")
        print("1. View Cart")
        print("2. Add Plant to Cart")
        print("3. Add Service to Cart")
        print("4. Add Accessory to Cart")
        print("5. Delete Item from Cart")
        print("6. Book Cart Items")
        print("7. View Bookings & Status")
        print("8. Back")
        sub_choice = input("Choice: ").strip()
        
        try:
            if sub_choice == "1":
                cur.execute("SELECT id, item_type, item_id, quantity FROM cart WHERE user_id=%s", (user["id"],))
                rows = cur.fetchall()
                print_table(rows, ["Cart ID", "Type", "Item ID", "Qty"])
            elif sub_choice == "2":
                cur.execute("""
                    SELECT p.id, p.name, p.price, p.stock, v.location, v.shop_name
                    FROM plants p
                    JOIN vendors v ON v.id = p.vendor_id
                    WHERE v.approved = 1
                    ORDER BY CASE WHEN v.location=%s THEN 0 ELSE 1 END, p.name
                """, (user["location"],))
                rows = cur.fetchall()
                if not rows:
                    print("No plants available.")
                else:
                    print_table(rows, ["Plant ID", "Name", "Price (Rs.)", "Stock", "Location","Vendor"])
                    pid = ask_int("Enter the Plant ID to add: ", min_val=1)
                    qty = ask_int("Enter quantity: ", min_val=1)
                    cur.execute("INSERT INTO cart(user_id,item_type,item_id,quantity) VALUES(%s,%s,%s,%s)",
                                 (user["id"], "plants", pid, qty))
                    conn.commit()
                    print("Plant added to cart.")
            elif sub_choice == "3":
                cur.execute("""
                    SELECT s.id, s.service_name, s.hourly_rate, s.base_price, s.availability, s.recommended_workers, s.recommended_hours, s.travel_charge, v.location, v.shop_name
                    FROM services s
                    JOIN vendors v ON v.id = s.vendor_id
                    WHERE v.approved = 1
                    ORDER BY CASE WHEN v.location=%s THEN 0 ELSE 1 END, s.service_name
                """, (user["location"],))
                rows = cur.fetchall()
                if not rows:
                    print("No services available.")
                else:
                    display_rows = []
                    for r in rows:
                        sid, name, hourly, base, avail, rec_w, rec_h, travel, loc, shop = r
                        price_info = f"₹{hourly}/hr/head" if hourly and hourly > 0 else (f"₹{base} fixed" if base and base > 0 else "Contact")
                        display_rows.append((sid, name, price_info, "Available" if avail == 1 else "Not Available", f"{rec_w} recommended / {rec_h} hrs", f"Travel ₹{travel}", loc, shop))
                    print_table(display_rows, ["Service ID","Name","Price Info","Availability","Recommendation","Travel","Location","Vendor"])
                    sid = ask_int("Enter the Service ID to add: ", min_val=1)
                    qty = 1
                    cur.execute("INSERT INTO cart(user_id,item_type,item_id,quantity) VALUES(%s,%s,%s,%s)",
                                 (user["id"], "services", sid, qty))
                    conn.commit()
                    print("Service added to cart.")
            elif sub_choice == "4":
                cur.execute("""
                    SELECT a.id, a.name, a.price, a.stock, v.location, v.shop_name
                    FROM accessories a
                    JOIN vendors v ON v.id = a.vendor_id
                    WHERE v.approved = 1
                    ORDER BY CASE WHEN v.location=%s THEN 0 ELSE 1 END, a.name
                """, (user["location"],))
                rows = cur.fetchall()
                if not rows:
                    print("No accessories available.")
                else:
                    print_table(rows, ["Accessory ID", "Name", "Price (Rs.)", "Stock", "Location", "Vendor"])
                    aid = ask_int("Enter the Accessory ID to add: ", min_val=1)
                    qty = ask_int("Enter quantity: ", min_val=1)
                    cur.execute("INSERT INTO cart(user_id,item_type,item_id,quantity) VALUES(%s,%s,%s,%s)",
                                 (user["id"], "accessories", aid, qty))
                    conn.commit()
                    print("Accessory added to cart.")
            elif sub_choice == "5":
                cur.execute("SELECT id, item_type, item_id, quantity FROM cart WHERE user_id=%s", (user["id"],))
                rows = cur.fetchall()
                if not rows:
                    print("Cart is empty, nothing to delete!")
                else:
                    print_table(rows, ["Cart ID", "Type", "Item ID", "Qty"])
                    cid = ask_int("Enter CartID to delete: ", min_val=1)
                    cur.execute("SELECT quantity, item_type FROM cart WHERE id=%s AND user_id=%s", (cid, user["id"]))
                    cart_item = cur.fetchone()
                    if cart_item:
                        current_qty = cart_item[0]
                        item_type = cart_item[1]
                        if item_type in ['plants', 'accessories']:
                            del_qty = ask_int(f"How many to delete? (Current: {current_qty}): ", min_val=1)
                            if del_qty >= current_qty:
                                cur.execute("DELETE FROM cart WHERE id=%s AND user_id=%s", (cid, user["id"]))
                                print("Item removed from cart.")
                            else:
                                new_qty = current_qty - del_qty
                                cur.execute("UPDATE cart SET quantity=%s WHERE id=%s AND user_id=%s", (new_qty, cid, user["id"]))
                                print(f"{del_qty} items removed. {new_qty} remaining in cart.")
                        else:
                            cur.execute("DELETE FROM cart WHERE id=%s AND user_id=%s", (cid, user["id"]))
                            print("Service removed from cart.")
                    else:
                        print("Invalid CartID.")
                    conn.commit()
            elif sub_choice == "6":
                cur.execute("SELECT item_type, item_id, quantity FROM cart WHERE user_id=%s", (user["id"],))
                cart_items = cur.fetchall()
                if not cart_items:
                    print("Cart is empty. Nothing to book.")
                    continue

                # Group items
                vendor_carts = {}
                items_to_delete = [] # Cart item IDs to delete
                for itype, item_id, qty in cart_items:
                    vendor_id = None
                    price = 0.0
                    name = ""
                    # We need the cart ID to delete it later
                    cur.execute("SELECT id FROM cart WHERE user_id=%s AND item_type=%s AND item_id=%s AND quantity=%s LIMIT 1", (user["id"], itype, item_id, qty))
                    cart_item_id = cur.fetchone()[0]

                    if itype == "plants":
                        cur.execute("SELECT name, price, stock, vendor_id FROM plants WHERE id=%s", (item_id,))
                        row = cur.fetchone()
                        if row:
                            name, price, stock, vendor_id = row
                            if stock < qty:
                                print(f"Not enough stock for '{name}'. Available: {stock}, Requested: {qty}. Skipping.")
                                continue
                    elif itype == "accessories":
                        cur.execute("SELECT name, price, stock, vendor_id FROM accessories WHERE id=%s", (item_id,))
                        row = cur.fetchone()
                        if row:
                            name, price, stock, vendor_id = row
                            if stock < qty:
                                print(f"Not enough stock for '{name}'. Available: {stock}, Requested: {qty}. Skipping.")
                                continue
                    elif itype == "services":
                        cur.execute("SELECT service_name, hourly_rate, base_price, availability, vendor_id FROM services WHERE id=%s", (item_id,))
                        row = cur.fetchone()
                        if row:
                            name, hourly, base, avail, vendor_id = row
                            if avail != 1:
                                print(f"Service '{name}' is not available now. Skipping.")
                                continue
                            price = hourly if hourly > 0 else base

                    if vendor_id:
                        if vendor_id not in vendor_carts:
                            vendor_carts[vendor_id] = []
                        vendor_carts[vendor_id].append({'type': itype, 'id': item_id, 'qty': qty, 'price': price, 'name': name, 'cart_id': cart_item_id})
                        items_to_delete.append(cart_item_id)
                
                if not vendor_carts:
                    print("No items could be booked from your cart.")
                    continue

                # Process bookings per vendor
                for vendor_id, items_to_book in vendor_carts.items():
                    cur.execute("SELECT shop_name FROM vendors WHERE id=%s", (vendor_id,))
                    vendor_name = cur.fetchone()[0]
                    print(f"\n--- BOOKING ITEMS FROM {vendor_name} ---")
                    
                    receipt_rows = []
                    total_for_vendor = 0.0
                    service_details = None
                    
                    # Calculate totals and handle service inputs
                    for item in items_to_book:
                        if item['type'] in ('plants', 'accessories'):
                            line_total = item['price'] * item['qty']
                            receipt_rows.append([item['type'].capitalize(), item['name'], item['qty'], item['price'], line_total])
                            total_for_vendor += line_total
                        elif item['type'] == 'services':
                            cur.execute("SELECT hourly_rate, base_price, recommended_workers, recommended_hours, travel_charge FROM services WHERE id=%s", (item['id'],))
                            row = cur.fetchone()
                            hourly, base, rec_w, rec_h, travel = row
                            
                            print(f"\nBooking service: {item['name']}")
                            print(f"Vendor recommended: {rec_w} workers for {rec_h} hours. Travel charge: ₹{travel}")
                            use_reco = input("Use recommended workers/hours? (Y/n): ").strip().lower()
                            
                            if use_reco in ("", "y", "yes"):
                                labourers = rec_w if rec_w and rec_w > 0 else ask_int("Enter number of labourers (min 1): ", min_val=1)
                                hours = rec_h if rec_h and rec_h > 0 else ask_float("Enter number of hours: ", min_val=0.5)
                            else:
                                labourers = ask_int("Enter number of labourers (min 1): ", min_val=1)
                                hours = ask_float("Enter number of hours (e.g., 1.5): ", min_val=0.5)

                            while True:
                                sd = input("Enter scheduled date (YYYY-MM-DD): ").strip()
                                try:
                                    scheduled_date = datetime.strptime(sd, "%Y-%m-%d").date()
                                    if scheduled_date < date.today():
                                        print("Scheduled date cannot be in the past.")
                                        continue
                                    break
                                except Exception:
                                    print("Invalid date format. Use YYYY-MM-DD.")
                            while True:
                                st = input("Enter scheduled time (HH:MM, 24-hr): ").strip()
                                try:
                                    scheduled_time = datetime.strptime(st, "%H:%M").time()
                                    break
                                except Exception:
                                    print("Invalid time format. Use HH:MM (24h).")

                            line_total = 0.0
                            if hourly and hourly > 0:
                                line_total += hourly * hours * labourers
                            if base and base > 0:
                                line_total += base
                            if travel and travel > 0:
                                line_total += travel
                            
                            receipt_rows.append(["Service", f"{item['name']} ({labourers} workers × {hours} hrs)", 1, line_total, line_total])
                            total_for_vendor += line_total
                            
                            service_details = {
                                'scheduled_date': scheduled_date.isoformat(),
                                'scheduled_time': scheduled_time.strftime("%H:%M"),
                                'hours': hours,
                                'labourers': labourers,
                                'recommended_workers': rec_w or 0,
                                'travel_charge': travel or 0.0,
                                'price': line_total
                            }

                    print_table(receipt_rows, ["Type", "Name/Details", "Qty", "Unit Price", "Total Price"])
                    print(f"SUBTOTAL for {vendor_name}: Rs. {total_for_vendor:.2f}")

                    method, ref, paid_amount, chosen_percent = process_payment(user, total_for_vendor)

                    # Final Booking insert for vendor
                    for item in items_to_book:
                        if item['type'] in ('plants', 'accessories'):
                            # Update stock (PostgreSQL syntax)
                            cur.execute("UPDATE {} SET stock = stock - %s WHERE id=%s AND vendor_id=%s".format(item['type']), (item['qty'], item['id'], vendor_id))
                            
                            # Insert into bookings (PostgreSQL RETURNING id)
                            cur.execute("""
                                INSERT INTO bookings(user_id, item_type, item_id, quantity, unit_price, total_price, payment_method, payment_ref, booked_at, status, vendor_id)
                                VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id
                            """, (
                                user["id"], item['type'], item['id'], item['qty'], item['price'], item['price'] * item['qty'],
                                method, ref, datetime.now().isoformat(), 'Pending', vendor_id
                            ))
                            booking_id = cur.fetchone()[0] # Get the new ID
                            
                            cur.execute("INSERT INTO deliveries(booking_id, vendor_id, status) VALUES(%s,%s,%s)",
                                         (booking_id, vendor_id, "Pending"))
                            
                        elif item['type'] == 'services' and service_details:
                            cur.execute("""
                                INSERT INTO bookings(user_id, item_type, item_id, quantity, unit_price, total_price, payment_method, payment_ref, booked_at, status, scheduled_date, scheduled_time, hours, labourers, recommended_workers, advance_percent, advance_paid, vendor_id)
                                VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s) RETURNING id
                            """, (
                                user["id"], item['type'], item['id'], 1, service_details['price'], service_details['price'],
                                method, ref, datetime.now().isoformat(), 'Pending',
                                service_details['scheduled_date'], service_details['scheduled_time'], service_details['hours'], service_details['labourers'],
                                service_details['recommended_workers'], chosen_percent, paid_amount, vendor_id
                            ))
                            booking_id = cur.fetchone()[0] 
                            
                            cur.execute("INSERT INTO deliveries(booking_id, vendor_id, status) VALUES(%s,%s,%s)",
                                         (booking_id, vendor_id, "Scheduled"))

                if items_to_delete:
                    delete_query = sql.SQL("DELETE FROM cart WHERE id IN ({}) AND user_id=%s").format(
                        sql.SQL(', ').join(sql.Placeholder() * len(items_to_delete))
                    )
                    cur.execute(delete_query, tuple(items_to_delete) + (user["id"],))

                conn.commit()
                print("Booking created and sent to vendor(s). You will be notified when vendor accepts/reschedules.")
                
            elif sub_choice == "7":
                cur.execute("""
                    SELECT b.id, b.item_type, b.item_id, b.quantity, b.total_price, b.status, b.scheduled_date, b.scheduled_time, b.hours, b.labourers, d.status, d.delivery_date
                    FROM bookings b
                    LEFT JOIN deliveries d ON d.booking_id = b.id
                    WHERE b.user_id=%s
                    ORDER BY b.booked_at DESC
                """, (user["id"],))
                rows = cur.fetchall()
                if rows:
                    display = []
                    for r in rows:
                        bid, itype, iid, qty, total_price, status, sdate, stime, hours, labourers, dstatus, delivery_date = r
                        name = f"ItemID:{iid}"
                        if itype == 'plants':
                            cur.execute("SELECT name FROM plants WHERE id=%s", (iid,))
                            tmp = cur.fetchone()
                            name = tmp[0] if tmp else name
                        elif itype == 'accessories':
                            cur.execute("SELECT name FROM accessories WHERE id=%s", (iid,))
                            tmp = cur.fetchone()
                            name = tmp[0] if tmp else name
                        else:
                            cur.execute("SELECT service_name FROM services WHERE id=%s", (iid,))
                            tmp = cur.fetchone()
                            name = tmp[0] if tmp else name
                            if sdate:
                                name += f"\nScheduled: {sdate} {stime}"
                                name += f"\n{labourers} workers × {hours} hrs"
                        display.append((bid, itype, name, qty, f"₹{total_price:.2f}", status, dstatus or "-", delivery_date or "-"))
                    print_table(display, ["Booking ID", "Type", "Details", "Qty", "Total", "Status", "Delivery/Exec Status", "Delivery Date"])
                else:
                    print("No bookings found.")
            elif sub_choice == "8":
                return
        except Exception as e:
            conn.rollback()
            print(f"An error occurred in Cart/Booking: {e}")


# vendor menu
def vendor_menu(vendor):
    while True:
        print("\n--- VENDOR MENU ---")
        print("1. Add Plant")
        print("2. Add Service")
        print("3. Add Accessory")
        print("4. View My Plants")
        print("5. View My Services")
        print("6. View My Accessories")
        print("7. Update Plant")
        print("8. Update Service")
        print("9. Update Accessory")
        print("10. Delete Item")
        print("11. View Bookings")
        print("12. Update Booking Status")
        print("13. View Sales Report")
        print("14. View My Profile")
        print("15. View My Ratings")
        print("16. Back")
        choice = input("Choice: ").strip()
        
        conn = None
        try:
            conn = get_db()
            cur = conn.cursor()

            if choice == "1":
                vendor_add_plant(vendor, cur, conn)
            elif choice == "2":
                vendor_add_service(vendor, cur, conn)
            elif choice == "3":
                vendor_add_accessory(vendor, cur, conn)
            elif choice == "4":
                cur.execute("SELECT id, name, price, stock FROM plants WHERE vendor_id=%s", (vendor["vendor_id"],))
                rows = cur.fetchall()
                print_table(rows, ["Plant ID", "Name", "Price (Rs.)", "Stock"])
                check_inventory(rows, "plants")
            elif choice == "5":
                cur.execute("SELECT id, service_name, hourly_rate, base_price, availability, recommended_workers, recommended_hours, max_per_day, travel_charge, notes FROM services WHERE vendor_id=%s", (vendor["vendor_id"],))
                rows = cur.fetchall()
                display_rows = []
                for r in rows:
                    sid, name, hourly, base, avail, rec_w, rec_h, m_per_d, travel, notes = r
                    price_info = f"₹{hourly}/hr/head" if hourly > 0 else f"₹{base} fixed" if base > 0 else "Contact"
                    display_rows.append((sid, name, price_info, "Available" if avail == 1 else "Not Available", rec_w, rec_h, travel, notes or ""))
                print_table(display_rows, ["Service ID", "Name", "Price", "Availability", "Rec. Workers", "Rec. Hours", "Travel Charge", "Notes"])
            elif choice == "6":
                cur.execute("SELECT id, name, description, price, stock FROM accessories WHERE vendor_id=%s", (vendor["vendor_id"],))
                rows = cur.fetchall()
                print_table(rows, ["Accessory ID", "Name", "Description", "Price (Rs.)", "Stock"])
                check_inventory(rows, "accessories")
            elif choice == "7":
                vendor_update_plant(vendor, cur, conn)
            elif choice == "8":
                vendor_update_service(vendor, cur, conn)
            elif choice == "9":
                vendor_update_accessory(vendor, cur, conn)
            elif choice == "10":
                print("\n--- DELETE ITEM ---")
                item_type = input("Enter item type to delete (plant/service/accessory): ").strip().lower()
                if item_type == 'plant':
                    table_name = 'plants'
                elif item_type == 'service':
                    table_name = 'services'
                elif item_type == 'accessory':
                    table_name = 'accessories'
                else:
                    print("Invalid item type. Must be plant, service, or accessory.")
                    continue
                cur.execute(sql.SQL("SELECT id, name FROM {} WHERE vendor_id=%s").format(sql.Identifier(table_name)), (vendor["vendor_id"],))
                rows = cur.fetchall()
                if not rows:
                    print(f"You have no {table_name} to delete.")
                    continue
                
                print_table(rows, [f"{item_type.capitalize()} ID", "Name"])
                item_id = ask_int(f"Enter the {item_type.capitalize()} ID to delete: ", min_val=1)
                
                try:
                    cur.execute(sql.SQL("DELETE FROM {} WHERE id=%s AND vendor_id=%s").format(sql.Identifier(table_name)), (item_id, vendor["vendor_id"]))
                    
                    if cur.rowcount > 0:
                        conn.commit()
                        print(f"{item_type.capitalize()} deleted successfully.")
                    else:
                        print(f"No {item_type} found with ID {item_id} belonging to you.")
                        conn.rollback()
                except Exception as e:
                    conn.rollback()
                    print(f"An error occurred: {e}")
                        
            elif choice == "11":
                cur.execute("""
                    SELECT b.id, u.username, b.item_type, b.item_id, b.quantity, b.total_price, b.status, b.booked_at,
                                 b.scheduled_date, b.scheduled_time, b.hours, b.labourers, d.delivery_date
                    FROM bookings b
                    LEFT JOIN deliveries d ON d.booking_id = b.id
                    JOIN users u ON u.id = b.user_id
                    WHERE b.vendor_id = %s ORDER BY b.booked_at DESC
                """, (vendor["vendor_id"],))
                rows = cur.fetchall()
                display_rows = []
                for r in rows:
                    bid, uname, itype, iid, qty, total, status, booked_at, sdate, stime, hours, labourers, delivery_date = r
                    name = f"ItemID:{iid}"
                    if itype == 'plants':
                        cur.execute("SELECT name FROM plants WHERE id=%s", (iid,))
                        tmp = cur.fetchone()
                        name = tmp[0] if tmp else name
                    elif itype == 'accessories':
                        cur.execute("SELECT name FROM accessories WHERE id=%s", (iid,))
                        tmp = cur.fetchone()
                        name = tmp[0] if tmp else name
                    else:
                        cur.execute("SELECT service_name FROM services WHERE id=%s", (iid,))
                        tmp = cur.fetchone()
                        sname = tmp[0] if tmp else "Unknown Service"
                        name = f"{sname}\n{labourers} workers x {hours}hrs\nScheduled: {sdate} {stime}"
                        
                    delivery_info = delivery_date or "Pending"
                    display_rows.append((bid, uname, itype, name, qty, f"₹{total:.2f}", status, booked_at[:10], delivery_info))
                print_table(display_rows, ["Booking ID", "User", "Type", "Details", "Qty", "Total Price", "Status", "Date", "Delivery Date"])
            elif choice == "12":
                cur.execute("""
                    SELECT b.id, u.username, b.item_type, b.item_id, b.quantity, b.total_price, b.status, b.booked_at,
                                 b.scheduled_date, b.scheduled_time, b.hours, b.labourers
                    FROM bookings b JOIN users u ON u.id = b.user_id
                    WHERE b.vendor_id = %s ORDER BY b.booked_at DESC
                """, (vendor["vendor_id"],))
                rows = cur.fetchall()
                display_rows = []
                for r in rows:
                    bid, uname, itype, iid, qty, total, status, booked_at, sdate, stime, hours, labourers = r
                    name = f"ItemID:{iid}"
                    if itype == 'plants':
                        cur.execute("SELECT name FROM plants WHERE id=%s", (iid,))
                        tmp = cur.fetchone()
                        name = tmp[0] if tmp else name
                    elif itype == 'accessories':
                        cur.execute("SELECT name FROM accessories WHERE id=%s", (iid,))
                        tmp = cur.fetchone()
                        name = tmp[0] if tmp else name
                    else:
                        cur.execute("SELECT service_name FROM services WHERE id=%s", (iid,))
                        tmp = cur.fetchone()
                        sname = tmp[0] if tmp else "Unknown Service"
                        name = f"{sname}\n{labourers} workers x {hours}hrs\nScheduled: {sdate} {stime}"
                    display_rows.append((bid, uname, itype, name, qty, f"₹{total:.2f}", status, booked_at[:10]))
                print("\n--- YOUR BOOKINGS ---")
                print_table(display_rows, ["Booking ID", "User", "Type", "Details", "Qty", "Total Price", "Status", "Date"])
                bid = ask_int("Enter Booking ID to update: ", min_val=1)
                new_status = input("Enter new status (e.g., Confirmed, In Progress, Delivered, Cancelled, Out for Delivery): ").strip()
                
                delivery_date = None
                if new_status.lower() in ('delivered', 'completed', 'not deliverable'):
                    cur.execute("SELECT item_type FROM bookings WHERE id=%s", (bid,))
                    item_type = cur.fetchone()[0]
                    if item_type in ('plants', 'accessories'):
                        while True:
                            del_date_str = input("Enter delivery date (YYYY-MM-DD): ").strip()
                            try:
                                delivery_date = datetime.strptime(del_date_str, "%Y-%m-%d").date().isoformat()
                                break
                            except ValueError:
                                print("Invalid date format. Please use YYYY-MM-DD.")
                    elif item_type == 'services':
                        delivery_date = datetime.now().isoformat()

                if new_status.lower() in ("out for delivery", "delivered", "not deliverable", "completed"):
                    cur.execute("UPDATE deliveries SET status=%s, delivery_date=%s WHERE booking_id=%s", (new_status, delivery_date, bid))
                cur.execute("UPDATE bookings SET status=%s WHERE id=%s AND vendor_id=%s", (new_status, bid, vendor["vendor_id"]))
                conn.commit()
                print("Booking status updated.")

            elif choice == "13":
                cur.execute("""
                    SELECT b.id, b.item_type, b.item_id, b.quantity, b.total_price, b.booked_at
                    FROM bookings b WHERE b.vendor_id = %s AND b.status IN ('Completed', 'Delivered')
                    ORDER BY b.booked_at DESC
                """, (vendor["vendor_id"],))
                rows = cur.fetchall()
                total_sales = sum(row[4] for row in rows)
                display_rows = []
                for r in rows:
                    bid, itype, iid, qty, total_price, booked_at = r
                    name = ""
                    if itype == 'plants':
                        cur.execute("SELECT name FROM plants WHERE id=%s", (iid,))
                        tmp = cur.fetchone()
                        name = tmp[0] if tmp else "Unknown Plant"
                    elif itype == 'accessories':
                        cur.execute("SELECT name FROM accessories WHERE id=%s", (iid,))
                        tmp = cur.fetchone()
                        name = tmp[0] if tmp else "Unknown Accessory"
                    elif itype == 'services':
                        cur.execute("SELECT service_name FROM services WHERE id=%s", (iid,))
                        tmp = cur.fetchone()
                        name = tmp[0] if tmp else "Unknown Service"
                    display_rows.append((bid, itype, name, qty, f"₹{total_price:.2f}", booked_at[:10]))
                print_table(display_rows, ["Booking ID", "Type", "Item Name", "Qty", "Total Price", "Date"])
                print(f"\nTotal Sales (Completed Bookings): ₹{total_sales:.2f}")
            elif choice == "14":
                cur.execute("""
                    SELECT u.fullname, u.username, v.shop_name, v.business_type, u.email, u.phone, u.location, v.approved
                    FROM users u JOIN vendors v ON u.id = v.user_id WHERE v.id=%s
                """, (vendor["vendor_id"],))
                row = cur.fetchone()
                if row:
                    print_table([row], ["Full Name","Username","Shop Name","Business Type","Email","Phone","Location","Approved"])
                else:
                    print("Profile not found!")
            elif choice == "15":
                print("\n--- YOUR RATINGS ---")
                cur.execute("""
                    SELECT 'Vendor', r.rating, r.comment, u.username, r.rated_at
                    FROM vendor_ratings r JOIN users u ON u.id = r.user_id WHERE r.vendor_id=%s
                    UNION ALL
                    SELECT 'Service', r.rating, r.comment, u.username, r.rated_at
                    FROM service_ratings r JOIN services s ON s.id = r.service_id JOIN users u ON u.id = r.user_id WHERE s.vendor_id=%s
                    ORDER BY rated_at DESC
                """, (vendor["vendor_id"], vendor["vendor_id"]))
                rows = cur.fetchall()
                if rows:
                    print_table(rows, ["Type", "Rating", "Comment", "Rated By", "Rated At"])
                else:
                    print("No ratings found yet.")
            elif choice == "16":
                break
        except Exception as e:
            if conn: conn.rollback()
            print(f"An error occurred in Vendor Menu: {e}")
        finally:
            if conn: conn.close()

# vendor menu functions
def vendor_update_plant(vendor, cur, conn):
    """Allows a vendor to update an existing plant's details."""
    print("\n--- UPDATE PLANT ---")
    cur.execute("SELECT id, name, price, stock FROM plants WHERE vendor_id=%s", (vendor["vendor_id"],))
    rows = cur.fetchall()
    if not rows:
        print("You have no plants to update.")
        return
    
    print_table(rows, ["Plant ID", "Name", "Price (Rs.)", "Stock"])
    plant_id = ask_int("Enter the Plant ID to update: ", min_val=1)
    
    cur.execute("SELECT name, price, stock FROM plants WHERE id=%s AND vendor_id=%s", (plant_id, vendor["vendor_id"]))
    plant_data = cur.fetchone()
    if not plant_data:
        print("Invalid Plant ID or plant does not belong to you.")
        return

    print("\n--- Current Details ---")
    print(f"Name: {plant_data[0]}")
    print(f"Price: {plant_data[1]}")
    print(f"Stock: {plant_data[2]}")
    print("-----------------------")
    
    new_name = input(f"Enter new name (current: {plant_data[0]}): ").strip() or plant_data[0]
    new_price = ask_float(f"Enter new price (current: {plant_data[1]}): ", allow_blank=True)
    new_stock = ask_int(f"Enter new stock (current: {plant_data[2]}): ", allow_blank=True)
    
    # Use existing value if input was blank
    final_price = new_price if new_price is not None else plant_data[1]
    final_stock = new_stock if new_stock is not None else plant_data[2]

    try:
        cur.execute("""
            UPDATE plants SET name=%s, price=%s, stock=%s WHERE id=%s AND vendor_id=%s
        """, (new_name, final_price, final_stock, plant_id, vendor["vendor_id"]))
        conn.commit()
        print("Plant updated successfully.")
    except Exception as e:
        conn.rollback()
        print(f"An error occurred: {e}")

def vendor_update_service(vendor, cur, conn):
    """Allows a vendor to update an existing service's details."""
    print("\n--- UPDATE SERVICE ---")
    cur.execute("SELECT id, service_name, hourly_rate, base_price, availability, recommended_workers, recommended_hours, travel_charge, notes FROM services WHERE vendor_id=%s", (vendor["vendor_id"],))
    rows = cur.fetchall()
    if not rows:
        print("You have no services to update.")
        return
        
    display_rows = []
    for r in rows:
        sid, name, hourly, base, avail, rec_w, rec_h, travel, notes = r
        price_info = f"₹{hourly}/hr/head" if hourly > 0 else f"₹{base} fixed" if base > 0 else "Contact"
        display_rows.append((sid, name, price_info, "Available" if avail == 1 else "Not Available", rec_w, rec_h, travel, notes or ""))
    print_table(display_rows, ["Service ID", "Name", "Price", "Availability", "Rec. Workers", "Rec. Hours", "Travel Charge", "Notes"])
    
    service_id = ask_int("Enter the Service ID to update: ", min_val=1)
    
    cur.execute("SELECT service_name, hourly_rate, base_price, availability, recommended_workers, recommended_hours, travel_charge, notes FROM services WHERE id=%s AND vendor_id=%s", (service_id, vendor["vendor_id"]))
    service_data = cur.fetchone()
    if not service_data:
        print("Invalid Service ID or service does not belong to you.")
        return
        
    print("\n--- Current Details ---")
    print(f"Name: {service_data[0]}")
    print(f"Hourly Rate: {service_data[1]}")
    print(f"Base Price: {service_data[2]}")
    print(f"Availability (1=Yes): {service_data[3]}")
    print(f"Recommended Workers: {service_data[4]}")
    print(f"Recommended Hours: {service_data[5]}")
    print(f"Travel Charge: {service_data[6]}")
    print(f"Notes: {service_data[7]}")
    print("-----------------------")

    new_name = input(f"Enter new name (current: {service_data[0]}): ").strip() or service_data[0]
    new_hourly = ask_float(f"Enter new hourly rate (current: {service_data[1]}): ", allow_blank=True)
    new_base = ask_float(f"Enter new base price (current: {service_data[2]}): ", allow_blank=True)
    new_availability = ask_int(f"Enter new availability (1=Yes, 0=No, current: {service_data[3]}): ", allow_blank=True)
    new_rec_workers = ask_int(f"Enter new recommended workers (current: {service_data[4]}): ", allow_blank=True)
    new_rec_hours = ask_float(f"Enter new recommended hours (current: {service_data[5]}): ", allow_blank=True)
    new_travel_charge = ask_float(f"Enter new travel charge (current: {service_data[6]}): ", allow_blank=True)
    new_notes = input(f"Enter new notes (current: {service_data[7]}): ").strip() or service_data[7]

    try:
        final_hourly = new_hourly if new_hourly is not None else service_data[1]
        final_base = new_base if new_base is not None else service_data[2]
        final_availability = new_availability if new_availability is not None else service_data[3]
        final_rec_workers = new_rec_workers if new_rec_workers is not None else service_data[4]
        final_rec_hours = new_rec_hours if new_rec_hours is not None else service_data[5]
        final_travel_charge = new_travel_charge if new_travel_charge is not None else service_data[6]
        
        cur.execute("""
            UPDATE services SET service_name=%s, hourly_rate=%s, base_price=%s, availability=%s, recommended_workers=%s, recommended_hours=%s, travel_charge=%s, notes=%s WHERE id=%s AND vendor_id=%s
        """, (new_name, final_hourly, final_base, final_availability, final_rec_workers, final_rec_hours, final_travel_charge, new_notes, service_id, vendor["vendor_id"]))
        conn.commit()
        print("Service updated successfully.")
    except Exception as e:
        conn.rollback()
        print(f"An error occurred: {e}")


def vendor_update_accessory(vendor, cur, conn):
    """Allows a vendor to update an existing accessory's details."""
    print("\n--- UPDATE ACCESSORY ---")
    cur.execute("SELECT id, name, description, price, stock FROM accessories WHERE vendor_id=%s", (vendor["vendor_id"],))
    rows = cur.fetchall()
    if not rows:
        print("You have no accessories to update.")
        return

    print_table(rows, ["Accessory ID", "Name", "Description", "Price (Rs.)", "Stock"])
    accessory_id = ask_int("Enter the Accessory ID to update: ", min_val=1)
    
    cur.execute("SELECT name, description, price, stock FROM accessories WHERE id=%s AND vendor_id=%s", (accessory_id, vendor["vendor_id"]))
    accessory_data = cur.fetchone()
    if not accessory_data:
        print("Invalid Accessory ID or accessory does not belong to you.")
        return
        
    print("\n--- Current Details ---")
    print(f"Name: {accessory_data[0]}")
    print(f"Description: {accessory_data[1]}")
    print(f"Price: {accessory_data[2]}")
    print(f"Stock: {accessory_data[3]}")
    print("-----------------------")

    new_name = input(f"Enter new name (current: {accessory_data[0]}): ").strip() or accessory_data[0]
    new_description = input(f"Enter new description (current: {accessory_data[1]}): ").strip() or accessory_data[1]
    new_price = ask_float(f"Enter new price (current: {accessory_data[2]}): ", allow_blank=True)
    new_stock = ask_int(f"Enter new stock (current: {accessory_data[3]}): ", allow_blank=True)
    
    final_price = new_price if new_price is not None else accessory_data[2]
    final_stock = new_stock if new_stock is not None else accessory_data[3]

    try:
        cur.execute("""
            UPDATE accessories SET name=%s, description=%s, price=%s, stock=%s WHERE id=%s AND vendor_id=%s
        """, (new_name, new_description, final_price, final_stock, accessory_id, vendor["vendor_id"]))
        conn.commit()
        print("Accessory updated successfully.")
    except Exception as e:
        conn.rollback()
        print(f"An error occurred: {e}")

def check_inventory(rows, item_type):
    low_stock = [row for row in rows if len(row) > 3 and row[3] < 5]
    if low_stock:
        print(f"\n--- LOW STOCK ALERT ({item_type.upper()}) ---")
        for item in low_stock:
            print(f"ID: {item[0]}, Name: {item[1]}, Stock: {item[3]}")

def vendor_add_plant(vendor, cur, conn):
    print("\n--- ADD PLANT ---")
    name = input("Enter plant name: ").strip()
    price = ask_float("Enter price (Rs.): ", min_val=0.01)
    stock = ask_int("Enter stock quantity: ", min_val=0)
    try:
        cur.execute("""
            INSERT INTO plants(vendor_id, name, price, stock)
            VALUES(%s,%s,%s,%s)
        """, (vendor["vendor_id"], name, price, stock))
        conn.commit()
        print("Plant added successfully.")
    except Exception as e:
        conn.rollback()
        print(f"An error occurred: {e}")

def vendor_add_service(vendor, cur, conn):
    print("\n--- ADD SERVICE ---")
    name = input("Enter service name: ").strip()
    hourly_rate = ask_float("Enter hourly rate per person (0 for fixed price): ", min_val=0, allow_blank=True)
    base_price = ask_float("Enter fixed base price (0 if hourly): ", min_val=0, allow_blank=True)
    
    final_hourly = hourly_rate if hourly_rate is not None else 0
    final_base = base_price if base_price is not None else 0

    if final_hourly == 0 and final_base == 0:
        print("You must enter either an hourly rate or a base price.")
        return
    availability = 1
    rec_workers = ask_int("Enter recommended number of workers: ", min_val=1)
    rec_hours = ask_float("Enter recommended hours: ", min_val=0.5)
    travel_charge = ask_float("Enter travel charge: ", min_val=0, allow_blank=True)
    notes = input("Enter notes/details: ").strip()
    try:
        cur.execute("""
            INSERT INTO services(vendor_id, service_name, hourly_rate, base_price, availability, recommended_workers, recommended_hours, travel_charge, notes)
            VALUES(%s,%s,%s,%s,%s,%s,%s,%s,%s)
        """, (vendor["vendor_id"], name, final_hourly, final_base, availability, rec_workers, rec_hours, travel_charge or 0, notes))
        conn.commit()
        print("Service added successfully.")
    except Exception as e:
        conn.rollback()
        print(f"An error occurred: {e}")

def vendor_add_accessory(vendor, cur, conn):
    print("\n--- ADD ACCESSORY ---")
    name = input("Enter accessory name: ").strip()
    description = input("Enter description: ").strip()
    price = ask_float("Enter price (Rs.): ", min_val=0.01)
    stock = ask_int("Enter stock quantity: ", min_val=0)
    try:
        cur.execute("""
            INSERT INTO accessories(vendor_id, name, description, price, stock)
            VALUES(%s,%s,%s,%s,%s)
        """, (vendor["vendor_id"], name, description, price, stock))
        conn.commit()
        print("Accessory added successfully.")
    except Exception as e:
        conn.rollback()
        print(f"An error occurred: {e}")

# admin menu
def admin_menu(admin_user):
    while True:
        print("\n--- ADMIN MENU ---")
        print("1. View All Users")
        print("2. Manage User")
        print("3. View All Vendors")
        print("4. Manage Vendor")
        print("5. Back")
        choice = input("Choice: ").strip()
        
        conn = None
        try:
            conn = get_db()
            cur = conn.cursor()

            if choice == "1":
                cur.execute("SELECT id, username, fullname, email, phone, role, location FROM users")
                rows = cur.fetchall()
                print_table(rows, ["ID", "Username", "Full Name", "Email", "Phone", "Role", "Location"])
            elif choice == "2":
                uid = ask_int("Enter User ID to manage: ", min_val=1)
                cur.execute("SELECT * FROM users WHERE id=%s", (uid,))
                user_data = cur.fetchone()
                if not user_data:
                    print("User not found.")
                    continue
                # NOTE: not printing password_hash/salt in plain text table
                print_table([user_data[:2] + user_data[4:]], ["ID", "Username", "Full Name", "Email", "Phone", "Role", "Location", "Address"])
                print("\n1. Edit User\n2. Delete User\n3. Back")
                manage_choice = input("Choice: ").strip()
                if manage_choice == "1":
                    fullname = input(f"Enter new full name ({user_data[4]}): ").strip() or user_data[4]
                    email = input(f"Enter new email ({user_data[5]}): ").strip() or user_data[5]
                    phone = input(f"Enter new phone ({user_data[6]}): ").strip() or user_data[6]
                    cur.execute("UPDATE users SET fullname=%s, email=%s, phone=%s WHERE id=%s", (fullname, email, phone, uid))
                    conn.commit()
                    print("User updated.")
                elif manage_choice == "2":
                    if input("Are you sure? This action is irreversible. (yes/no): ").lower() == 'yes':
                        cur.execute("DELETE FROM users WHERE id=%s", (uid,))
                        conn.commit()
                        print("User deleted.")
            elif choice == "3":
                cur.execute("SELECT * FROM vendors")
                rows = cur.fetchall()
                print_table(rows, ["ID", "User ID", "Shop Name", "Email", "Phone", "Business Type", "Location", "Approved"])
            elif choice == "4":
                cur.execute("SELECT * FROM vendors")
                rows = cur.fetchall()
                print_table(rows, ["ID", "User ID", "Shop Name", "Email", "Phone", "Business Type", "Location", "Approved"])    
                vid = ask_int("Enter Vendor ID to manage: ", min_val=1)
                cur.execute("SELECT * FROM vendors WHERE id=%s", (vid,))
                vendor_data = cur.fetchone()
                if not vendor_data:
                    print("Vendor not found.")
                    continue
                print_table([vendor_data], ["ID", "User ID", "Shop Name", "Email", "Phone", "Business Type", "Location", "Approved"])
                print("\n1. Approve/Decline\n2. Edit Vendor\n3. Delete Vendor\n4. Back")
                manage_choice = input("Choice: ").strip()
                if manage_choice == "1":
                    approval = ask_int("Approve (1) or Decline (0)? ", min_val=0)
                    if approval not in (0, 1):
                        print("Invalid approval choice.")
                        continue
                    cur.execute("UPDATE vendors SET approved=%s WHERE id=%s", (approval, vid))
                    conn.commit()
                    print("Vendor status updated.")
                elif manage_choice == "2":
                    shop_name = input(f"Enter new shop name ({vendor_data[2]}): ").strip() or vendor_data[2]
                    email = input(f"Enter new email ({vendor_data[3]}): ").strip() or vendor_data[3]
                    phone = input(f"Enter new phone ({vendor_data[4]}): ").strip() or vendor_data[4]
                    cur.execute("UPDATE vendors SET shop_name=%s, email=%s, phone=%s WHERE id=%s", (shop_name, email, phone, vid))
                    conn.commit()
                    print("Vendor updated.")
                elif manage_choice == "3":
                    if input("Are you sure? This will also delete all associated items. (yes/no): ").lower() == 'yes':
                        # The foreign key cascade on vendors will also delete the linked user account
                        cur.execute("DELETE FROM vendors WHERE id=%s", (vid,))
                        conn.commit()
                        print("Vendor and associated data deleted.")
            elif choice == "5":
                break
        except Exception as e:
            if conn: conn.rollback()
            print(f"An error occurred in Admin Menu: {e}")
        finally:
            if conn: conn.close()

# main menu
def main():
    try:
        setup_db() 
        
        while True:
            print("\n--- GROCALITY ---")
            print("1. Login")
            print("2. Signup")
            print("3. Exit")
            choice = input("Choice: ").strip()
            
            if choice == "1":
                user = login()
                if user:
                    print(f"Welcome, {user['fullname']}!")
                    if user["role"] == "user":
                        user_menu(user)
                    elif user["role"] == "vendor":
                        conn = get_db()
                        cur = conn.cursor()
                        cur.execute("SELECT approved, id FROM vendors WHERE user_id=%s", (user["id"],))
                        vendor_data = cur.fetchone()
                        conn.close()
                        if vendor_data and vendor_data[0] == 1:
                            user["vendor_id"] = vendor_data[1]
                            vendor_menu(user)
                        else:
                            print("Your vendor account is pending admin approval or has been declined.")
                    elif user["role"] == "admin":
                        admin_menu(user)
            elif choice == "2":
                signup()
            elif choice == "3":
                print("Thank you for using Grocality!")
                break
            else:
                print("Invalid choice, please try again.")
    except OperationalError:
        print("\n*** CRITICAL ERROR: Database is unavailable. Please ensure PostgreSQL is running and your connection settings are correct. ***")
    except Exception as e:
        print(f"An unexpected application error occurred: {e}")
        print("Exiting...")

if __name__ == "__main__":
    main()