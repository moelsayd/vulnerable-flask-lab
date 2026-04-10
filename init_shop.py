import sqlite3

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

