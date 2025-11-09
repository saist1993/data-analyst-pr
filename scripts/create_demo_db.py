"""Create a demo sales database for testing."""
import sqlite3
from datetime import datetime, timedelta
import random

def create_demo_database():
    """Create a realistic sales database with customers, products, and orders."""
    conn = sqlite3.connect('databases/sales_demo.db')
    cursor = conn.cursor()

    # Create tables
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS customers (
            customer_id INTEGER PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT NOT NULL,
            city TEXT,
            country TEXT,
            signup_date DATE
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS products (
            product_id INTEGER PRIMARY KEY,
            product_name TEXT NOT NULL,
            category TEXT NOT NULL,
            price REAL NOT NULL,
            stock_quantity INTEGER
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS orders (
            order_id INTEGER PRIMARY KEY,
            customer_id INTEGER,
            order_date DATE NOT NULL,
            total_amount REAL NOT NULL,
            status TEXT,
            FOREIGN KEY (customer_id) REFERENCES customers(customer_id)
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS order_items (
            item_id INTEGER PRIMARY KEY,
            order_id INTEGER,
            product_id INTEGER,
            quantity INTEGER NOT NULL,
            unit_price REAL NOT NULL,
            FOREIGN KEY (order_id) REFERENCES orders(order_id),
            FOREIGN KEY (product_id) REFERENCES products(product_id)
        )
    ''')

    # Insert sample customers
    customers = [
        ('Alice Johnson', 'alice@email.com', 'New York', 'USA', '2023-01-15'),
        ('Bob Smith', 'bob@email.com', 'London', 'UK', '2023-02-20'),
        ('Carol White', 'carol@email.com', 'Toronto', 'Canada', '2023-03-10'),
        ('David Brown', 'david@email.com', 'Sydney', 'Australia', '2023-04-05'),
        ('Emma Davis', 'emma@email.com', 'Berlin', 'Germany', '2023-05-12'),
        ('Frank Wilson', 'frank@email.com', 'Paris', 'France', '2023-06-18'),
        ('Grace Lee', 'grace@email.com', 'Tokyo', 'Japan', '2023-07-22'),
        ('Henry Miller', 'henry@email.com', 'Mumbai', 'India', '2023-08-30'),
        ('Iris Garcia', 'iris@email.com', 'Madrid', 'Spain', '2023-09-14'),
        ('Jack Martinez', 'jack@email.com', 'Mexico City', 'Mexico', '2023-10-25'),
    ]

    cursor.executemany('''
        INSERT INTO customers (name, email, city, country, signup_date)
        VALUES (?, ?, ?, ?, ?)
    ''', customers)

    # Insert sample products
    products = [
        ('Laptop Pro', 'Electronics', 1299.99, 50),
        ('Wireless Mouse', 'Electronics', 29.99, 200),
        ('USB-C Cable', 'Accessories', 12.99, 500),
        ('Desk Chair', 'Furniture', 299.99, 75),
        ('Monitor 27"', 'Electronics', 399.99, 100),
        ('Keyboard Mechanical', 'Electronics', 149.99, 150),
        ('Desk Lamp', 'Furniture', 49.99, 120),
        ('Notebook Set', 'Office Supplies', 19.99, 300),
        ('Pen Pack', 'Office Supplies', 9.99, 400),
        ('External SSD 1TB', 'Electronics', 179.99, 80),
        ('Webcam HD', 'Electronics', 89.99, 90),
        ('Phone Stand', 'Accessories', 24.99, 250),
    ]

    cursor.executemany('''
        INSERT INTO products (product_name, category, price, stock_quantity)
        VALUES (?, ?, ?, ?)
    ''', products)

    # Insert sample orders and order items
    base_date = datetime(2024, 1, 1)
    order_id = 1
    item_id = 1

    statuses = ['Completed', 'Completed', 'Completed', 'Completed', 'Shipped', 'Processing']

    for customer_id in range(1, 11):
        # Each customer makes 2-5 orders
        num_orders = random.randint(2, 5)
        for _ in range(num_orders):
            order_date = base_date + timedelta(days=random.randint(0, 300))
            order_date_str = order_date.strftime('%Y-%m-%d')
            status = random.choice(statuses)

            # Each order has 1-4 items
            num_items = random.randint(1, 4)
            total_amount = 0
            order_items_data = []

            selected_products = random.sample(range(1, 13), num_items)
            for product_id in selected_products:
                # Get product price
                cursor.execute('SELECT price FROM products WHERE product_id = ?', (product_id,))
                price = cursor.fetchone()[0]

                quantity = random.randint(1, 3)
                unit_price = price
                total_amount += unit_price * quantity

                order_items_data.append((item_id, order_id, product_id, quantity, unit_price))
                item_id += 1

            # Insert order
            cursor.execute('''
                INSERT INTO orders (order_id, customer_id, order_date, total_amount, status)
                VALUES (?, ?, ?, ?, ?)
            ''', (order_id, customer_id, order_date_str, round(total_amount, 2), status))

            # Insert order items
            cursor.executemany('''
                INSERT INTO order_items (item_id, order_id, product_id, quantity, unit_price)
                VALUES (?, ?, ?, ?, ?)
            ''', order_items_data)

            order_id += 1

    conn.commit()
    conn.close()
    print("Demo database created successfully at databases/sales_demo.db")
    print(f"- {len(customers)} customers")
    print(f"- {len(products)} products")
    print(f"- {order_id - 1} orders with multiple items")

if __name__ == '__main__':
    create_demo_database()
