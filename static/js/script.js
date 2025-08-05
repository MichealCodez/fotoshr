document.addEventListener('DOMContentLoaded', function() {
    // Modal functionality
    const modal = document.getElementById('imageModal');
    const modalImage = document.getElementById('modalImage');
    const modalTitle = document.getElementById('modalTitle');
    const modalDescription = document.getElementById('modalDescription');
    const modalTags = document.getElementById('modalTags');
    const modalUsername = document.getElementById('modalUsername');
    const modalDate = document.getElementById('modalDate');
    const closeBtn = document.querySelector('.close');

    // Gallery item click handlers
    const galleryItems = document.querySelectorAll('.gallery-item');
    galleryItems.forEach(item => {
        item.addEventListener('click', function() {
            const imageId = this.dataset.imageId;
            openModal(imageId);
        });
    });

    // Close modal handlers
    if (closeBtn) {
        closeBtn.addEventListener('click', closeModal);
    }

    modal.addEventListener('click', function(e) {
        if (e.target === modal) {
            closeModal();
        }
    });

    document.addEventListener('keydown', function(e) {
        if (e.key === 'Escape' && modal.style.display === 'block') {
            closeModal();
        }
    });

    function openModal(imageId) {
        fetch(`/api/image/${imageId}`)
            .then(response => response.json())
            .then(data => {
                if (data.error) {
                    console.error('Error loading image:', data.error);
                    return;
                }

                modalImage.src = data.image_url;
                modalImage.alt = data.title;
                modalTitle.textContent = data.title;
                modalDescription.textContent = data.description || 'No description provided.';
                modalUsername.textContent = data.username;
                
                // Format date
                const date = new Date(data.created_at);
                modalDate.textContent = date.toLocaleDateString();

                // Display tags
                modalTags.innerHTML = '';
                if (data.tags) {
                    const tags = data.tags.split(',');
                    tags.forEach(tag => {
                        const tagElement = document.createElement('span');
                        tagElement.className = 'tag';
                        tagElement.textContent = tag.trim();
                        modalTags.appendChild(tagElement);
                    });
                }

                modal.style.display = 'block';
                document.body.style.overflow = 'hidden';
            })
            .catch(error => {
                console.error('Error fetching image details:', error);
            });
    }

    function closeModal() {
        modal.style.display = 'none';
        document.body.style.overflow = 'auto';
    }

    // Upload preview functionality
    const fileInput = document.getElementById('file');
    const previewImage = document.getElementById('previewImage');

    if (fileInput && previewImage) {
        fileInput.addEventListener('change', function(e) {
            const file = e.target.files[0];
            if (file) {
                // Validate file type
                const allowedTypes = ['image/png', 'image/jpg', 'image/jpeg', 'image/gif', 'image/webp'];
                if (!allowedTypes.includes(file.type)) {
                    alert('Please select a valid image file (PNG, JPG, JPEG, GIF, or WebP).');
                    this.value = '';
                    previewImage.style.display = 'none';
                    return;
                }

                // Validate file size (16MB)
                const maxSize = 16 * 1024 * 1024;
                if (file.size > maxSize) {
                    alert('File size must be less than 16MB.');
                    this.value = '';
                    previewImage.style.display = 'none';
                    return;
                }

                // Show preview
                const reader = new FileReader();
                reader.onload = function(e) {
                    previewImage.src = e.target.result;
                    previewImage.style.display = 'block';
                };
                reader.readAsDataURL(file);
            } else {
                previewImage.style.display = 'none';
            }
        });
    }

    // Auto-hide flash messages
    const flashMessages = document.querySelectorAll('.flash-message');
    if (flashMessages.length > 0) {
        setTimeout(() => {
            flashMessages.forEach(message => {
                message.style.opacity = '0';
                message.style.transition = 'opacity 0.5s';
                setTimeout(() => {
                    message.remove();
                }, 500);
            });
        }, 5000);
    }

    // Search form auto-submit on tag filter change
    const tagFilter = document.querySelector('.tag-filter');
    if (tagFilter) {
        tagFilter.addEventListener('change', function() {
            this.form.submit();
        });
    }

    // Smooth scrolling for anchor links
    document.querySelectorAll('a[href^="#"]').forEach(anchor => {
        anchor.addEventListener('click', function (e) {
            e.preventDefault();
            const target = document.querySelector(this.getAttribute('href'));
            if (target) {
                target.scrollIntoView({
                    behavior: 'smooth'
                });
            }
        });
    });

    // Lazy loading for images (fallback for browsers that don't support loading="lazy")
    const images = document.querySelectorAll('img[loading="lazy"]');
    if ('IntersectionObserver' in window) {
        const imageObserver = new IntersectionObserver((entries, observer) => {
            entries.forEach(entry => {
                if (entry.isIntersecting) {
                    const img = entry.target;
                    img.src = img.dataset.src || img.src;
                    img.classList.remove('lazy');
                    imageObserver.unobserve(img);
                }
            });
        });

        images.forEach(img => {
            imageObserver.observe(img);
        });
    }

    // Masonry layout adjustment on window resize
    let resizeTimeout;
    window.addEventListener('resize', function() {
        clearTimeout(resizeTimeout);
        resizeTimeout = setTimeout(function() {
            // Trigger reflow for masonry layout
            const galleryGrid = document.querySelector('.gallery-grid');
            if (galleryGrid) {
                galleryGrid.style.columnCount = '';
                // Let CSS media queries handle the column count
            }
        }, 250);
    });
});