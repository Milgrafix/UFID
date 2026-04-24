import sqlite3
import os
import hashlib
import uuid
import time

DB_PATH = os.path.join(os.path.dirname(__file__), 'ufip.db')

def get_db():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn

def init_db():
    conn = get_db()
    c = conn.cursor()
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS users (
            id TEXT PRIMARY KEY,
            phone TEXT UNIQUE,
            name TEXT,
            password_hash TEXT,
            token TEXT
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS wallets (
            id TEXT PRIMARY KEY,
            user_id TEXT,
            network TEXT,
            balance REAL,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')
    
    c.execute('''
        CREATE TABLE IF NOT EXISTS transactions (
            id TEXT PRIMARY KEY,
            user_id TEXT,
            from_network TEXT,
            to_network TEXT,
            recipient_phone TEXT,
            amount REAL,
            timestamp INTEGER,
            status TEXT,
            FOREIGN KEY(user_id) REFERENCES users(id)
        )
    ''')
    
    conn.commit()
    conn.close()

def hash_password(password):
    return hashlib.sha256(password.encode()).hexdigest()

def generate_token():
    return str(uuid.uuid4())

def create_user(phone, name, password):
    conn = get_db()
    c = conn.cursor()
    try:
        user_id = str(uuid.uuid4())
        c.execute('INSERT INTO users (id, phone, name, password_hash) VALUES (?, ?, ?, ?)', 
                  (user_id, phone, name, hash_password(password)))
        
        # Give them some mock wallets
        for network in ['EcoCash', 'OneMoney', 'InnBucks']:
            c.execute('INSERT INTO wallets (id, user_id, network, balance) VALUES (?, ?, ?, ?)',
                      (str(uuid.uuid4()), user_id, network, 500.0)) # 500 initial balance
        conn.commit()
        return True
    except sqlite3.IntegrityError:
        return False
    finally:
        conn.close()

def login_user(phone, password):
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT id, password_hash FROM users WHERE phone = ?', (phone,))
    user = c.fetchone()
    if user and user['password_hash'] == hash_password(password):
        token = generate_token()
        c.execute('UPDATE users SET token = ? WHERE id = ?', (token, user['id']))
        conn.commit()
        conn.close()
        return token
    conn.close()
    return None

def get_user_by_token(token):
    if not token:
        return None
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT id, phone, name FROM users WHERE token = ?', (token,))
    user = c.fetchone()
    conn.close()
    return dict(user) if user else None

def get_user_by_phone(phone):
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT id, name FROM users WHERE phone = ?', (phone,))
    user = c.fetchone()
    conn.close()
    return dict(user) if user else None

def get_wallets(user_id):
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT id, network, balance FROM wallets WHERE user_id = ?', (user_id,))
    wallets = [dict(w) for w in c.fetchall()]
    conn.close()
    return wallets

def process_transfer(user_id, from_network, to_network, recipient_phone, amount):
    if amount <= 0:
        return False, "Invalid amount"
        
    conn = get_db()
    c = conn.cursor()
    try:
        # Check sender wallet
        c.execute('SELECT id, balance FROM wallets WHERE user_id = ? AND network = ?', (user_id, from_network))
        sender_wallet = c.fetchone()
        
        if not sender_wallet or sender_wallet['balance'] < amount:
            return False, "Insufficient funds or invalid wallet"
            
        # Deduct from sender
        c.execute('UPDATE wallets SET balance = balance - ? WHERE id = ?', (amount, sender_wallet['id']))
        
        # Log transaction
        tx_id = str(uuid.uuid4())
        timestamp = int(time.time())
        
        # Check if recipient exists on our system
        c.execute('SELECT id FROM users WHERE phone = ?', (recipient_phone,))
        recipient = c.fetchone()
        
        if recipient:
            # Credit recipient if they are in the system (Simulated Cross-Network Routing)
            c.execute('UPDATE wallets SET balance = balance + ? WHERE user_id = ? AND network = ?', 
                      (amount, recipient['id'], to_network))
        
        c.execute('''INSERT INTO transactions 
                     (id, user_id, from_network, to_network, recipient_phone, amount, timestamp, status) 
                     VALUES (?, ?, ?, ?, ?, ?, ?, ?)''',
                  (tx_id, user_id, from_network, to_network, recipient_phone, amount, timestamp, 'SUCCESS'))
                  
        conn.commit()
        return True, "Transfer successful"
    except Exception as e:
        conn.rollback()
        return False, str(e)
    finally:
        conn.close()

def get_history(user_id):
    conn = get_db()
    c = conn.cursor()
    c.execute('SELECT * FROM transactions WHERE user_id = ? ORDER BY timestamp DESC', (user_id,))
    txs = [dict(tx) for tx in c.fetchall()]
    
    # Also get incoming transactions if we want to be thorough, but let's just stick to outgoing for simplicity
    c.execute('''SELECT t.* FROM transactions t 
                 JOIN users u ON u.phone = t.recipient_phone 
                 WHERE u.id = ? ORDER BY timestamp DESC''', (user_id,))
    incoming_txs = [dict(tx) for tx in c.fetchall()]
    
    # Merge and sort
    all_txs = txs + incoming_txs
    # remove duplicates
    seen = set()
    unique_txs = []
    for t in all_txs:
        if t['id'] not in seen:
            seen.add(t['id'])
            unique_txs.append(t)
            
    unique_txs.sort(key=lambda x: x['timestamp'], reverse=True)
    conn.close()
    return unique_txs

# Initialize DB on load
init_db()
