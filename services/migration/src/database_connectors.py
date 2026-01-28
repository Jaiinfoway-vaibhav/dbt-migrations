"""MCP-based database connectors for MySQL and PostgreSQL."""

import logging
from typing import Any, Dict, Optional
from uuid import uuid4

from services.agents.src.utils.mcp_gateway_client import MCPGatewayClient

logger = logging.getLogger(__name__)

# Try to import MySQL connector
_mysql_module = None
_mysql_is_connector = False
_mysql_dict_cursor = None
MYSQL_AVAILABLE = False

try:
    import mysql.connector
    _mysql_module = mysql.connector
    from mysql.connector import Error as MySQLError
    MYSQL_AVAILABLE = True
    _mysql_is_connector = True
    _mysql_dict_cursor = None  # mysql-connector-python uses dictionary=True arg
except ImportError:
    try:
        import pymysql
        import pymysql.cursors
        _mysql_module = pymysql
        MySQLError = Exception
        MYSQL_AVAILABLE = True
        _mysql_is_connector = False
        _mysql_dict_cursor = pymysql.cursors.DictCursor  # pymysql uses cursor class
    except ImportError:
        MYSQL_AVAILABLE = False
        logger.warning("MySQL connector not available. Install mysql-connector-python or pymysql")

# Try to import PostgreSQL connector
try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    POSTGRESQL_AVAILABLE = True
except ImportError:
    POSTGRESQL_AVAILABLE = False
    logger.warning("PostgreSQL connector (psycopg2) not available")

# In-memory connection storage (for POC)
_mysql_connections: Dict[str, Any] = {}
_postgresql_connections: Dict[str, Any] = {}


