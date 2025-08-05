# AWS IAM Policy for FotoShr Application

## Required IAM Role Policy

The FotoShr application requires an IAM role with the following permissions to access S3 using pre-signed URLs.

### S3 Bucket Policy

Create an IAM policy with the following JSON and attach it to the EC2 instance role or ECS task role:

```json
{
    "Version": "2012-10-17",
    "Statement": [
        {
            "Effect": "Allow",
            "Action": [
                "s3:GetObject",
                "s3:PutObject",
                "s3:DeleteObject"
            ],
            "Resource": "arn:aws:s3:::YOUR-BUCKET-NAME/uploads/*"
        },
        {
            "Effect": "Allow",
            "Action": [
                "s3:ListBucket"
            ],
            "Resource": "arn:aws:s3:::YOUR-BUCKET-NAME",
            "Condition": {
                "StringLike": {
                    "s3:prefix": "uploads/*"
                }
            }
        }
    ]
}
```

### Required Environment Variables

When deploying to AWS, ensure these environment variables are set:

```bash
S3_BUCKET=your-fotoshr-bucket-name
AWS_REGION=us-east-1
S3_KEY_PREFIX=uploads/
```

### AWS Service Integration

#### For EC2 Deployment:
1. Create IAM role with the above policy
2. Attach role to EC2 instance
3. Application will automatically use instance credentials

#### For ECS Deployment:
1. Create IAM role with the above policy
2. Assign role to ECS task definition
3. Application will automatically use task credentials

#### For Lambda Deployment:
1. Create IAM role with the above policy
2. Add Lambda execution role permissions
3. Assign role to Lambda function

### S3 Bucket Configuration

Create an S3 bucket with the following settings:

1. **Bucket Name**: Choose a unique name (e.g., `fotoshr-images-prod`)
2. **Region**: Match your application deployment region
3. **Public Access**: Block all public access (images served via pre-signed URLs)
4. **Versioning**: Optional, recommended for production
5. **Encryption**: Enable server-side encryption

### CORS Configuration (if needed)

If serving images directly to browsers, add CORS configuration to your S3 bucket:

```json
[
    {
        "AllowedHeaders": ["*"],
        "AllowedMethods": ["GET", "HEAD"],
        "AllowedOrigins": ["*"],
        "ExposeHeaders": ["ETag"],
        "MaxAgeSeconds": 3000
    }
]
```

### Security Best Practices

1. **Least Privilege**: Only grant permissions to the specific S3 prefix (`uploads/*`)
2. **Pre-signed URLs**: Use temporary URLs with 1-hour expiration (configurable)
3. **No Public Access**: All images are private, accessed only via pre-signed URLs
4. **Role-based Access**: Use IAM roles instead of access keys
5. **Monitoring**: Enable CloudTrail for S3 API calls

### Testing IAM Permissions

To test if your IAM role has correct permissions:

```bash
# From EC2 instance or container with the role
aws s3 ls s3://your-bucket-name/uploads/ --region us-east-1
aws s3 cp test-file.jpg s3://your-bucket-name/uploads/test-file.jpg --region us-east-1
```

### Troubleshooting

**Common Issues:**

1. **403 Forbidden**: Check IAM policy and bucket permissions
2. **Invalid Bucket Region**: Ensure AWS_REGION matches bucket region
3. **Pre-signed URL Errors**: Verify S3 permissions include GetObject
4. **Upload Failures**: Check PutObject and DeleteObject permissions

**Application Logs:**
- Check application logs for S3Service errors
- Enable debug logging: `logging.getLogger('boto3').setLevel(logging.DEBUG)`