import os
from pathlib import Path

class Config:
    """Base configuration class with environment variable support"""
    
    # Flask Configuration
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    FLASK_ENV = os.environ.get('FLASK_ENV', 'development')
    
    # Database Configuration
    DATABASE_URL = os.environ.get('DATABASE_URL', 'fotoshr.db')
    
    # Upload Configuration
    UPLOAD_FOLDER = os.environ.get('UPLOAD_FOLDER', 'static/uploads')
    MAX_CONTENT_LENGTH = int(os.environ.get('MAX_CONTENT_LENGTH', 16 * 1024 * 1024))  # 16MB default
    ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}
    
    # Server Configuration
    HOST = os.environ.get('HOST', '127.0.0.1')
    PORT = int(os.environ.get('PORT', 5000))
    DEBUG = os.environ.get('DEBUG', 'False').lower() in ['true', '1', 'yes']
    
    # AWS Configuration (for future requirements)
    AWS_REGION = os.environ.get('AWS_REGION', 'us-east-1')
    AWS_ACCESS_KEY_ID = os.environ.get('AWS_ACCESS_KEY_ID')
    AWS_SECRET_ACCESS_KEY = os.environ.get('AWS_SECRET_ACCESS_KEY')
    
    # S3 Configuration
    S3_BUCKET = os.environ.get('S3_BUCKET')
    S3_KEY_PREFIX = os.environ.get('S3_KEY_PREFIX', 'uploads/')
    
    # RDS Configuration
    RDS_HOSTNAME = os.environ.get('RDS_HOSTNAME')
    RDS_PORT = os.environ.get('RDS_PORT', '5432')
    RDS_DB_NAME = os.environ.get('RDS_DB_NAME')
    RDS_USERNAME = os.environ.get('RDS_USERNAME')
    RDS_PASSWORD = os.environ.get('RDS_PASSWORD')
    
    @classmethod
    def init_app(cls, app):
        """Initialize app with configuration"""
        # Ensure upload directory exists
        upload_path = Path(cls.UPLOAD_FOLDER)
        upload_path.mkdir(parents=True, exist_ok=True)
        
        # Set Flask config
        app.config['SECRET_KEY'] = cls.SECRET_KEY
        app.config['UPLOAD_FOLDER'] = cls.UPLOAD_FOLDER
        app.config['MAX_CONTENT_LENGTH'] = cls.MAX_CONTENT_LENGTH
        
    @classmethod
    def validate_required_vars(cls):
        """Validate that required environment variables are set"""
        required_vars = []
        
        if cls.FLASK_ENV == 'production':
            if cls.SECRET_KEY == 'dev-secret-key-change-in-production':
                required_vars.append('SECRET_KEY')
            
            # If S3 is configured, validate S3 settings
            if cls.S3_BUCKET:
                if not cls.AWS_REGION:
                    required_vars.append('AWS_REGION')
        
        if required_vars:
            raise ValueError(f"Missing required environment variables: {', '.join(required_vars)}")
    
    @classmethod
    def get_database_url(cls):
        """Get database connection URL based on environment"""
        if cls.RDS_HOSTNAME and cls.RDS_DB_NAME and cls.RDS_USERNAME and cls.RDS_PASSWORD:
            # Use RDS PostgreSQL
            return f"postgresql://{cls.RDS_USERNAME}:{cls.RDS_PASSWORD}@{cls.RDS_HOSTNAME}:{cls.RDS_PORT}/{cls.RDS_DB_NAME}"
        else:
            # Use SQLite
            return cls.DATABASE_URL

class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True
    FLASK_ENV = 'development'

class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False
    FLASK_ENV = 'production'
    
    @classmethod
    def validate_required_vars(cls):
        """Additional validation for production"""
        super().validate_required_vars()
        
        # In production, we might want to enforce certain configurations
        if not cls.SECRET_KEY or cls.SECRET_KEY == 'dev-secret-key-change-in-production':
            raise ValueError("SECRET_KEY must be set for production")

config = {
    'development': DevelopmentConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}