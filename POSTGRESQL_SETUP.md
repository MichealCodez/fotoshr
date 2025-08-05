# PostgreSQL Setup for FotoShr

## Overview

FotoShr now uses PostgreSQL as its primary database, replacing SQLite for better performance, concurrent access, and AWS RDS compatibility.

## Local Development Setup

### Option 1: Using Docker Compose (Recommended)

The easiest way to run FotoShr with PostgreSQL locally:

```bash
# Copy environment variables
cp .env.example .env

# Start PostgreSQL and FotoShr
docker-compose up --build

# The application will be available at http://localhost:5000
# PostgreSQL will be available at localhost:5432
```

### Option 2: Manual PostgreSQL Installation

1. **Install PostgreSQL** (macOS example):
   ```bash
   # Using Homebrew
   brew install postgresql
   brew services start postgresql
   ```

2. **Create Database and User**:
   ```bash
   # Connect to PostgreSQL
   psql postgres
   
   # Create database and user
   CREATE DATABASE fotoshr;
   CREATE USER fotoshr_user WITH PASSWORD 'fotoshr_password';
   GRANT ALL PRIVILEGES ON DATABASE fotoshr TO fotoshr_user;
   \q
   ```

3. **Set Environment Variables**:
   ```bash
   export DATABASE_URL="postgresql://fotoshr_user:fotoshr_password@localhost:5432/fotoshr"
   ```

4. **Initialize Database**:
   ```bash
   python init_db.py
   ```

5. **Run Application**:
   ```bash
   python app.py
   ```

## Database Schema

### Users Table
```sql
CREATE TABLE users (
    id SERIAL PRIMARY KEY,
    username VARCHAR(80) UNIQUE NOT NULL,
    password_hash VARCHAR(255) NOT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Images Table
```sql
CREATE TABLE images (
    id SERIAL PRIMARY KEY,
    filename VARCHAR(255) NOT NULL,
    original_filename VARCHAR(255) NOT NULL,
    title VARCHAR(200) NOT NULL,
    description TEXT,
    tags TEXT,
    user_id INTEGER NOT NULL REFERENCES users(id),
    s3_key VARCHAR(500),
    storage_type VARCHAR(20) DEFAULT 'local',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

### Indexes
The application creates several indexes for optimal performance:

- **Full-text search**: GIN index on title and description
- **Tags search**: GIN index on tags array
- **User queries**: Composite index on (user_id, created_at)
- **Storage type**: Index for filtering by storage type

## AWS RDS Migration

When ready to deploy to AWS RDS:

1. **Create RDS PostgreSQL Instance**:
   - Engine: PostgreSQL 15+
   - Instance class: db.t3.micro (for testing) or larger
   - Storage: gp2, 20GB minimum
   - Multi-AZ: Recommended for production

2. **Update Environment Variables**:
   ```bash
   # Set RDS connection details
   export RDS_HOSTNAME=your-db-instance.rds.amazonaws.com
   export RDS_DB_NAME=fotoshr
   export RDS_USERNAME=fotoshr_admin
   export RDS_PASSWORD=your-secure-password
   export RDS_PORT=5432
   ```

3. **Database URL Override**:
   The application automatically detects RDS settings and constructs the DATABASE_URL:
   ```
   postgresql://username:password@hostname:port/database
   ```

4. **Initialize RDS Database**:
   ```bash
   # Run from your deployment environment
   python init_db.py
   ```

## Environment Variables

### Local Development
```bash
POSTGRES_DB=fotoshr
POSTGRES_USER=fotoshr_user
POSTGRES_PASSWORD=fotoshr_password
DATABASE_URL=postgresql://fotoshr_user:fotoshr_password@localhost:5432/fotoshr
```

### AWS RDS Production
```bash
RDS_HOSTNAME=your-instance.rds.amazonaws.com
RDS_DB_NAME=fotoshr
RDS_USERNAME=fotoshr_admin
RDS_PASSWORD=your-secure-password
RDS_PORT=5432
# DATABASE_URL will be auto-generated from RDS_* variables
```

## Performance Features

### Full-Text Search
PostgreSQL enables advanced search capabilities:
- Searches across image titles and descriptions
- Supports stemming and ranking
- Much faster than LIKE queries

### Array Operations
Tags are stored as comma-separated strings but indexed as arrays:
- Fast tag filtering using GIN indexes
- Support for complex tag queries

### Connection Pooling
For production, consider using connection pooling:
- **pgbouncer** for connection management
- **SQLAlchemy** built-in pooling (already configured)

## Database Commands

### Useful PostgreSQL Commands
```bash
# Connect to database
psql "postgresql://fotoshr_user:fotoshr_password@localhost:5432/fotoshr"

# List tables
\dt

# Describe table structure
\d images

# Check database size
SELECT pg_size_pretty(pg_database_size('fotoshr'));

# View active connections
SELECT * FROM pg_stat_activity WHERE datname = 'fotoshr';
```

### Backup and Restore
```bash
# Backup
pg_dump "postgresql://user:pass@host:port/fotoshr" > fotoshr_backup.sql

# Restore
psql "postgresql://user:pass@host:port/fotoshr" < fotoshr_backup.sql
```

## Troubleshooting

### Common Issues

1. **Connection Refused**:
   - Check PostgreSQL is running: `brew services list | grep postgresql`
   - Verify connection string format
   - Check firewall settings

2. **Authentication Failed**:
   - Verify username/password in DATABASE_URL
   - Check user permissions: `GRANT ALL PRIVILEGES ON DATABASE fotoshr TO fotoshr_user;`

3. **Permission Denied**:
   - Ensure user has CREATE privileges for initial setup
   - Check database ownership

4. **Import Errors**:
   - Install psycopg2: `pip install psycopg2-binary`
   - For macOS: `brew install postgresql` (for development headers)

### Performance Monitoring

Monitor database performance with:
```sql
-- Slow queries
SELECT query, mean_time, calls 
FROM pg_stat_statements 
ORDER BY mean_time DESC 
LIMIT 10;

-- Index usage
SELECT schemaname, tablename, attname, n_distinct, correlation 
FROM pg_stats 
WHERE tablename = 'images';
```

## Migration from SQLite

If you have existing SQLite data, you can migrate it:

1. **Export from SQLite**:
   ```python
   # Run this script to export data
   import sqlite3
   import json
   
   conn = sqlite3.connect('fotoshr.db')
   # Export users and images to JSON files
   ```

2. **Import to PostgreSQL**:
   ```python
   # Use the database.py functions to import data
   from database import create_user, create_image
   ```

The application will automatically work with both databases, so you can test the migration gradually.