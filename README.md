# FotoShr - Photo Sharing Web Application

A fullstack photo sharing web application built with Flask, featuring responsive design and user authentication.

## Features

1. **Grid layout with responsive masonry design** - Images display in a responsive masonry grid that adapts to different screen sizes
2. **Filter by tags/categories** - Filter images by selecting tags from the dropdown menu
3. **Search by image title/description** - Search functionality to find images by title or description
4. **Image preview modal** - Click any image to view it in a detailed modal with full information
5. **Upload new images** - Upload images with title, description, and tags
6. **Store image details** - All image metadata is stored in SQLite database for persistence
7. **Basic user/password login** - User registration and authentication system
8. **Authentication required** - Users must be logged in to view and upload images

## Technology Stack

- **Backend**: Python Flask
- **Frontend**: Vanilla JavaScript, HTML, CSS
- **Database**: SQLite
- **Target**: Web browser users

## Setup Instructions

1. Install Python dependencies:
   ```bash
   pip install -r requirements.txt
   ```

2. Run the application:
   ```bash
   python app.py
   ```

3. Open your browser and navigate to `http://localhost:5000`

4. Register a new account or login to start uploading and viewing images

## Project Structure

```
FotoShr/
├── app.py                 # Main Flask application
├── requirements.txt       # Python dependencies
├── fotoshr.db            # SQLite database (created automatically)
├── templates/            # HTML templates
│   ├── base.html         # Base template with navigation
│   ├── index.html        # Main gallery page
│   ├── login.html        # Login form
│   ├── register.html     # Registration form
│   └── upload.html       # Image upload form
└── static/               # Static files
    ├── css/
    │   └── style.css     # Main stylesheet with responsive design
    ├── js/
    │   └── script.js     # JavaScript for modal and interactions
    └── uploads/          # Directory for uploaded images
```

## Usage

1. **Registration**: Create a new account with username and password
2. **Login**: Sign in with your credentials
3. **Upload Images**: Use the upload page to add new images with descriptions and tags
4. **Browse Gallery**: View all images in the responsive masonry grid
5. **Search & Filter**: Use the search box or tag filter to find specific images
6. **View Details**: Click any image to see it in the preview modal with full details

## Security Features

- Password hashing using Werkzeug security utilities
- File upload validation (type and size restrictions)
- Session-based authentication
- SQL injection protection with parameterized queries