class MCPDatabaseConnector:
    """Database connector using MCP Gateway for PostgreSQL and direct connections for MySQL (POC)."""
    
    def __init__(self, user_id: Optional[str] = None, session_id: Optional[str] = None):
        """Initialize MCP database connector.
        
        Args:
            user_id: User ID for MCP operations
            session_id: Session ID for WebSocket updates
        """
        self.user_id = user_id
        self.session_id = session_id
        self.mcp_client = MCPGatewayClient(user_id=user_id, session_id=session_id)
        self._mysql_conn = None
    
    async def connect_mysql(
        self,
        host: str,
        port: int,
        database: str,
        user: str,
        password: str,
        **kwargs
    ) -> Dict[str, Any]:
        """Connect to MySQL database using direct connection (POC - mysql-mcp not yet available).
        
        Args:
            host: MySQL host
            port: MySQL port
            database: Database name
            user: Username
            password: Password
            **kwargs: Additional connection parameters
            
        Returns:
            Connection result dict
        """
        try:
            if not MYSQL_AVAILABLE:
                return {
                    "success": False,
                    "error": "MySQL connector not available. Install mysql-connector-python or pymysql"
                }
            
            # Use direct MySQL connection for POC
            # TODO: Replace with mysql-mcp server when available
            connection_config = {
                "host": host,
                "port": port,
                "database": database,
                "user": user,
                "password": password,
                **kwargs
            }
            
            # Test connection
            if _mysql_is_connector:
                # mysql-connector-python
                # Add buffered=True to connection config to avoid unread result issues
                connection_config['buffered'] = True
                conn = _mysql_module.connect(**connection_config)
            else:
                # pymysql
                conn = _mysql_module.connect(**connection_config)
            
            # Test query
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            cursor.close()
            
            # Store connection with ID
            connection_id = str(uuid4())
            _mysql_connections[connection_id] = {
                "connection": conn,
                "host": host,
                "port": port,
                "database": database,
                "user": user,
            }
            
            logger.info(f"✅ Connected to MySQL database: {database} (connection_id: {connection_id})")
            return {"success": True, "connection_id": connection_id}
                
        except Exception as e:
            logger.exception(f"Error connecting to MySQL: {e}")
            return {"success": False, "error": str(e)}
    
    async def connect_postgresql(
        self,
        host: str,
        port: int,
        database: str,
        user: str,
        password: str,
        **kwargs
    ) -> Dict[str, Any]:
        """Connect to PostgreSQL database using direct connection (POC - database-mcp doesn't support dynamic connections).
        
        Args:
            host: PostgreSQL host
            port: PostgreSQL port
            database: Database name
            user: Username
            password: Password
            **kwargs: Additional connection parameters
            
        Returns:
            Connection result dict
        """
        try:
            if not POSTGRESQL_AVAILABLE:
                return {
                    "success": False,
                    "error": "PostgreSQL connector (psycopg2) not available"
                }
            
            # Use direct PostgreSQL connection for POC
            # TODO: Replace with postgresql-mcp server when available with dynamic connection support
            connection_config = {
                "host": host,
                "port": port,
                "database": database,
                "user": user,
                "password": password,
                **kwargs
            }
            
            # Test connection
            conn = psycopg2.connect(**connection_config)
            
            # Test query
            cursor = conn.cursor()
            cursor.execute("SELECT 1")
            cursor.fetchone()
            cursor.close()
            
            # Store connection with ID
            connection_id = str(uuid4())
            _postgresql_connections[connection_id] = {
                "connection": conn,
                "host": host,
                "port": port,
                "database": database,
                "user": user,
            }
            
            logger.info(f"✅ Connected to PostgreSQL database: {database} (connection_id: {connection_id})")
            return {"success": True, "connection_id": connection_id}
                
        except Exception as e:
            logger.exception(f"Error connecting to PostgreSQL: {e}")
            return {"success": False, "error": str(e)}
    
    async def execute_query(
        self,
        query: str,
        db_type: str,
        connection_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Execute a query via MCP (PostgreSQL) or direct connection (MySQL).
        
        Args:
            query: SQL query to execute
            db_type: Database type ('mysql' or 'postgresql')
            connection_id: Optional connection ID
            
        Returns:
            Query result dict
        """
        try:
            if db_type == "mysql":
                # Use direct MySQL connection for POC
                if connection_id and connection_id in _mysql_connections:
                    conn = _mysql_connections[connection_id]["connection"]
                    
                    # Consume any unread results from previous queries
                    # This is critical to avoid "Unread result found" errors
                    try:
                        # Check if there are unread results
                        if hasattr(conn, '_unread_result') and conn._unread_result:
                            # Create a temporary cursor to consume unread results
                            temp_cursor = conn.cursor(buffered=True)
                            try:
                                # Fetch all remaining results
                                temp_cursor.fetchall()
                                # Check for multiple resultsets
                                while temp_cursor.nextset():
                                    temp_cursor.fetchall()
                            except:
                                pass
                            finally:
                                temp_cursor.close()
                    except Exception as consume_error:
                        # If we can't consume, try to reset connection state
                        logger.debug(f"Could not consume unread results: {consume_error}")
                        try:
                            # Try to reset the connection
                            if hasattr(conn, 'reset_session'):
                                conn.reset_session()
                        except:
                            pass
                    
                    # Use buffered cursor to avoid unread result issues
                    if _mysql_is_connector:
                        # mysql-connector-python uses dictionary=True argument
                        cursor = conn.cursor(dictionary=True, buffered=True)
                    else:
                        # pymysql uses cursor class
                        cursor = conn.cursor(_mysql_dict_cursor)
                    
                    try:
                        cursor.execute(query)
                        
                        # Handle SELECT/SHOW/DESCRIBE/EXPLAIN queries
                        query_upper = query.strip().upper()
                        if any(query_upper.startswith(cmd) for cmd in ["SELECT", "SHOW", "DESCRIBE", "EXPLAIN"]):
                            results = cursor.fetchall()
                            # Consume any remaining resultsets
                            try:
                                while cursor.nextset():
                                    cursor.fetchall()
                            except:
                                pass
                            return {"success": True, "result": results}
                        else:
                            rows_affected = cursor.rowcount
                            conn.commit()
                            return {"success": True, "result": {"rows_affected": rows_affected}}
                    finally:
                        # Always close cursor to free resources
                        cursor.close()
                else:
                    return {"success": False, "error": f"MySQL connection not found: {connection_id}"}
            else:
                # Use direct PostgreSQL connection for POC
                if connection_id and connection_id in _postgresql_connections:
                    conn = _postgresql_connections[connection_id]["connection"]
                    cursor = conn.cursor(cursor_factory=RealDictCursor)
                    
                    try:
                        cursor.execute(query)
                        
                        # Handle SELECT vs other queries
                        query_upper = query.strip().upper()
                        if any(query_upper.startswith(cmd) for cmd in ["SELECT", "SHOW", "DESCRIBE", "EXPLAIN"]):
                            results = cursor.fetchall()
                            cursor.close()
                            # Convert RealDictRow to dict
                            return {"success": True, "result": [dict(row) for row in results]}
                        else:
                            rows_affected = cursor.rowcount
                            cursor.close()
                            conn.commit()
                            return {"success": True, "result": {"rows_affected": rows_affected}}
                    except Exception as e:
                        # Rollback on error to allow subsequent queries
                        try:
                            conn.rollback()
                        except:
                            pass
                        cursor.close()
                        # Return error instead of raising
                        return {"success": False, "error": str(e)}
                else:
                    return {"success": False, "error": f"PostgreSQL connection not found: {connection_id}"}
                
        except Exception as e:
            logger.exception(f"Error executing query: {e}")
            return {"success": False, "error": str(e)}
    
    async def get_schema(
        self,
        db_type: str,
        database: str,
        connection_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Get database schema via direct query (both MySQL and PostgreSQL for POC).
        
        Args:
            db_type: Database type ('mysql' or 'postgresql')
            database: Database name
            connection_id: Optional connection ID
            
        Returns:
            Schema information dict
        """
        try:
            if db_type == "mysql":
                # Use direct MySQL query for schema extraction
                if connection_id and connection_id in _mysql_connections:
                    conn = _mysql_connections[connection_id]["connection"]
                    if _mysql_is_connector:
                        cursor = conn.cursor(dictionary=True)
                    else:
                        cursor = conn.cursor(_mysql_dict_cursor)
                    
                    # Get tables
                    cursor.execute("""
                        SELECT TABLE_NAME, TABLE_TYPE
                        FROM information_schema.TABLES
                        WHERE TABLE_SCHEMA = %s
                        ORDER BY TABLE_NAME
                    """, (database,))
                    tables = cursor.fetchall()
                    
                    schema = {
                        "database": database,
                        "tables": []
                    }
                    
                    for table in tables:
                        table_name = table["TABLE_NAME"]
                        # Get columns
                        cursor.execute("""
                            SELECT COLUMN_NAME, DATA_TYPE, IS_NULLABLE, COLUMN_DEFAULT,
                                   COLUMN_KEY, EXTRA, CHARACTER_MAXIMUM_LENGTH
                            FROM information_schema.COLUMNS
                            WHERE TABLE_SCHEMA = %s AND TABLE_NAME = %s
                            ORDER BY ORDINAL_POSITION
                        """, (database, table_name))
                        columns = cursor.fetchall()
                        
                        schema["tables"].append({
                            "name": table_name,
                            "type": table["TABLE_TYPE"],
                            "columns": columns
                        })
                    
                    cursor.close()
                    return {"success": True, "schema": schema}
                else:
                    return {"success": False, "error": f"MySQL connection not found: {connection_id}"}
            else:
                # Use direct PostgreSQL query for schema extraction
                if connection_id and connection_id in _postgresql_connections:
                    conn = _postgresql_connections[connection_id]["connection"]
                    cursor = conn.cursor(cursor_factory=RealDictCursor)
                    
                    # Get tables
                    cursor.execute("""
                        SELECT table_name, table_type
                        FROM information_schema.tables
                        WHERE table_schema = %s
                        ORDER BY table_name
                    """, (database,))
                    tables = cursor.fetchall()
                    
                    schema = {
                        "database": database,
                        "tables": []
                    }
                    
                    for table in tables:
                        table_name = table["table_name"]
                        # Get columns
                        cursor.execute("""
                            SELECT column_name, data_type, is_nullable, column_default,
                                   character_maximum_length, numeric_precision, numeric_scale
                            FROM information_schema.columns
                            WHERE table_schema = %s AND table_name = %s
                            ORDER BY ordinal_position
                        """, (database, table_name))
                        columns = cursor.fetchall()
                        
                        schema["tables"].append({
                            "name": table_name,
                            "type": table["table_type"],
                            "columns": [dict(col) for col in columns]
                        })
                    
                    cursor.close()
                    return {"success": True, "schema": schema}
                else:
                    return {"success": False, "error": f"PostgreSQL connection not found: {connection_id}"}
                
        except Exception as e:
            logger.exception(f"Error getting schema: {e}")
            return {"success": False, "error": str(e)}
    
    async def close(self):
        """Close MCP client and database connections."""
        await self.mcp_client.close()
        
        # Close MySQL connections
        for conn_id, conn_info in list(_mysql_connections.items()):
            try:
                conn_info["connection"].close()
                del _mysql_connections[conn_id]
            except Exception as e:
                logger.warning(f"Error closing MySQL connection {conn_id}: {e}")
        
        # Close PostgreSQL connections
        for conn_id, conn_info in list(_postgresql_connections.items()):
            try:
                conn_info["connection"].close()
                del _postgresql_connections[conn_id]
            except Exception as e:
                logger.warning(f"Error closing PostgreSQL connection {conn_id}: {e}")