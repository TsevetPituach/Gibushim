from __future__ import annotations

import logging
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

try:
    import psycopg2
    from psycopg2.extensions import ISOLATION_LEVEL_AUTOCOMMIT
except ImportError:
    psycopg2 = None


@dataclass(frozen=True)
class DatabaseConfig:
    host: str
    port: int
    database: str
    user: str
    password: str = ""


def execute_sql_file(
    sql_file: Path,
    db_config: DatabaseConfig,
    logger: logging.Logger,
) -> bool:
    """Execute SQL file against PostgreSQL database.
    
    Returns True if successful, False otherwise.
    """
    if psycopg2 is None:
        logger.error("psycopg2 is required for database operations. Install with: pip install psycopg2-binary")
        return False
    
    try:
        # Read SQL file
        with sql_file.open("r", encoding="utf-8") as f:
            sql_content = f.read()
        
        if not sql_content.strip():
            logger.warning("SQL file is empty: %s", sql_file)
            return False
        
        # Connect to database
        logger.info("Connecting to PostgreSQL database: %s@%s:%d/%s", 
                   db_config.user, db_config.host, db_config.port, db_config.database)
        
        conn = psycopg2.connect(
            host=db_config.host,
            port=db_config.port,
            database=db_config.database,
            user=db_config.user,
            password=db_config.password
        )
        
        # Set autocommit mode
        conn.set_isolation_level(ISOLATION_LEVEL_AUTOCOMMIT)
        
        with conn.cursor() as cursor:
            # Execute the SQL
            logger.info("Executing SQL from file: %s", sql_file)
            cursor.execute(sql_content)
            
            # Get execution result
            if cursor.description:
                row_count = cursor.rowcount
                logger.info("SQL executed successfully. Rows affected: %d", row_count)
            else:
                logger.info("SQL executed successfully")
        
        conn.close()
        logger.info("Database connection closed")
        return True
        
    except psycopg2.Error as e:
        logger.error("Database error: %s", e)
        return False
    except Exception as e:
        logger.error("Unexpected error executing SQL: %s", e)
        return False


def test_connection(db_config: DatabaseConfig, logger: logging.Logger) -> bool:
    """Test database connection.
    
    Returns True if connection successful, False otherwise.
    """
    if psycopg2 is None:
        logger.error("psycopg2 is required for database operations. Install with: pip install psycopg2-binary")
        return False
    
    try:
        logger.info("Testing database connection...")
        conn = psycopg2.connect(
            host=db_config.host,
            port=db_config.port,
            database=db_config.database,
            user=db_config.user,
            password=db_config.password
        )
        
        with conn.cursor() as cursor:
            cursor.execute("SELECT version();")
            version = cursor.fetchone()[0]
            logger.info("Database connection successful. PostgreSQL version: %s", version)
        
        conn.close()
        return True
        
    except psycopg2.Error as e:
        logger.error("Database connection failed: %s", e)
        return False
    except Exception as e:
        logger.error("Unexpected error testing connection: %s", e)
        return False
