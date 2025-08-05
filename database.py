from flask_sqlalchemy import SQLAlchemy
from sqlalchemy import text
from datetime import datetime
import logging

logger = logging.getLogger(__name__)

db = SQLAlchemy()

class User(db.Model):
    """User model for authentication"""
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False, index=True)
    password_hash = db.Column(db.String(255), nullable=False)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    # Relationship with images
    images = db.relationship('Image', backref='user', lazy=True, cascade='all, delete-orphan')
    
    def __repr__(self):
        return f'<User {self.username}>'

class Image(db.Model):
    """Image model for storing image metadata"""
    __tablename__ = 'images'
    
    id = db.Column(db.Integer, primary_key=True)
    filename = db.Column(db.String(255), nullable=False)
    original_filename = db.Column(db.String(255), nullable=False)
    title = db.Column(db.String(200), nullable=False, index=True)
    description = db.Column(db.Text)
    tags = db.Column(db.Text)  # Comma-separated tags
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=False, index=True)
    s3_key = db.Column(db.String(500))  # S3 object key
    storage_type = db.Column(db.String(20), default='local')  # 'local' or 's3'
    created_at = db.Column(db.DateTime, default=datetime.utcnow, index=True)
    
    def __repr__(self):
        return f'<Image {self.title}>'
    
    def to_dict(self):
        """Convert image to dictionary"""
        return {
            'id': self.id,
            'filename': self.filename,
            'original_filename': self.original_filename,
            'title': self.title,
            'description': self.description,
            'tags': self.tags,
            'user_id': self.user_id,
            's3_key': self.s3_key,
            'storage_type': self.storage_type,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'username': self.user.username if self.user else None
        }

def init_db(app):
    """Initialize database with Flask app"""
    db.init_app(app)
    return db

def create_tables(app):
    """Create all database tables"""
    with app.app_context():
        try:
            # Create all tables
            db.create_all()
            logger.info("Database tables created successfully")
            
            # Create indexes for better performance
            with db.engine.connect() as conn:
                # Index for searching by title and description
                try:
                    conn.execute(text("""
                        CREATE INDEX IF NOT EXISTS idx_images_search 
                        ON images USING gin(to_tsvector('english', title || ' ' || COALESCE(description, '')))
                    """))
                    conn.commit()
                    logger.info("Full-text search index created")
                except Exception as e:
                    logger.warning(f"Could not create full-text search index: {e}")
                
                # Index for tag filtering
                try:
                    conn.execute(text("""
                        CREATE INDEX IF NOT EXISTS idx_images_tags 
                        ON images USING gin(string_to_array(tags, ','))
                    """))
                    conn.commit()
                    logger.info("Tags index created")
                except Exception as e:
                    logger.warning(f"Could not create tags index: {e}")
                    
        except Exception as e:
            logger.error(f"Error creating database tables: {e}")
            raise

def get_images_with_filters(search=None, tag_filter=None, limit=None, offset=None):
    """Get images with optional search and tag filtering"""
    query = db.session.query(Image, User).join(User, Image.user_id == User.id)
    
    if search:
        # Use PostgreSQL full-text search if available, otherwise use LIKE
        try:
            query = query.filter(
                text("to_tsvector('english', images.title || ' ' || COALESCE(images.description, '')) @@ plainto_tsquery(:search)")
            ).params(search=search)
        except:
            # Fallback to LIKE search
            search_term = f'%{search}%'
            query = query.filter(
                db.or_(
                    Image.title.ilike(search_term),
                    Image.description.ilike(search_term)
                )
            )
    
    if tag_filter:
        # Use PostgreSQL array search if available, otherwise use LIKE
        try:
            query = query.filter(
                text("string_to_array(images.tags, ',') @> ARRAY[:tag]")
            ).params(tag=tag_filter)
        except:
            # Fallback to LIKE search
            query = query.filter(Image.tags.ilike(f'%{tag_filter}%'))
    
    # Order by creation date (newest first)
    query = query.order_by(Image.created_at.desc())
    
    if limit:
        query = query.limit(limit)
    if offset:
        query = query.offset(offset)
    
    results = query.all()
    
    # Convert to list of image dictionaries with user info
    images = []
    for image, user in results:
        image_dict = image.to_dict()
        image_dict['username'] = user.username
        images.append(image_dict)
    
    return images

def get_all_tags():
    """Get all unique tags from database"""
    try:
        # Use PostgreSQL array functions if available
        result = db.session.execute(text("""
            SELECT DISTINCT unnest(string_to_array(tags, ',')) as tag 
            FROM images 
            WHERE tags IS NOT NULL AND tags != ''
            ORDER BY tag
        """)).fetchall()
        return [row[0].strip() for row in result if row[0].strip()]
    except:
        # Fallback for databases without array functions
        images = Image.query.filter(Image.tags.isnot(None), Image.tags != '').all()
        all_tags = []
        for image in images:
            if image.tags:
                tags = [tag.strip() for tag in image.tags.split(',')]
                all_tags.extend(tags)
        return sorted(list(set(all_tags)))

def create_user(username, password_hash):
    """Create a new user"""
    try:
        user = User(username=username, password_hash=password_hash)
        db.session.add(user)
        db.session.commit()
        return user
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error creating user: {e}")
        raise

def get_user_by_username(username):
    """Get user by username"""
    return User.query.filter_by(username=username).first()

def get_user_by_id(user_id):
    """Get user by ID"""
    return User.query.get(user_id)

def create_image(filename, original_filename, title, description, tags, user_id, s3_key=None, storage_type='local'):
    """Create a new image record"""
    try:
        image = Image(
            filename=filename,
            original_filename=original_filename,
            title=title,
            description=description,
            tags=tags,
            user_id=user_id,
            s3_key=s3_key,
            storage_type=storage_type
        )
        db.session.add(image)
        db.session.commit()
        return image
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error creating image: {e}")
        raise

def get_image_by_id(image_id):
    """Get image by ID with user information"""
    return db.session.query(Image, User).join(User, Image.user_id == User.id).filter(Image.id == image_id).first()

def delete_image(image_id):
    """Delete an image"""
    try:
        image = Image.query.get(image_id)
        if image:
            db.session.delete(image)
            db.session.commit()
            return True
        return False
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error deleting image: {e}")
        raise