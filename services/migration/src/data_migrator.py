"""Data Migrator - Migrate data in batches from MySQL to PostgreSQL."""

import logging
from datetime import datetime, date
from typing import Any, Dict, List, Optional, Callable

from .database_connectors import MCPDatabaseConnector
from .sub_agents.table_count_agent import TableCountAgent
from .schema_analyzer import SchemaAnalyzer

logger = logging.getLogger(__name__)


class DataMigrator:
    """Migrates data in batches from MySQL to PostgreSQL."""
    
    def __init__(
        self,
        user_id: Optional[str] = None,
        session_id: Optional[str] = None,
        batch_size: int = 1000,
    ):
        """Initialize Data Migrator.
        
        Args:
            user_id: User ID for MCP operations
            session_id: Session ID for WebSocket updates
            batch_size: Number of rows per batch (default: 1000)
        """
        self.user_id = user_id
        self.session_id = session_id
        self.batch_size = batch_size
        self.connector = MCPDatabaseConnector(user_id=user_id, session_id=session_id)
        self.table_count_agent = TableCountAgent(user_id=user_id, session_id=session_id)
        self.schema_analyzer = SchemaAnalyzer(user_id=user_id, session_id=session_id)
        self.progress_callback: Optional[Callable] = None
    
    def set_progress_callback(self, callback: Callable):
        """Set callback function for progress updates.
        
        Args:
            callback: Function that takes (table_name, rows_migrated, total_rows, progress)
        """
        self.progress_callback = callback
    
    async def migrate_table(
        self,
        source_conn_id: str,
        target_conn_id: str,
        table_name: str,
        schema_mapping: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        """Migrate a single table.
        
        Args:
            source_conn_id: Source database connection ID
            target_conn_id: Target database connection ID
            table_name: Name of the table to migrate
            schema_mapping: Optional column type mappings
            
        Returns:
            Migration result dictionary
        """
        result = {
            "success": False,
            "table": table_name,
            "rows_migrated": 0,
            "rows_total": 0,
            "error": None,
        }
        
        try:
            # Get total row count
            count_result = await self.table_count_agent.safe_execute({
                "connection_id": source_conn_id,
                "db_type": "mysql",
                "tables": [table_name],
            })
            
            if not count_result.success or not count_result.data:
                result["error"] = f"Failed to count rows: {count_result.error}"
                return result
            
            total_rows = count_result.data.get(table_name, 0)
            result["rows_total"] = total_rows
            
            if total_rows == 0:
                logger.info(f"Table {table_name} is empty, skipping")
                result["success"] = True
                return result
            
            # Migrate in batches
            rows_migrated = 0
            offset = 0
            
            while offset < total_rows:
                # Extract batch from source
                batch = await self._extract_batch(
                    source_conn_id, "mysql", table_name, offset, self.batch_size
                )
                
                if not batch:
                    logger.warning(f"No more rows to extract from {table_name} at offset {offset}")
                    break
                
                # Transform data if needed
                transformed_batch = self._transform_batch(batch, schema_mapping)
                
                # Insert batch into target
                insert_result = await self._insert_batch(
                    target_conn_id, "postgresql", table_name, transformed_batch
                )
                
                if not insert_result.get("success"):
                    result["error"] = f"Failed to insert batch: {insert_result.get('error')}"
                    # Retry logic could go here
                    break
                
                rows_migrated += len(batch)
                offset += self.batch_size
                
                # Update progress
                progress = rows_migrated / total_rows if total_rows > 0 else 1.0
                if self.progress_callback:
                    self.progress_callback(table_name, rows_migrated, total_rows, progress)
                
                logger.info(
                    f"Migrated {rows_migrated}/{total_rows} rows from {table_name} "
                    f"({progress:.1%})"
                )
            
            result["success"] = True
            result["rows_migrated"] = rows_migrated
            logger.info(f"✅ Completed migration of {table_name}: {rows_migrated} rows")
            
        except Exception as e:
            logger.exception(f"Error migrating table {table_name}: {e}")
            result["error"] = str(e)
        
        return result
    
    async def migrate_all_tables(
        self,
        source_conn_id: str,
        target_conn_id: str,
        tables: List[str],
        schema_mappings: Optional[Dict[str, Dict[str, Any]]] = None,
    ) -> Dict[str, Any]:
        """Migrate multiple tables.
        
        Args:
            source_conn_id: Source database connection ID
            target_conn_id: Target database connection ID
            tables: List of table names to migrate
            schema_mappings: Optional schema mappings per table
            
        Returns:
            Migration results dictionary
        """
        results = {
            "success": True,
            "tables": {},
            "total_rows_migrated": 0,
            "errors": [],
        }
        
        for table_name in tables:
            logger.info(f"Starting migration of table: {table_name}")
            
            table_mapping = schema_mappings.get(table_name) if schema_mappings else None
            result = await self.migrate_table(
                source_conn_id, target_conn_id, table_name, table_mapping
            )
            
            results["tables"][table_name] = result
            results["total_rows_migrated"] += result.get("rows_migrated", 0)
            
            if not result.get("success"):
                results["success"] = False
                results["errors"].append({
                    "table": table_name,
                    "error": result.get("error"),
                })
        
        return results
    
    async def _extract_batch(
        self,
        connection_id: str,
        db_type: str,
        table_name: str,
        offset: int,
        limit: int,
    ) -> List[Dict[str, Any]]:
        """Extract a batch of rows from source table.
        
        Args:
            connection_id: Database connection ID
            db_type: 'mysql' or 'postgresql'
            table_name: Table name
            offset: Offset for pagination
            limit: Number of rows to fetch
            
        Returns:
            List of row dictionaries
        """
        try:
            if db_type == "mysql":
                query = f"SELECT * FROM {table_name} LIMIT {limit} OFFSET {offset}"
            else:  # postgresql
                query = f"SELECT * FROM {table_name} LIMIT {limit} OFFSET {offset}"
            
            query_result = await self.connector.execute_query(
                query=query,
                db_type=db_type,
                connection_id=connection_id,
            )
            
            if not query_result.get("success"):
                logger.error(f"Failed to extract batch: {query_result.get('error')}")
                return []
            
            result = query_result.get("result", [])
            if isinstance(result, list):
                return result
            
            return []
            
        except Exception as e:
            logger.exception(f"Error extracting batch from {table_name}: {e}")
            return []
    
    async def _insert_batch(
        self,
        connection_id: str,
        db_type: str,
        table_name: str,
        rows: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """Insert a batch of rows into target table.
        
        Args:
            connection_id: Database connection ID
            db_type: 'mysql' or 'postgresql'
            table_name: Table name
            rows: List of row dictionaries
            
        Returns:
            Insert result dictionary
        """
        if not rows:
            return {"success": True, "rows_inserted": 0}
        
        try:
            # Get column names from first row
            columns = list(rows[0].keys())
            columns_str = ", ".join(columns)
            
            # Build INSERT query
            if db_type == "postgresql":
                # PostgreSQL uses $1, $2, etc. for parameters
                # For simplicity, we'll use string formatting (in production, use parameterized queries)
                values_list = []
                for row in rows:
                    values = []
                    for col in columns:
                        value = row.get(col)
                        if value is None:
                            values.append("NULL")
                        elif isinstance(value, str):
                            # Escape single quotes
                            escaped = value.replace("'", "''")
                            values.append(f"'{escaped}'")
                        elif isinstance(value, bool):
                            values.append("TRUE" if value else "FALSE")
                        elif isinstance(value, (datetime, date)):
                            # Handle datetime/date objects - quote them properly
                            if isinstance(value, datetime):
                                values.append(f"'{value.strftime('%Y-%m-%d %H:%M:%S')}'")
                            else:
                                values.append(f"'{value.strftime('%Y-%m-%d')}'")
                        else:
                            values.append(str(value))
                    values_list.append(f"({', '.join(values)})")
                
                query = f"""
                    INSERT INTO {table_name} ({columns_str})
                    VALUES {', '.join(values_list)}
                """
            else:
                # MySQL
                values_list = []
                for row in rows:
                    values = []
                    for col in columns:
                        value = row.get(col)
                        if value is None:
                            values.append("NULL")
                        elif isinstance(value, str):
                            escaped = value.replace("'", "''")
                            values.append(f"'{escaped}'")
                        elif isinstance(value, bool):
                            values.append("1" if value else "0")
                        elif isinstance(value, (datetime, date)):
                            # Handle datetime/date objects - quote them properly
                            if isinstance(value, datetime):
                                values.append(f"'{value.strftime('%Y-%m-%d %H:%M:%S')}'")
                            else:
                                values.append(f"'{value.strftime('%Y-%m-%d')}'")
                        else:
                            values.append(str(value))
                    values_list.append(f"({', '.join(values)})")
                
                query = f"""
                    INSERT INTO {table_name} ({columns_str})
                    VALUES {', '.join(values_list)}
                """
            
            query_result = await self.connector.execute_query(
                query=query,
                db_type=db_type,
                connection_id=connection_id,
            )
            
            if query_result.get("success"):
                return {"success": True, "rows_inserted": len(rows)}
            else:
                return {
                    "success": False,
                    "error": query_result.get("error"),
                }
            
        except Exception as e:
            logger.exception(f"Error inserting batch into {table_name}: {e}")
            return {"success": False, "error": str(e)}
    
    def _transform_batch(
        self,
        batch: List[Dict[str, Any]],
        schema_mapping: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Transform batch data according to schema mapping.
        
        Args:
            batch: List of row dictionaries
            schema_mapping: Optional column mappings
            
        Returns:
            Transformed batch
        """
        if not schema_mapping:
            return batch
        
        column_mappings = schema_mapping.get("columns", {})
        if not column_mappings:
            return batch
        
        transformed = []
        for row in batch:
            transformed_row = {}
            for col_name, value in row.items():
                if col_name in column_mappings:
                    mapping = column_mappings[col_name]
                    # Apply transformations if needed
                    # For now, just copy the value
                    transformed_row[col_name] = value
                else:
                    transformed_row[col_name] = value
            transformed.append(transformed_row)
        
        return transformed
    
    async def close(self):
        """Close connections."""
        await self.connector.close()
        await self.table_count_agent.shutdown()
        await self.schema_analyzer.close()
