#!/usr/bin/env python3
"""
Database initialization script for FotoShr application.
This script creates the PostgreSQL database tables and indexes.
"""

import os
import sys
import logging
from sqlalchemy import create_engine, text
from sqlalchemy.exc import SQLAlchemyError

# Add the application directory to the path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from config import config
from database import User, Image, db

# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)

def create_database_if_not_exists(database_url, database_name):
    """Create the database if it doesn't exist"""
    try:
        # Connect to PostgreSQL server (without specifying database)
        base_url = database_url.rsplit('/', 1)[0]
        engine = create_engine(f"{base_url}/postgres", isolation_level='AUTOCOMMIT')
        
        with engine.connect() as conn:
            # Check if database exists
            result = conn.execute(text(
                "SELECT 1 FROM pg_database WHERE datname = :dbname"
            ), {"dbname": database_name})
            
            if not result.fetchone():
                logger.info(f"Creating database: {database_name}")
                conn.execute(text(f'CREATE DATABASE "{database_name}"'))
                logger.info(f"Database {database_name} created successfully")
            else:
                logger.info(f"Database {database_name} already exists")
                
    except SQLAlchemyError as e:
        logger.error(f"Error creating database: {e}")
        raise

def initialize_database():
    """Initialize the database with tables and indexes"""
    # Get configuration
    config_name = os.environ.get('FLASK_ENV', 'development')
    app_config = config.get(config_name, config['default'])
    
    database_url = app_config.get_database_url()
    logger.info(f"Using database URL: {database_url}")
    
    # Extract database name for creation
    database_name = database_url.split('/')[-1].split('?')[0]
    
    try:
        # Create database if it doesn't exist (PostgreSQL only)
        if 'postgresql' in database_url:
            create_database_if_not_exists(database_url, database_name)
        
        # Create engine and connect
        engine = create_engine(database_url)
        
        # Create all tables
        logger.info("Creating database tables...")
        User.metadata.create_all(engine)
        Image.metadata.create_all(engine)
        logger.info("Database tables created successfully")
        
        # Create additional indexes for better performance
        with engine.connect() as conn:
            logger.info("Creating additional indexes...")
            
            # Full-text search index for title and description
            try:
                conn.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_images_fulltext 
                    ON images USING gin(to_tsvector('english', title || ' ' || COALESCE(description, '')))
                """))
                conn.commit()
                logger.info("Full-text search index created")
            except SQLAlchemyError as e:
                logger.warning(f"Could not create full-text search index: {e}")
            
            # GIN index for tags (array operations)
            try:
                conn.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_images_tags_gin 
                    ON images USING gin(string_to_array(tags, ','))
                """))
                conn.commit()
                logger.info("Tags GIN index created")
            except SQLAlchemyError as e:
                logger.warning(f"Could not create tags GIN index: {e}")
            
            # Regular indexes for common queries
            try:
                conn.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_images_user_created 
                    ON images (user_id, created_at DESC)
                """))
                conn.execute(text("""
                    CREATE INDEX IF NOT EXISTS idx_images_storage_type 
                    ON images (storage_type)
                """))
                conn.commit()
                logger.info("Additional indexes created")
            except SQLAlchemyError as e:
                logger.warning(f"Could not create additional indexes: {e}")
        
        logger.info("Database initialization completed successfully!")
        
    except SQLAlchemyError as e:
        logger.error(f"Database initialization failed: {e}")
        sys.exit(1)
    except Exception as e:
        logger.error(f"Unexpected error during database initialization: {e}")
        sys.exit(1)

def main():
    """Main function"""
    logger.info("Starting database initialization...")
    initialize_database()

if __name__ == '__main__':
    main()