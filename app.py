from flask import Flask, render_template, request, redirect, url_for, flash, jsonify, session
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
import os
from datetime import datetime
import uuid
import logging
from config import config
from s3_service import create_s3_service
from database import (
    init_db, create_tables, get_images_with_filters, get_all_tags,
    create_user, get_user_by_username, get_user_by_id, create_image, get_image_by_id
)

# Initialize Flask app
app = Flask(__name__)

# Load configuration based on environment
config_name = os.environ.get('FLASK_ENV', 'development')
app_config = config.get(config_name, config['default'])

# Initialize app with configuration
app_config.init_app(app)

# Validate required environment variables
app_config.validate_required_vars()

# Get configuration values
ALLOWED_EXTENSIONS = app_config.ALLOWED_EXTENSIONS
DATABASE_URL = app_config.get_database_url()

# Configure database
app.config['SQLALCHEMY_DATABASE_URI'] = DATABASE_URL
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Initialize database
db = init_db(app)

# Create database tables with error handling
try:
    create_tables(app)
    logging.info("Database tables created successfully")
except Exception as e:
    logging.error(f"Database initialization failed: {e}")
    # Continue anyway - tables might already exist

# Initialize S3 service
s3_service = create_s3_service(app_config)

# Configure logging
logging.basicConfig(level=logging.INFO)

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

def get_image_url(image_row):
    """Generate URL for image based on storage type"""
    if image_row['storage_type'] == 's3' and s3_service and image_row['s3_key']:
        try:
            return s3_service.generate_presigned_url(image_row['s3_key'], expiration=3600)
        except Exception as e:
            logging.error(f"Error generating pre-signed URL for {image_row['s3_key']}: {e}")
            return None
    else:
        # Local storage fallback
        return url_for('static', filename=f"uploads/{image_row['filename']}")

def enrich_images_with_urls(images):
    """Add image_url field to list of image dictionaries"""
    enriched_images = []
    for image in images:
        # Convert sqlite3.Row to dict
        image_dict = dict(image)
        image_dict['image_url'] = get_image_url(image)
        enriched_images.append(image_dict)
    return enriched_images

def initialize_app():
    """Initialize application with database and directories"""
    # Create database tables
    create_tables(app)
    
    # Create upload directory if it doesn't exist (for local storage fallback)
    os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# Initialize on startup
initialize_app()

@app.route('/health')
def health():
    return {'status': 'healthy', 'service': 'fotoshr'}, 200

@app.route('/')
def index():
    if 'user_id' not in session:
        return redirect(url_for('login', next=request.url))
    
    search = request.args.get('search', '')
    tag_filter = request.args.get('tag', '')
    
    # Get images with filters using new database functions
    images = get_images_with_filters(search=search, tag_filter=tag_filter)
    
    # Get all unique tags for filter dropdown
    all_tags = get_all_tags()
    
    # Enrich images with pre-signed URLs
    enriched_images = enrich_images_with_urls(images)
    
    return render_template('index.html', images=enriched_images, all_tags=all_tags, current_search=search, current_tag=tag_filter)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        user = get_user_by_username(username)
        
        if user and check_password_hash(user.password_hash, password):
            session['user_id'] = user.id
            session['username'] = user.username
            
            # Redirect to next page if specified, otherwise go to index
            next_page = request.args.get('next')
            if next_page:
                return redirect(next_page)
            return redirect(url_for('index'))
        else:
            flash('Invalid username or password', 'error')
    
    return render_template('login.html')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'POST':
        username = request.form['username']
        password = request.form['password']
        
        if len(username) < 3:
            flash('Username must be at least 3 characters long', 'error')
            return render_template('register.html')
        
        if len(password) < 6:
            flash('Password must be at least 6 characters long', 'error')
            return render_template('register.html')
        
        existing_user = get_user_by_username(username)
        
        if existing_user:
            flash('Username already exists', 'error')
            return render_template('register.html')
        
        try:
            password_hash = generate_password_hash(password)
            create_user(username, password_hash)
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            logging.error(f"Error creating user: {e}")
            flash('Registration failed. Please try again.', 'error')
            return render_template('register.html')
    
    return render_template('register.html')

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

@app.route('/upload', methods=['GET', 'POST'])
def upload():
    if 'user_id' not in session:
        return redirect(url_for('login', next=request.url))
    
    if request.method == 'POST':
        if 'file' not in request.files:
            flash('No file selected', 'error')
            return redirect(request.url)
        
        file = request.files['file']
        title = request.form['title']
        description = request.form.get('description', '')
        tags = request.form.get('tags', '')
        
        if file.filename == '':
            flash('No file selected', 'error')
            return redirect(request.url)
        
        if not title:
            flash('Title is required', 'error')
            return redirect(request.url)
        
        if file and allowed_file(file.filename):
            original_filename = secure_filename(file.filename)
            
            try:
                if s3_service:
                    # Upload to S3
                    content_type = file.content_type
                    s3_key = s3_service.upload_file(file, original_filename, content_type)
                    
                    # Save to database with S3 info
                    create_image(
                        filename=s3_key.split('/')[-1],
                        original_filename=original_filename,
                        title=title,
                        description=description,
                        tags=tags,
                        user_id=session['user_id'],
                        s3_key=s3_key,
                        storage_type='s3'
                    )
                    
                    flash('Image uploaded successfully to S3!', 'success')
                else:
                    # Fallback to local storage
                    file_extension = original_filename.rsplit('.', 1)[1].lower()
                    filename = f"{uuid.uuid4().hex}.{file_extension}"
                    file_path = os.path.join(app.config['UPLOAD_FOLDER'], filename)
                    
                    file.save(file_path)
                    
                    # Save to database with local info
                    create_image(
                        filename=filename,
                        original_filename=original_filename,
                        title=title,
                        description=description,
                        tags=tags,
                        user_id=session['user_id'],
                        storage_type='local'
                    )
                    
                    flash('Image uploaded successfully!', 'success')
                
                return redirect(url_for('index'))
                
            except Exception as e:
                logging.error(f"Error uploading image: {e}")
                flash('Error uploading image. Please try again.', 'error')
                return redirect(request.url)
        else:
            flash('Invalid file type. Please upload PNG, JPG, JPEG, GIF, or WebP files.', 'error')
    
    return render_template('upload.html')

@app.route('/api/image/<int:image_id>')
def get_image_details(image_id):
    if 'user_id' not in session:
        return jsonify({'error': 'Not authenticated'}), 401
    
    result = get_image_by_id(image_id)
    
    if not result:
        return jsonify({'error': 'Image not found'}), 404
    
    image, user = result
    
    # Generate image URL (pre-signed for S3, static for local)
    image_dict = image.to_dict()
    image_dict['username'] = user.username
    image_url = get_image_url(image_dict)
    
    return jsonify({
        'id': image.id,
        'filename': image.filename,
        'original_filename': image.original_filename,
        'title': image.title,
        'description': image.description,
        'tags': image.tags,
        'username': user.username,
        'created_at': image.created_at.isoformat() if image.created_at else None,
        'image_url': image_url,
        'storage_type': image.storage_type
    })

if __name__ == '__main__':
    # Run the application with configuration from environment
    app.run(
        host=app_config.HOST,
        port=app_config.PORT,
        debug=app_config.DEBUG
    )