-- ============================================
-- Sample MySQL Database for Migration Testing
-- This creates realistic tables to test:
-- 1. Data type conversions (MySQL -> PostgreSQL)
-- 2. Relationships and foreign keys
-- 3. Indexes and constraints
-- 4. Various data types
-- ============================================

USE source_db;

-- ============================================
-- Users Table
-- Tests: AUTO_INCREMENT, VARCHAR, DATETIME, ENUM, TINYINT(1) as boolean
-- ============================================
CREATE TABLE users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    email VARCHAR(255) NOT NULL UNIQUE,
    username VARCHAR(100) NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    first_name VARCHAR(100),
    last_name VARCHAR(100),
    phone VARCHAR(20),
    status ENUM('active', 'inactive', 'suspended', 'pending') DEFAULT 'pending',
    is_verified TINYINT(1) DEFAULT 0,
    is_admin TINYINT(1) DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    last_login DATETIME,
    INDEX idx_email (email),
    INDEX idx_status (status)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- Categories Table
-- Tests: Self-referencing foreign key (hierarchical data)
-- ============================================
CREATE TABLE categories (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    slug VARCHAR(100) NOT NULL UNIQUE,
    description TEXT,
    parent_id INT,
    sort_order INT DEFAULT 0,
    is_active TINYINT(1) DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (parent_id) REFERENCES categories(id) ON DELETE SET NULL,
    INDEX idx_parent (parent_id),
    INDEX idx_slug (slug)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- Products Table
-- Tests: DECIMAL, TEXT, JSON, MEDIUMTEXT, multiple foreign keys
-- ============================================
CREATE TABLE products (
    id INT AUTO_INCREMENT PRIMARY KEY,
    sku VARCHAR(50) NOT NULL UNIQUE,
    name VARCHAR(255) NOT NULL,
    description TEXT,
    long_description MEDIUMTEXT,
    price DECIMAL(10, 2) NOT NULL,
    cost_price DECIMAL(10, 2),
    compare_price DECIMAL(10, 2),
    quantity INT DEFAULT 0,
    min_quantity INT DEFAULT 1,
    category_id INT,
    attributes JSON,
    weight DECIMAL(8, 3),
    dimensions JSON,
    is_active TINYINT(1) DEFAULT 1,
    is_featured TINYINT(1) DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    FOREIGN KEY (category_id) REFERENCES categories(id) ON DELETE SET NULL,
    INDEX idx_sku (sku),
    INDEX idx_category (category_id),
    INDEX idx_price (price),
    FULLTEXT INDEX idx_search (name, description)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- Orders Table
-- Tests: ENUM, multiple statuses, foreign keys
-- ============================================
CREATE TABLE orders (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_number VARCHAR(50) NOT NULL UNIQUE,
    user_id INT NOT NULL,
    status ENUM('pending', 'processing', 'shipped', 'delivered', 'cancelled', 'refunded') DEFAULT 'pending',
    payment_status ENUM('pending', 'paid', 'failed', 'refunded') DEFAULT 'pending',
    subtotal DECIMAL(10, 2) NOT NULL,
    tax_amount DECIMAL(10, 2) DEFAULT 0,
    shipping_amount DECIMAL(10, 2) DEFAULT 0,
    discount_amount DECIMAL(10, 2) DEFAULT 0,
    total_amount DECIMAL(10, 2) NOT NULL,
    currency VARCHAR(3) DEFAULT 'USD',
    shipping_address JSON,
    billing_address JSON,
    notes TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    shipped_at DATETIME,
    delivered_at DATETIME,
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
    INDEX idx_user (user_id),
    INDEX idx_status (status),
    INDEX idx_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- Order Items Table
-- Tests: Composite relationships
-- ============================================
CREATE TABLE order_items (
    id INT AUTO_INCREMENT PRIMARY KEY,
    order_id INT NOT NULL,
    product_id INT NOT NULL,
    quantity INT NOT NULL DEFAULT 1,
    unit_price DECIMAL(10, 2) NOT NULL,
    total_price DECIMAL(10, 2) NOT NULL,
    attributes JSON,
    FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE RESTRICT,
    INDEX idx_order (order_id),
    INDEX idx_product (product_id)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- Audit Log Table
-- Tests: BIGINT, LONGTEXT, IP addresses
-- ============================================
CREATE TABLE audit_logs (
    id BIGINT AUTO_INCREMENT PRIMARY KEY,
    user_id INT,
    action VARCHAR(100) NOT NULL,
    entity_type VARCHAR(100),
    entity_id INT,
    old_values LONGTEXT,
    new_values LONGTEXT,
    ip_address VARCHAR(45),
    user_agent TEXT,
    created_at DATETIME(6) DEFAULT CURRENT_TIMESTAMP(6),
    FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE SET NULL,
    INDEX idx_user (user_id),
    INDEX idx_action (action),
    INDEX idx_entity (entity_type, entity_id),
    INDEX idx_created (created_at)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- Settings Table (Key-Value Store)
-- Tests: Various value types stored as TEXT
-- ============================================
CREATE TABLE settings (
    id INT AUTO_INCREMENT PRIMARY KEY,
    setting_key VARCHAR(100) NOT NULL UNIQUE,
    setting_value TEXT,
    setting_type ENUM('string', 'integer', 'boolean', 'json', 'array') DEFAULT 'string',
    description TEXT,
    is_public TINYINT(1) DEFAULT 0,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_key (setting_key)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- ============================================
-- INSERT SAMPLE DATA
-- ============================================

-- Users
INSERT INTO users (email, username, password_hash, first_name, last_name, phone, status, is_verified, is_admin) VALUES
('admin@example.com', 'admin', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.SIyZ/Pf/jBHNwe', 'Admin', 'User', '+1-555-0100', 'active', 1, 1),
('john.doe@example.com', 'johndoe', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.SIyZ/Pf/jBHNwe', 'John', 'Doe', '+1-555-0101', 'active', 1, 0),
('jane.smith@example.com', 'janesmith', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.SIyZ/Pf/jBHNwe', 'Jane', 'Smith', '+1-555-0102', 'active', 1, 0),
('bob.wilson@example.com', 'bobwilson', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.SIyZ/Pf/jBHNwe', 'Bob', 'Wilson', '+1-555-0103', 'inactive', 0, 0),
('alice.brown@example.com', 'alicebrown', '$2b$12$LQv3c1yqBWVHxkd0LHAkCOYz6TtxMQJqhN8/X4.SIyZ/Pf/jBHNwe', 'Alice', 'Brown', '+1-555-0104', 'pending', 0, 0);

-- Categories (hierarchical)
INSERT INTO categories (name, slug, description, parent_id, sort_order, is_active) VALUES
('Electronics', 'electronics', 'Electronic devices and accessories', NULL, 1, 1),
('Clothing', 'clothing', 'Fashion and apparel', NULL, 2, 1),
('Home & Garden', 'home-garden', 'Home improvement and garden supplies', NULL, 3, 1),
('Computers', 'computers', 'Desktop and laptop computers', 1, 1, 1),
('Smartphones', 'smartphones', 'Mobile phones and tablets', 1, 2, 1),
('Men''s Clothing', 'mens-clothing', 'Clothing for men', 2, 1, 1),
('Women''s Clothing', 'womens-clothing', 'Clothing for women', 2, 2, 1),
('Laptops', 'laptops', 'Portable computers', 4, 1, 1),
('Desktops', 'desktops', 'Desktop computers', 4, 2, 1);

-- Products
INSERT INTO products (sku, name, description, price, cost_price, quantity, category_id, attributes, weight, is_active, is_featured) VALUES
('LAPTOP-001', 'ProBook 15 Laptop', 'High-performance laptop with 15.6" display', 999.99, 750.00, 50, 8, '{"cpu": "Intel i7", "ram": "16GB", "storage": "512GB SSD"}', 2.100, 1, 1),
('LAPTOP-002', 'UltraSlim 13 Laptop', 'Lightweight laptop for professionals', 1299.99, 950.00, 30, 8, '{"cpu": "Intel i5", "ram": "8GB", "storage": "256GB SSD"}', 1.200, 1, 1),
('PHONE-001', 'SmartPhone X Pro', 'Latest flagship smartphone', 799.99, 600.00, 100, 5, '{"screen": "6.5 inch", "camera": "108MP", "battery": "5000mAh"}', 0.195, 1, 1),
('PHONE-002', 'SmartPhone Lite', 'Budget-friendly smartphone', 299.99, 200.00, 200, 5, '{"screen": "6.1 inch", "camera": "48MP", "battery": "4000mAh"}', 0.175, 1, 0),
('SHIRT-001', 'Classic Cotton Shirt', 'Comfortable cotton shirt for everyday wear', 49.99, 25.00, 500, 6, '{"material": "100% Cotton", "sizes": ["S", "M", "L", "XL"]}', 0.250, 1, 0),
('DRESS-001', 'Summer Floral Dress', 'Light and airy summer dress', 79.99, 40.00, 150, 7, '{"material": "Polyester blend", "sizes": ["XS", "S", "M", "L"]}', 0.300, 1, 1),
('DESKTOP-001', 'PowerStation Pro', 'High-end desktop workstation', 1999.99, 1500.00, 20, 9, '{"cpu": "AMD Ryzen 9", "ram": "32GB", "storage": "1TB NVMe"}', 12.500, 1, 0);

-- Orders
INSERT INTO orders (order_number, user_id, status, payment_status, subtotal, tax_amount, shipping_amount, total_amount, shipping_address, billing_address) VALUES
('ORD-2024-0001', 2, 'delivered', 'paid', 999.99, 80.00, 15.00, 1094.99, '{"street": "123 Main St", "city": "New York", "state": "NY", "zip": "10001", "country": "US"}', '{"street": "123 Main St", "city": "New York", "state": "NY", "zip": "10001", "country": "US"}'),
('ORD-2024-0002', 2, 'shipped', 'paid', 1099.98, 88.00, 0.00, 1187.98, '{"street": "123 Main St", "city": "New York", "state": "NY", "zip": "10001", "country": "US"}', '{"street": "123 Main St", "city": "New York", "state": "NY", "zip": "10001", "country": "US"}'),
('ORD-2024-0003', 3, 'processing', 'paid', 79.99, 6.40, 5.99, 92.38, '{"street": "456 Oak Ave", "city": "Los Angeles", "state": "CA", "zip": "90001", "country": "US"}', '{"street": "456 Oak Ave", "city": "Los Angeles", "state": "CA", "zip": "90001", "country": "US"}'),
('ORD-2024-0004', 3, 'pending', 'pending', 349.98, 28.00, 10.00, 387.98, '{"street": "456 Oak Ave", "city": "Los Angeles", "state": "CA", "zip": "90001", "country": "US"}', '{"street": "456 Oak Ave", "city": "Los Angeles", "state": "CA", "zip": "90001", "country": "US"}');

-- Order Items
INSERT INTO order_items (order_id, product_id, quantity, unit_price, total_price) VALUES
(1, 1, 1, 999.99, 999.99),
(2, 3, 1, 799.99, 799.99),
(2, 4, 1, 299.99, 299.99),
(3, 6, 1, 79.99, 79.99),
(4, 5, 2, 49.99, 99.98),
(4, 4, 1, 299.99, 299.99);

-- Audit Logs
INSERT INTO audit_logs (user_id, action, entity_type, entity_id, old_values, new_values, ip_address) VALUES
(1, 'CREATE', 'users', 2, NULL, '{"email": "john.doe@example.com"}', '192.168.1.100'),
(1, 'CREATE', 'users', 3, NULL, '{"email": "jane.smith@example.com"}', '192.168.1.100'),
(2, 'CREATE', 'orders', 1, NULL, '{"order_number": "ORD-2024-0001"}', '10.0.0.50'),
(1, 'UPDATE', 'orders', 1, '{"status": "pending"}', '{"status": "delivered"}', '192.168.1.100');

-- Settings
INSERT INTO settings (setting_key, setting_value, setting_type, description, is_public) VALUES
('site_name', 'Test E-Commerce Store', 'string', 'Name of the website', 1),
('items_per_page', '20', 'integer', 'Number of items to display per page', 0),
('enable_reviews', 'true', 'boolean', 'Enable product reviews', 0),
('supported_currencies', '["USD", "EUR", "GBP"]', 'json', 'List of supported currencies', 1),
('tax_rate', '0.08', 'string', 'Default tax rate', 0);

-- ============================================
-- Stored Procedure (to test procedure migration)
-- ============================================
DELIMITER //

CREATE PROCEDURE GetUserOrders(IN p_user_id INT)
BEGIN
    SELECT 
        o.id,
        o.order_number,
        o.status,
        o.total_amount,
        o.created_at,
        COUNT(oi.id) as item_count
    FROM orders o
    LEFT JOIN order_items oi ON o.id = oi.order_id
    WHERE o.user_id = p_user_id
    GROUP BY o.id
    ORDER BY o.created_at DESC;
END //

CREATE PROCEDURE GetProductsByCategory(IN p_category_id INT)
BEGIN
    SELECT 
        p.*,
        c.name as category_name
    FROM products p
    LEFT JOIN categories c ON p.category_id = c.id
    WHERE p.category_id = p_category_id 
       OR p.category_id IN (SELECT id FROM categories WHERE parent_id = p_category_id)
    ORDER BY p.name;
END //

DELIMITER ;

-- ============================================
-- View (to test view migration)
-- ============================================
CREATE VIEW order_summary AS
SELECT 
    o.id as order_id,
    o.order_number,
    u.email as customer_email,
    CONCAT(u.first_name, ' ', u.last_name) as customer_name,
    o.status,
    o.payment_status,
    o.total_amount,
    COUNT(oi.id) as total_items,
    o.created_at
FROM orders o
JOIN users u ON o.user_id = u.id
LEFT JOIN order_items oi ON o.id = oi.order_id
GROUP BY o.id;

-- Done!
SELECT 'Sample database initialized successfully!' as message;
