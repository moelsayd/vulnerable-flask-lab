# init_db.py
import sqlite3

# إنشاء shop.db
conn = sqlite3.connect('database/shop.db')
c = conn.cursor()
c.execute('''CREATE TABLE IF NOT EXISTS products
             (id INTEGER PRIMARY KEY, name TEXT, price REAL, category TEXT, description TEXT)''')
products = [
    (1, 'Laptop', 999.99, 'electronics', 'High performance laptop'),
    (2, 'Mouse', 19.99, 'electronics', 'Wireless mouse'),
    (3, 'Book', 9.99, 'books', 'Python programming'),
    (4, 'Phone', 499.99, 'electronics', 'Smartphone'),
]
c.executemany("INSERT OR IGNORE INTO products VALUES (?,?,?,?,?)", products)
conn.commit()
conn.close()

# flags.db سيتم إنشاؤها بواسطة app.py، لكن يمكن إنشاؤها هنا
conn = sqlite3.connect('database/flags.db')
c = conn.cursor()
c.execute('''CREATE TABLE IF NOT EXISTS flags
             (id INTEGER PRIMARY KEY, name TEXT, flag TEXT, points INTEGER)''')
c.execute('''CREATE TABLE IF NOT EXISTS user_flags
             (user_id INTEGER, flag_id INTEGER, timestamp TEXT)''')
c.execute('''CREATE TABLE IF NOT EXISTS user_progress
             (user_id INTEGER PRIMARY KEY, points INTEGER, level INTEGER)''')
conn.commit()
conn.close()
