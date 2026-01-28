"""Schema Analyzer - Extract and analyze database schemas from MySQL and PostgreSQL."""

import logging
from typing import Any, Dict, List, Optional

from .database_connectors import MCPDatabaseConnector
from .sub_agents.schema_analysis_agent import SchemaAnalysisAgent

logger = logging.getLogger(__name__)


class SchemaAnalyzer:
    """Analyzes database schemas and generates migration mappings."""
    
    # MySQL to PostgreSQL data type mappings
    TYPE_MAPPINGS = {
        "INT": "INTEGER",
        "INTEGER": "INTEGER",
        "BIGINT": "BIGINT",
        "SMALLINT": "SMALLINT",
        "TINYINT": "SMALLINT",
        "VARCHAR": "VARCHAR",
        "CHAR": "CHAR",
        "TEXT": "TEXT",
        "LONGTEXT": "TEXT",
        "MEDIUMTEXT": "TEXT",
        "DATETIME": "TIMESTAMP",
        "DATE": "DATE",
        "TIME": "TIME",
        "TIMESTAMP": "TIMESTAMP",
        "DECIMAL": "DECIMAL",
        "NUMERIC": "NUMERIC",
        "FLOAT": "REAL",
        "DOUBLE": "DOUBLE PRECISION",
        "BOOLEAN": "BOOLEAN",
        "BOOL": "BOOLEAN",
        "BLOB": "BYTEA",
        "LONGBLOB": "BYTEA",
        "JSON": "JSONB",
    }
    
    def __init__(self, user_id: Optional[str] = None, session_id: Optional[str] = None):
        """Initialize Schema Analyzer.
        
        Args:
            user_id: User ID for MCP operations
            session_id: Session ID for WebSocket updates
        """
        self.user_id = user_id
        self.session_id = session_id
        self.connector = MCPDatabaseConnector(user_id=user_id, session_id=session_id)
        self.schema_agent = SchemaAnalysisAgent(user_id=user_id, session_id=session_id)
        self._schema_cache: Dict[str, Dict[str, Any]] = {}
    
    async def analyze_mysql_schema(
        self,
        connection_id: str,
        database: str,
    ) -> Dict[str, Any]:
        """Extract MySQL schema.
        
        Args:
            connection_id: MySQL connection ID
            database: Database name
            
        Returns:
            Schema dictionary with tables, columns, indexes, constraints
        """
        cache_key = f"mysql:{connection_id}:{database}"
        if cache_key in self._schema_cache:
            logger.info(f"Using cached schema for {database}")
            return self._schema_cache[cache_key]
        
        try:
            # Use schema analysis agent
            result = await self.schema_agent.safe_execute({
                "connection_id": connection_id,
                "db_type": "mysql",
                "database": database,
            })
            
            if not result.success:
                logger.error(f"Failed to analyze MySQL schema: {result.error}")
                return {"tables": [], "database": database, "db_type": "mysql"}
            
            schema = result.data.get("schema", {})
            
            # Ensure schema has expected structure
            if not isinstance(schema, dict):
                schema = {"tables": [], "database": database, "db_type": "mysql"}
            
            # Cache the result
            self._schema_cache[cache_key] = schema
            
            logger.info(f"✅ Analyzed MySQL schema: {len(schema.get('tables', []))} tables")
            return schema
            
        except Exception as e:
            logger.exception(f"Error analyzing MySQL schema: {e}")
            return {"tables": [], "database": database, "db_type": "mysql"}
    
    async def analyze_postgresql_schema(
        self,
        connection_id: str,
        database: str,
    ) -> Dict[str, Any]:
        """Extract PostgreSQL schema.
        
        Args:
            connection_id: PostgreSQL connection ID
            database: Database name
            
        Returns:
            Schema dictionary with tables, columns, indexes, constraints
        """
        cache_key = f"postgresql:{connection_id}:{database}"
        if cache_key in self._schema_cache:
            logger.info(f"Using cached schema for {database}")
            return self._schema_cache[cache_key]
        
        try:
            # Use schema analysis agent
            result = await self.schema_agent.safe_execute({
                "connection_id": connection_id,
                "db_type": "postgresql",
                "database": database,
            })
            
            if not result.success:
                logger.error(f"Failed to analyze PostgreSQL schema: {result.error}")
                return {"tables": [], "database": database, "db_type": "postgresql"}
            
            schema = result.data.get("schema", {})
            
            # Ensure schema has expected structure
            if not isinstance(schema, dict):
                schema = {"tables": [], "database": database, "db_type": "postgresql"}
            
            # Cache the result
            self._schema_cache[cache_key] = schema
            
            logger.info(f"✅ Analyzed PostgreSQL schema: {len(schema.get('tables', []))} tables")
            return schema
            
        except Exception as e:
            logger.exception(f"Error analyzing PostgreSQL schema: {e}")
            return {"tables": [], "database": database, "db_type": "postgresql"}
    
    def compare_schemas(
        self,
        source_schema: Dict[str, Any],
        target_schema: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Compare source and target schemas.
        
        Args:
            source_schema: Source database schema (MySQL)
            target_schema: Target database schema (PostgreSQL)
            
        Returns:
            Comparison dictionary with differences and mappings
        """
        source_tables = {t["name"]: t for t in source_schema.get("tables", [])}
        target_tables = {t["name"]: t for t in target_schema.get("tables", [])}
        
        comparison = {
            "source_tables": list(source_tables.keys()),
            "target_tables": list(target_tables.keys()),
            "missing_tables": [],
            "extra_tables": [],
            "table_differences": {},
            "warnings": [],
        }
        
        # Find missing tables
        for table_name in source_tables:
            if table_name not in target_tables:
                comparison["missing_tables"].append(table_name)
        
        # Find extra tables in target
        for table_name in target_tables:
            if table_name not in source_tables:
                comparison["extra_tables"].append(table_name)
        
        # Compare table structures
        for table_name in source_tables:
            if table_name in target_tables:
                diff = self._compare_table_structure(
                    source_tables[table_name],
                    target_tables[table_name],
                )
                if diff:
                    comparison["table_differences"][table_name] = diff
        
        return comparison
    
    def _compare_table_structure(
        self,
        source_table: Dict[str, Any],
        target_table: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Compare structure of two tables.
        
        Args:
            source_table: Source table schema
            target_table: Target table schema
            
        Returns:
            Dictionary with differences
        """
        differences = {
            "missing_columns": [],
            "extra_columns": [],
            "column_differences": [],
        }
        
        source_columns = {c["name"]: c for c in source_table.get("columns", [])}
        target_columns = {c["name"]: c for c in target_table.get("columns", [])}
        
        # Find missing columns
        for col_name in source_columns:
            if col_name not in target_columns:
                differences["missing_columns"].append(col_name)
        
        # Find extra columns
        for col_name in target_columns:
            if col_name not in source_columns:
                differences["extra_columns"].append(col_name)
        
        # Compare column types
        for col_name in source_columns:
            if col_name in target_columns:
                source_col = source_columns[col_name]
                target_col = target_columns[col_name]
                
                source_type = source_col.get("type", "").upper()
                target_type = target_col.get("type", "").upper()
                
                mapped_type = self.map_mysql_to_postgresql_type(source_type)
                
                if mapped_type != target_type:
                    differences["column_differences"].append({
                        "column": col_name,
                        "source_type": source_type,
                        "target_type": target_type,
                        "expected_type": mapped_type,
                    })
        
        return differences
    
    def generate_schema_mapping(
        self,
        source_schema: Dict[str, Any],
        target_schema: Dict[str, Any],
    ) -> Dict[str, Dict[str, Any]]:
        """Generate schema mapping for migration.
        
        Args:
            source_schema: Source database schema (MySQL)
            target_schema: Target database schema (PostgreSQL)
            
        Returns:
            Dictionary mapping table names to their migration mappings
        """
        mappings = {}
        source_tables = {t["name"]: t for t in source_schema.get("tables", [])}
        
        for table_name, table_schema in source_tables.items():
            column_mappings = {}
            
            for column in table_schema.get("columns", []):
                col_name = column.get("name", "")
                mysql_type = column.get("type", "").upper()
                postgresql_type = self.map_mysql_to_postgresql_type(mysql_type)
                
                column_mappings[col_name] = {
                    "source_type": mysql_type,
                    "target_type": postgresql_type,
                    "nullable": column.get("nullable", True),
                    "default": column.get("default"),
                    "extra": column.get("extra", ""),
                }
            
            mappings[table_name] = {
                "columns": column_mappings,
                "needs_creation": table_name not in {
                    t["name"] for t in target_schema.get("tables", [])
                },
            }
        
        return mappings
    
    @classmethod
    def map_mysql_to_postgresql_type(cls, mysql_type: str) -> str:
        """Map MySQL data type to PostgreSQL equivalent.
        
        Args:
            mysql_type: MySQL data type (e.g., "INT", "VARCHAR(255)")
            
        Returns:
            PostgreSQL data type
        """
        # Handle types with parameters (e.g., VARCHAR(255))
        base_type = mysql_type.split("(")[0].strip().upper()
        
        # Check for AUTO_INCREMENT
        if "AUTO_INCREMENT" in mysql_type.upper():
            # Map to SERIAL or IDENTITY
            if base_type in ["INT", "INTEGER"]:
                return "SERIAL"
            elif base_type == "BIGINT":
                return "BIGSERIAL"
            else:
                return cls.TYPE_MAPPINGS.get(base_type, "INTEGER")
        
        # Check for ENUM
        if base_type == "ENUM":
            # Convert ENUM to VARCHAR with CHECK constraint
            return "VARCHAR(255)"
        
        # Map base type
        return cls.TYPE_MAPPINGS.get(base_type, "TEXT")
    
    async def close(self):
        """Close connections."""
        await self.connector.close()
        await self.schema_agent.shutdown()
