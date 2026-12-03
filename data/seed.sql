PRAGMA foreign_keys = ON;

CREATE TABLE IF NOT EXISTS users (
    user_id TEXT PRIMARY KEY,
    name TEXT NOT NULL,
    email TEXT NOT NULL UNIQUE,
    phone TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS orders (
    order_id TEXT PRIMARY KEY,
    user_id TEXT NOT NULL,
    item_name TEXT NOT NULL,
    amount_inr REAL NOT NULL CHECK (amount_inr >= 0),
    status TEXT NOT NULL,
    delivered_at TEXT,
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

CREATE TABLE IF NOT EXISTS refund_tickets (
    ticket_id TEXT PRIMARY KEY,
    order_id TEXT NOT NULL,
    user_id TEXT NOT NULL,
    amount_inr REAL NOT NULL CHECK (amount_inr >= 0),
    reason TEXT NOT NULL,
    status TEXT NOT NULL,
    created_at TEXT NOT NULL,
    FOREIGN KEY (order_id) REFERENCES orders(order_id),
    FOREIGN KEY (user_id) REFERENCES users(user_id)
);

INSERT OR IGNORE INTO users (user_id, name, email, phone) VALUES
    ('USR-001', 'Aarav Sharma', 'aarav.sharma@example.com', '+91-9876543210'),
    ('USR-002', 'Diya Patel', 'diya.patel@example.com', '+91-9876501234'),
    ('USR-003', 'Kabir Reddy', 'kabir.reddy@example.com', '+91-9812345678'),
    ('USR-004', 'Ananya Iyer', 'ananya.iyer@example.com', '+91-9900112233');

INSERT OR IGNORE INTO orders (order_id, user_id, item_name, amount_inr, status, delivered_at) VALUES
    ('ORD-101', 'USR-001', 'Wireless Mouse', 899.00, 'DELIVERED', '2026-11-28 14:30:00'),
    ('ORD-102', 'USR-002', 'Cotton Bedsheet Set', 1499.00, 'DELIVERED', '2026-11-30 09:15:00'),
    ('ORD-904', 'USR-003', 'Sony Wireless Headphones', 4500.00, 'DELIVERED', '2026-11-25 18:45:00'),
    ('ORD-905', 'USR-004', 'Samsung Smartwatch', 12999.00, 'DELIVERED', '2026-12-01 12:10:00');

