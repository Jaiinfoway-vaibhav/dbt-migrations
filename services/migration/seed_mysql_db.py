"""Seed MySQL database using migration service database connector."""

import asyncio
import logging
import os
import sys
from pathlib import Path
from dotenv import load_dotenv

# Load .env file from project root
env_path = Path(__file__).parent.parent.parent / ".env"
if env_path.exists():
    load_dotenv(env_path)
else:
    load_dotenv()

# Add parent directory to path to allow imports
sys.path.insert(0, str(Path(__file__).parent.parent.parent))

from services.migration.src.database_connectors import MCPDatabaseConnector

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def seed_database():
    """Seed MySQL database with tables, functions, and triggers using migration service connector."""
    connector = MCPDatabaseConnector()
    
    try:
        # Connect to MySQL
        host = os.getenv("MYSQL_HOST", "localhost")
        port = int(os.getenv("MYSQL_PORT", "3306"))
        database = os.getenv("MYSQL_DATABASE", "mydb")
        user = os.getenv("MYSQL_USER", "root")
        password = os.getenv("MYSQL_PASSWORD", "root")
        
        logger.info(f"Connecting to MySQL: {host}:{port}/{database}")
        conn_result = await connector.connect_mysql(
            host=host,
            port=port,
            database=database,
            user=user,
            password=password
        )
        
        if not conn_result.get("success"):
            logger.error(f"Failed to connect: {conn_result.get('error')}")
            return
        
        connection_id = conn_result["connection_id"]
        logger.info("✅ Connected to MySQL database")
        
        # 1. Create Users table
        logger.info("Creating users table...")
        await connector.execute_query(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INT AUTO_INCREMENT PRIMARY KEY,
                username VARCHAR(50) NOT NULL UNIQUE,
                email VARCHAR(100) NOT NULL,
                full_name VARCHAR(100),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
                status ENUM('active', 'inactive', 'suspended') DEFAULT 'active'
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """,
            db_type="mysql",
            connection_id=connection_id
        )
        
        # Insert 5 users
        users_data = [
            ('john_doe', 'john@example.com', 'John Doe', 'active'),
            ('jane_smith', 'jane@example.com', 'Jane Smith', 'active'),
            ('bob_wilson', 'bob@example.com', 'Bob Wilson', 'inactive'),
            ('alice_brown', 'alice@example.com', 'Alice Brown', 'active'),
            ('charlie_davis', 'charlie@example.com', 'Charlie Davis', 'suspended')
        ]
        for user_data in users_data:
            await connector.execute_query(
                f"""
                INSERT INTO users (username, email, full_name, status)
                VALUES ('{user_data[0]}', '{user_data[1]}', '{user_data[2]}', '{user_data[3]}')
                ON DUPLICATE KEY UPDATE email=VALUES(email), full_name=VALUES(full_name), status=VALUES(status)
                """,
                db_type="mysql",
                connection_id=connection_id
            )
        logger.info(f"✅ Inserted {len(users_data)} users")
        
        # 2. Create Products table
        logger.info("Creating products table...")
        await connector.execute_query(
            """
            CREATE TABLE IF NOT EXISTS products (
                id INT AUTO_INCREMENT PRIMARY KEY,
                name VARCHAR(100) NOT NULL,
                description TEXT,
                price DECIMAL(10, 2) NOT NULL,
                stock_quantity INT DEFAULT 0,
                category VARCHAR(50),
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """,
            db_type="mysql",
            connection_id=connection_id
        )
        
        # Insert 5 products
        products_data = [
            ('Laptop Pro', 'High-performance laptop', 1299.99, 15, 'Electronics'),
            ('Wireless Mouse', 'Ergonomic wireless mouse', 29.99, 50, 'Accessories'),
            ('USB-C Cable', 'Fast charging cable', 19.99, 100, 'Accessories'),
            ('Monitor 27"', '4K Ultra HD monitor', 499.99, 25, 'Electronics'),
            ('Keyboard Mechanical', 'RGB mechanical keyboard', 89.99, 30, 'Accessories')
        ]
        for prod_data in products_data:
            await connector.execute_query(
                f"""
                INSERT INTO products (name, description, price, stock_quantity, category)
                VALUES ('{prod_data[0]}', '{prod_data[1]}', {prod_data[2]}, {prod_data[3]}, '{prod_data[4]}')
                ON DUPLICATE KEY UPDATE name=VALUES(name), description=VALUES(description), 
                price=VALUES(price), stock_quantity=VALUES(stock_quantity), category=VALUES(category)
                """,
                db_type="mysql",
                connection_id=connection_id
            )
        logger.info(f"✅ Inserted {len(products_data)} products")
        
        # 3. Create Orders table
        logger.info("Creating orders table...")
        await connector.execute_query(
            """
            CREATE TABLE IF NOT EXISTS orders (
                id INT AUTO_INCREMENT PRIMARY KEY,
                user_id INT NOT NULL,
                order_date DATETIME DEFAULT CURRENT_TIMESTAMP,
                total_amount DECIMAL(10, 2) NOT NULL,
                status ENUM('pending', 'processing', 'shipped', 'delivered', 'cancelled') DEFAULT 'pending',
                shipping_address TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE,
                INDEX idx_user_id (user_id),
                INDEX idx_order_date (order_date)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """,
            db_type="mysql",
            connection_id=connection_id
        )
        
        # Insert 5 orders
        orders_data = [
            (1, '2025-01-15 10:30:00', 1329.98, 'shipped', '123 Main St, City, State 12345'),
            (2, '2025-01-16 14:20:00', 49.98, 'delivered', '456 Oak Ave, City, State 12346'),
            (1, '2025-01-17 09:15:00', 19.99, 'processing', '123 Main St, City, State 12345'),
            (4, '2025-01-18 16:45:00', 589.98, 'pending', '789 Pine Rd, City, State 12347'),
            (2, '2025-01-19 11:00:00', 89.99, 'shipped', '456 Oak Ave, City, State 12346')
        ]
        for order_data in orders_data:
            await connector.execute_query(
                f"""
                INSERT INTO orders (user_id, order_date, total_amount, status, shipping_address)
                VALUES ({order_data[0]}, '{order_data[1]}', {order_data[2]}, '{order_data[3]}', '{order_data[4]}')
                ON DUPLICATE KEY UPDATE user_id=VALUES(user_id), order_date=VALUES(order_date),
                total_amount=VALUES(total_amount), status=VALUES(status), shipping_address=VALUES(shipping_address)
                """,
                db_type="mysql",
                connection_id=connection_id
            )
        logger.info(f"✅ Inserted {len(orders_data)} orders")
        
        # 4. Create Order Items table
        logger.info("Creating order_items table...")
        await connector.execute_query(
            """
            CREATE TABLE IF NOT EXISTS order_items (
                id INT AUTO_INCREMENT PRIMARY KEY,
                order_id INT NOT NULL,
                product_id INT NOT NULL,
                quantity INT NOT NULL DEFAULT 1,
                unit_price DECIMAL(10, 2) NOT NULL,
                subtotal DECIMAL(10, 2) GENERATED ALWAYS AS (quantity * unit_price) STORED,
                FOREIGN KEY (order_id) REFERENCES orders(id) ON DELETE CASCADE,
                FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
                INDEX idx_order_id (order_id),
                INDEX idx_product_id (product_id)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """,
            db_type="mysql",
            connection_id=connection_id
        )
        
        # Insert 5 order items
        order_items_data = [
            (1, 1, 1, 1299.99),
            (1, 2, 1, 29.99),
            (2, 2, 1, 29.99),
            (2, 3, 1, 19.99),
            (3, 3, 1, 19.99)
        ]
        for item_data in order_items_data:
            await connector.execute_query(
                f"""
                INSERT INTO order_items (order_id, product_id, quantity, unit_price)
                VALUES ({item_data[0]}, {item_data[1]}, {item_data[2]}, {item_data[3]})
                ON DUPLICATE KEY UPDATE order_id=VALUES(order_id), product_id=VALUES(product_id),
                quantity=VALUES(quantity), unit_price=VALUES(unit_price)
                """,
                db_type="mysql",
                connection_id=connection_id
            )
        logger.info(f"✅ Inserted {len(order_items_data)} order items")
        
        # 5. Create Audit Log table
        logger.info("Creating audit_log table...")
        await connector.execute_query(
            """
            CREATE TABLE IF NOT EXISTS audit_log (
                id INT AUTO_INCREMENT PRIMARY KEY,
                table_name VARCHAR(50) NOT NULL,
                record_id INT NOT NULL,
                action VARCHAR(20) NOT NULL,
                old_values JSON,
                new_values JSON,
                changed_by VARCHAR(50),
                changed_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                INDEX idx_table_record (table_name, record_id),
                INDEX idx_changed_at (changed_at)
            ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4
            """,
            db_type="mysql",
            connection_id=connection_id
        )
        
        # Insert 5 audit log entries
        audit_log_data = [
            ('users', 1, 'INSERT', None, '{"username": "john_doe", "email": "john@example.com"}', 'system'),
            ('products', 1, 'INSERT', None, '{"name": "Laptop Pro", "price": 1299.99}', 'system'),
            ('orders', 1, 'INSERT', None, '{"user_id": 1, "total_amount": 1329.98}', 'system'),
            ('users', 2, 'UPDATE', '{"status": "active"}', '{"status": "inactive"}', 'admin'),
            ('orders', 1, 'UPDATE', '{"status": "pending"}', '{"status": "shipped"}', 'admin')
        ]
        for audit_data in audit_log_data:
            old_val = f"'{audit_data[3]}'" if audit_data[3] else "NULL"
            await connector.execute_query(
                f"""
                INSERT INTO audit_log (table_name, record_id, action, old_values, new_values, changed_by)
                VALUES ('{audit_data[0]}', {audit_data[1]}, '{audit_data[2]}', {old_val}, '{audit_data[4]}', '{audit_data[5]}')
                """,
                db_type="mysql",
                connection_id=connection_id
            )
        logger.info(f"✅ Inserted {len(audit_log_data)} audit log entries")
        
        # Set log_bin_trust_function_creators to allow function/trigger creation without SUPER privilege
        # For Docker MySQL, this needs to be set in the container startup or config
        logger.info("Setting log_bin_trust_function_creators...")
        
        # Try to set GLOBAL (requires SUPER privilege or root user)
        global_result = await connector.execute_query(
            "SET GLOBAL log_bin_trust_function_creators = 1",
            db_type="mysql",
            connection_id=connection_id
        )
        
        # Always try SESSION level (works for current connection)
        session_result = await connector.execute_query(
            "SET SESSION log_bin_trust_function_creators = 1",
            db_type="mysql",
            connection_id=connection_id
        )
        
        if global_result.get("success"):
            logger.info("✅ Set log_bin_trust_function_creators (GLOBAL)")
        elif session_result.get("success"):
            logger.info("✅ Set log_bin_trust_function_creators (SESSION - functions/triggers will work for this session)")
        else:
            logger.error("❌ Could not set log_bin_trust_function_creators via SQL")
            logger.error("")
            logger.error("For Docker MySQL, you need to set this at the container level:")
            logger.error("")
            logger.error("Option 1 - Add to docker run command:")
            logger.error("  docker run ... mysql:8.0 --log-bin-trust-function-creators=1")
            logger.error("")
            logger.error("Option 2 - Connect as root and set globally:")
            logger.error("  docker exec -it <container> mysql -uroot -p")
            logger.error("  SET GLOBAL log_bin_trust_function_creators = 1;")
            logger.error("")
            logger.error("Option 3 - Add to docker-compose.yml:")
            logger.error("  command: --log-bin-trust-function-creators=1")
            logger.error("")
            logger.error("See services/migration/mysql-docker-setup.md for details")
            logger.error("")
            logger.warning("⚠️ Continuing without functions/triggers - they will fail to create")
        
        # Create Stored Functions
        logger.info("Creating stored functions...")
        functions = [
            ("calculate_order_total", """
                CREATE FUNCTION calculate_order_total(order_id_param INT)
                RETURNS DECIMAL(10, 2)
                DETERMINISTIC
                READS SQL DATA
                BEGIN
                    DECLARE total DECIMAL(10, 2) DEFAULT 0;
                    SELECT COALESCE(SUM(subtotal), 0) INTO total
                    FROM order_items
                    WHERE order_id = order_id_param;
                    RETURN total;
                END
            """),
            ("get_user_order_count", """
                CREATE FUNCTION get_user_order_count(user_id_param INT)
                RETURNS INT
                DETERMINISTIC
                READS SQL DATA
                BEGIN
                    DECLARE order_count INT DEFAULT 0;
                    SELECT COUNT(*) INTO order_count
                    FROM orders
                    WHERE user_id = user_id_param;
                    RETURN order_count;
                END
            """),
            ("format_currency", """
                CREATE FUNCTION format_currency(amount DECIMAL(10, 2))
                RETURNS VARCHAR(20)
                DETERMINISTIC
                NO SQL
                BEGIN
                    RETURN CONCAT('$', FORMAT(amount, 2));
                END
            """),
            ("check_stock_available", """
                CREATE FUNCTION check_stock_available(product_id_param INT, requested_quantity INT)
                RETURNS BOOLEAN
                DETERMINISTIC
                READS SQL DATA
                BEGIN
                    DECLARE available_stock INT;
                    SELECT stock_quantity INTO available_stock
                    FROM products
                    WHERE id = product_id_param;
                    RETURN available_stock >= requested_quantity;
                END
            """),
            ("get_product_total_sales", """
                CREATE FUNCTION get_product_total_sales(product_id_param INT)
                RETURNS DECIMAL(10, 2)
                DETERMINISTIC
                READS SQL DATA
                BEGIN
                    DECLARE total_sales DECIMAL(10, 2) DEFAULT 0;
                    SELECT COALESCE(SUM(subtotal), 0) INTO total_sales
                    FROM order_items
                    WHERE product_id = product_id_param;
                    RETURN total_sales;
                END
            """)
        ]
        
        for func_name, func_body in functions:
            # Drop existing function if it exists
            drop_result = await connector.execute_query(
                f"DROP FUNCTION IF EXISTS {func_name}",
                db_type="mysql",
                connection_id=connection_id
            )
            # Create function
            create_result = await connector.execute_query(
                func_body,
                db_type="mysql",
                connection_id=connection_id
            )
            if create_result.get("success"):
                logger.info(f"✅ Created function: {func_name}")
            else:
                logger.error(f"❌ Failed to create function {func_name}: {create_result.get('error')}")
        
        # Create Triggers
        logger.info("Creating triggers...")
        triggers = [
            ("update_stock_on_order_item", """
                CREATE TRIGGER update_stock_on_order_item
                AFTER INSERT ON order_items
                FOR EACH ROW
                BEGIN
                    UPDATE products
                    SET stock_quantity = stock_quantity - NEW.quantity
                    WHERE id = NEW.product_id;
                END
            """),
            ("audit_user_updates", """
                CREATE TRIGGER audit_user_updates
                AFTER UPDATE ON users
                FOR EACH ROW
                BEGIN
                    IF OLD.email != NEW.email OR OLD.status != NEW.status OR OLD.full_name != NEW.full_name THEN
                        INSERT INTO audit_log (table_name, record_id, action, old_values, new_values, changed_by)
                        VALUES (
                            'users',
                            NEW.id,
                            'UPDATE',
                            JSON_OBJECT('email', OLD.email, 'status', OLD.status, 'full_name', OLD.full_name),
                            JSON_OBJECT('email', NEW.email, 'status', NEW.status, 'full_name', NEW.full_name),
                            USER()
                        );
                    END IF;
                END
            """),
            ("set_order_total_on_insert", """
                CREATE TRIGGER set_order_total_on_insert
                BEFORE INSERT ON orders
                FOR EACH ROW
                BEGIN
                    IF NEW.total_amount IS NULL OR NEW.total_amount = 0 THEN
                        SET NEW.total_amount = 0;
                    END IF;
                END
            """),
            ("update_order_total_on_item_change", """
                CREATE TRIGGER update_order_total_on_item_change
                AFTER INSERT ON order_items
                FOR EACH ROW
                BEGIN
                    UPDATE orders
                    SET total_amount = (
                        SELECT COALESCE(SUM(subtotal), 0)
                        FROM order_items
                        WHERE order_id = NEW.order_id
                    )
                    WHERE id = NEW.order_id;
                END
            """),
            ("prevent_negative_stock", """
                CREATE TRIGGER prevent_negative_stock
                BEFORE UPDATE ON products
                FOR EACH ROW
                BEGIN
                    IF NEW.stock_quantity < 0 THEN
                        SIGNAL SQLSTATE '45000'
                        SET MESSAGE_TEXT = 'Stock quantity cannot be negative';
                    END IF;
                END
            """)
        ]
        
        for trigger_name, trigger_body in triggers:
            # Drop existing trigger if it exists
            drop_result = await connector.execute_query(
                f"DROP TRIGGER IF EXISTS {trigger_name}",
                db_type="mysql",
                connection_id=connection_id
            )
            # Create trigger
            create_result = await connector.execute_query(
                trigger_body,
                db_type="mysql",
                connection_id=connection_id
            )
            if create_result.get("success"):
                logger.info(f"✅ Created trigger: {trigger_name}")
            else:
                logger.error(f"❌ Failed to create trigger {trigger_name}: {create_result.get('error')}")
        
        # Verify data
        logger.info("\n📊 Verification:")
        result = await connector.execute_query("SELECT COUNT(*) as count FROM users", db_type="mysql", connection_id=connection_id)
        logger.info(f"   Users: {result['result'][0]['count']}")
        
        result = await connector.execute_query("SELECT COUNT(*) as count FROM products", db_type="mysql", connection_id=connection_id)
        logger.info(f"   Products: {result['result'][0]['count']}")
        
        result = await connector.execute_query("SELECT COUNT(*) as count FROM orders", db_type="mysql", connection_id=connection_id)
        logger.info(f"   Orders: {result['result'][0]['count']}")
        
        result = await connector.execute_query("SELECT COUNT(*) as count FROM order_items", db_type="mysql", connection_id=connection_id)
        logger.info(f"   Order Items: {result['result'][0]['count']}")
        
        result = await connector.execute_query("SELECT COUNT(*) as count FROM audit_log", db_type="mysql", connection_id=connection_id)
        logger.info(f"   Audit Log Entries: {result['result'][0]['count']}")
        
        result = await connector.execute_query(
            "SELECT COUNT(*) as count FROM information_schema.routines WHERE routine_schema = DATABASE() AND routine_type = 'FUNCTION'",
            db_type="mysql",
            connection_id=connection_id
        )
        logger.info(f"   Stored Functions: {result['result'][0]['count']}")
        
        result = await connector.execute_query(
            "SELECT COUNT(*) as count FROM information_schema.triggers WHERE trigger_schema = DATABASE()",
            db_type="mysql",
            connection_id=connection_id
        )
        logger.info(f"   Triggers: {result['result'][0]['count']}")
        
        logger.info("\n✅ Database seeding completed successfully!")
        
    except Exception as e:
        logger.error(f"❌ Error: {e}")
        raise
    finally:
        await connector.close()


if __name__ == "__main__":
    asyncio.run(seed_database())
