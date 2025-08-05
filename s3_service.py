import boto3
import os
import logging
from botocore.exceptions import ClientError
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename
import uuid

logger = logging.getLogger(__name__)

class S3Service:
    """Service class for handling S3 operations with IAM role authentication"""
    
    def __init__(self, bucket_name, region_name='us-east-1', key_prefix='uploads/'):
        self.bucket_name = bucket_name
        self.region_name = region_name
        self.key_prefix = key_prefix
        
        # Initialize S3 client - will use IAM role credentials automatically
        self.s3_client = boto3.client('s3', region_name=region_name)
        
        # Verify bucket access
        self._verify_bucket_access()
    
    def _verify_bucket_access(self):
        """Verify that we can access the S3 bucket"""
        try:
            self.s3_client.head_bucket(Bucket=self.bucket_name)
            logger.info(f"Successfully connected to S3 bucket: {self.bucket_name}")
        except ClientError as e:
            error_code = e.response['Error']['Code']
            if error_code == '404':
                logger.error(f"S3 bucket {self.bucket_name} does not exist")
            elif error_code == '403':
                logger.error(f"Access denied to S3 bucket {self.bucket_name}. Check IAM permissions or bucket name.")
            else:
                logger.error(f"Error accessing S3 bucket {self.bucket_name}: {e}")
            # Don't raise the exception - let the application start but disable S3
            logger.warning("S3 functionality will be disabled due to bucket access issues")
            raise
    
    def upload_file(self, file_obj, original_filename, content_type=None):
        """
        Upload a file to S3 and return the S3 key
        
        Args:
            file_obj: File object to upload
            original_filename: Original filename
            content_type: MIME type of the file
        
        Returns:
            str: S3 key of the uploaded file
        """
        try:
            # Generate unique filename
            secure_name = secure_filename(original_filename)
            file_extension = secure_name.rsplit('.', 1)[1].lower() if '.' in secure_name else ''
            unique_filename = f"{uuid.uuid4().hex}.{file_extension}" if file_extension else str(uuid.uuid4().hex)
            
            # Create S3 key with prefix
            s3_key = f"{self.key_prefix}{unique_filename}"
            
            # Prepare upload parameters
            upload_params = {
                'Bucket': self.bucket_name,
                'Key': s3_key,
                'Body': file_obj,
            }
            
            # Add content type if provided
            if content_type:
                upload_params['ContentType'] = content_type
            
            # Upload file to S3
            self.s3_client.put_object(**upload_params)
            
            logger.info(f"Successfully uploaded file to S3: {s3_key}")
            return s3_key
            
        except ClientError as e:
            logger.error(f"Error uploading file to S3: {e}")
            raise
    
    def delete_file(self, s3_key):
        """
        Delete a file from S3
        
        Args:
            s3_key: S3 key of the file to delete
        """
        try:
            self.s3_client.delete_object(Bucket=self.bucket_name, Key=s3_key)
            logger.info(f"Successfully deleted file from S3: {s3_key}")
        except ClientError as e:
            logger.error(f"Error deleting file from S3: {e}")
            raise
    
    def generate_presigned_url(self, s3_key, expiration=3600):
        """
        Generate a pre-signed URL for accessing an S3 object
        
        Args:
            s3_key: S3 key of the object
            expiration: URL expiration time in seconds (default: 1 hour)
        
        Returns:
            str: Pre-signed URL
        """
        try:
            response = self.s3_client.generate_presigned_url(
                'get_object',
                Params={'Bucket': self.bucket_name, 'Key': s3_key},
                ExpiresIn=expiration
            )
            return response
        except ClientError as e:
            logger.error(f"Error generating pre-signed URL for {s3_key}: {e}")
            raise
    
    def generate_presigned_urls_batch(self, s3_keys, expiration=3600):
        """
        Generate pre-signed URLs for multiple S3 objects
        
        Args:
            s3_keys: List of S3 keys
            expiration: URL expiration time in seconds
        
        Returns:
            dict: Dictionary mapping S3 keys to pre-signed URLs
        """
        urls = {}
        for s3_key in s3_keys:
            try:
                urls[s3_key] = self.generate_presigned_url(s3_key, expiration)
            except ClientError as e:
                logger.error(f"Failed to generate URL for {s3_key}: {e}")
                urls[s3_key] = None
        return urls
    
    def file_exists(self, s3_key):
        """
        Check if a file exists in S3
        
        Args:
            s3_key: S3 key to check
        
        Returns:
            bool: True if file exists, False otherwise
        """
        try:
            self.s3_client.head_object(Bucket=self.bucket_name, Key=s3_key)
            return True
        except ClientError as e:
            if e.response['Error']['Code'] == '404':
                return False
            else:
                logger.error(f"Error checking if file exists: {e}")
                raise
    
    def get_file_info(self, s3_key):
        """
        Get metadata about an S3 object
        
        Args:
            s3_key: S3 key of the object
        
        Returns:
            dict: Object metadata
        """
        try:
            response = self.s3_client.head_object(Bucket=self.bucket_name, Key=s3_key)
            return {
                'size': response['ContentLength'],
                'last_modified': response['LastModified'],
                'content_type': response.get('ContentType', 'application/octet-stream'),
                'etag': response['ETag'].strip('"')
            }
        except ClientError as e:
            logger.error(f"Error getting file info for {s3_key}: {e}")
            raise

def create_s3_service(config):
    """
    Factory function to create S3Service instance from configuration
    
    Args:
        config: Configuration object with S3 settings
    
    Returns:
        S3Service: Configured S3Service instance or None if S3 not configured
    """
    if not config.S3_BUCKET:
        logger.warning("S3_BUCKET not configured. S3 functionality disabled.")
        return None
    
    try:
        return S3Service(
            bucket_name=config.S3_BUCKET,
            region_name=config.AWS_REGION,
            key_prefix=config.S3_KEY_PREFIX
        )
    except Exception as e:
        logger.error(f"Failed to initialize S3 service: {e}")
        logger.warning("S3 functionality disabled due to configuration issues")
        return None