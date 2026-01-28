"""Syntax Converter - Convert MySQL syntax to PostgreSQL syntax using OpenRouter API."""

import logging
import os
from typing import Optional
from openai import AsyncOpenAI

logger = logging.getLogger(__name__)

# Free OpenRouter models for text-to-text conversion
# Using cypher-alpha as it's free and supports long context
FREE_MODEL = "nvidia/nemotron-3-nano-30b-a3b:free"  # Free model with 1M token context window
# Alternative free models: "meta-llama/llama-3.2-3b-instruct:free", "google/gemini-flash-1.5:free"


class SyntaxConverter:
    """Converts MySQL syntax to PostgreSQL syntax for procedures, functions, triggers, and views using OpenRouter API."""
    
    def __init__(self, api_key: Optional[str] = None, model: Optional[str] = None):
        """Initialize Syntax Converter with OpenRouter API.
        
        Args:
            api_key: OpenRouter API key (defaults to OPENROUTER_API_KEY env var)
            model: Model to use (defaults to FREE_MODEL)
        """
        self.api_key = api_key or os.getenv("OPENROUTER_API_KEY", "")
        self.model = model or FREE_MODEL
        
        if not self.api_key:
            logger.warning(
                "⚠️ OPENROUTER_API_KEY not set. Syntax conversion will fallback to original code. "
                "Set OPENROUTER_API_KEY in environment variables to use AI-powered conversion."
            )
            self.client = None
        else:
            self.client = AsyncOpenAI(
                base_url="https://openrouter.ai/api/v1",
                api_key=self.api_key,
            )
            logger.info(f"✅ SyntaxConverter initialized with model: {self.model}")
    
    async def convert_procedure(self, mysql_proc: str) -> str:
        """Convert MySQL procedure to PostgreSQL function.
        
        Args:
            mysql_proc: MySQL procedure definition
            
        Returns:
            PostgreSQL function definition
        """
        if not self.client:
            logger.warning("OpenRouter client not available, returning original code")
            return mysql_proc
        
        prompt = f"""Convert the following MySQL stored procedure to PostgreSQL function syntax.

Key conversion rules:
1. Change CREATE PROCEDURE to CREATE OR REPLACE FUNCTION
2. Convert MySQL parameter syntax (IN/OUT/INOUT) to PostgreSQL format
3. Convert DECLARE statements: DECLARE var TYPE DEFAULT value → var TYPE := value
4. Convert SET statements: SET var = value → var := value
5. Convert data types (TINYINT→SMALLINT, DATETIME→TIMESTAMP, etc.)
6. Remove DEFINER clauses
7. Remove DELIMITER statements
8. Convert REPEAT loops to LOOP with EXIT WHEN
9. Remove MySQL-specific characteristics (READS SQL DATA, etc.)
10. Add RETURN statement if function doesn't have one
11. Add LANGUAGE plpgsql clause if missing
12. Replace backticks with double quotes
13. Convert MySQL functions: IFNULL→COALESCE, DATE_FORMAT→TO_CHAR, NOW()→CURRENT_TIMESTAMP

MySQL Procedure:
```sql
{mysql_proc}
```

PostgreSQL Function:"""
        
        return await self._call_openrouter(prompt, mysql_proc)
    
    async def convert_function(self, mysql_func: str) -> str:
        """Convert MySQL function to PostgreSQL function.
        
        Args:
            mysql_func: MySQL function definition
            
        Returns:
            PostgreSQL function definition
        """
        if not self.client:
            logger.warning("OpenRouter client not available, returning original code")
            return mysql_func
        
        prompt = f"""Convert the following MySQL function to PostgreSQL function syntax.

Key conversion rules:
1. Change CREATE FUNCTION to CREATE OR REPLACE FUNCTION
2. Remove DEFINER clauses (PostgreSQL doesn't support them)
3. Convert RETURNS clause to PostgreSQL format
4. Convert parameters to PostgreSQL format
5. Convert DECLARE statements: DECLARE var TYPE DEFAULT value → var TYPE := value
6. Convert SET statements: SET var = value → var := value
7. Convert data types (TINYINT→SMALLINT, DATETIME→TIMESTAMP, etc.)
8. Remove DELIMITER statements
9. Remove MySQL-specific characteristics (READS SQL DATA, MODIFIES SQL DATA, etc.)
10. Add LANGUAGE plpgsql clause if missing
11. Replace backticks with double quotes
12. Convert MySQL functions: IFNULL→COALESCE, DATE_FORMAT→TO_CHAR, NOW()→CURRENT_TIMESTAMP

MySQL Function:
```sql
{mysql_func}
```

PostgreSQL Function:"""
        
        return await self._call_openrouter(prompt, mysql_func)
    
    async def convert_trigger(self, mysql_trigger: str) -> str:
        """Convert MySQL trigger to PostgreSQL trigger.
        
        Args:
            mysql_trigger: MySQL trigger definition
            
        Returns:
            PostgreSQL trigger definition
        """
        if not self.client:
            logger.warning("OpenRouter client not available, returning original code")
            return mysql_trigger
        
        prompt = f"""Convert the following MySQL trigger to PostgreSQL trigger syntax.

Key conversion rules:
1. Remove DEFINER clauses (PostgreSQL doesn't support them)
2. Ensure FOR EACH ROW is present
3. Convert SET statements in trigger body: SET NEW.column = value → NEW.column := value
4. Convert data types (TINYINT→SMALLINT, DATETIME→TIMESTAMP, etc.)
5. Replace backticks with double quotes
6. Convert MySQL functions: IFNULL→COALESCE, DATE_FORMAT→TO_CHAR, NOW()→CURRENT_TIMESTAMP
7. OLD and NEW references work the same in both databases

MySQL Trigger:
```sql
{mysql_trigger}
```

PostgreSQL Trigger:"""
        
        return await self._call_openrouter(prompt, mysql_trigger)
    
    async def convert_view(self, mysql_view: str) -> str:
        """Convert MySQL view to PostgreSQL view.
        
        Args:
            mysql_view: MySQL view definition
            
        Returns:
            PostgreSQL view definition
        """
        if not self.client:
            logger.warning("OpenRouter client not available, returning original code")
            return mysql_view
        
        prompt = f"""Convert the following MySQL view to PostgreSQL view syntax.

Key conversion rules:
1. Change CREATE VIEW to CREATE OR REPLACE VIEW
2. Convert data types in SELECT statements (TINYINT→SMALLINT, DATETIME→TIMESTAMP, etc.)
3. Replace backticks with double quotes
4. Convert MySQL-specific functions:
   - IFNULL(expr1, expr2) → COALESCE(expr1, expr2)
   - DATE_FORMAT(date, format) → TO_CHAR(date, format)
   - NOW() → CURRENT_TIMESTAMP
   - CONCAT works the same in both
5. Ensure WITH CHECK OPTION syntax is correct if present

MySQL View:
```sql
{mysql_view}
```

PostgreSQL View:"""
        
        return await self._call_openrouter(prompt, mysql_view)
    
    async def _call_openrouter(self, prompt: str, fallback: str) -> str:
        """Call OpenRouter API for syntax conversion.
        
        Args:
            prompt: The conversion prompt
            fallback: Original code to return on error
            
        Returns:
            Converted PostgreSQL code or fallback on error
        """
        if not self.client:
            return fallback
        
        try:
            response = await self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert database migration specialist. Convert MySQL syntax to PostgreSQL syntax accurately. Return only the converted SQL code without explanations or markdown formatting."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.1,  # Low temperature for consistent, accurate conversions
                max_tokens=8000,  # Allow for long procedures/functions
            )
            
            result = response.choices[0].message.content.strip()
            
            # Clean up the result - remove markdown code blocks if present
            if result.startswith("```sql"):
                result = result[6:]
            elif result.startswith("```"):
                result = result[3:]
            if result.endswith("```"):
                result = result[:-3]
            result = result.strip()
            
            logger.info(f"✅ Successfully converted using {self.model}")
            return result
            
        except Exception as e:
            logger.exception(f"❌ Error calling OpenRouter API: {e}")
            logger.warning(f"Falling back to original code")
            return fallback
