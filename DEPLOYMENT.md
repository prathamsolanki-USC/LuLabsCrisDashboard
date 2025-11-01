# Dashboard Deployment Guide

## AWS App Runner Deployment

This guide walks through deploying the CRIS Genomics Dashboard to AWS App Runner.

### Prerequisites

1. GitHub repository: `LuLabsCrisDashboard`
2. AWS Account with App Runner access
3. RDS MySQL database credentials
4. AWS IAM role with permissions for:
   - RDS access
   - S3 access (for data queries)
   - Cost Explorer access (for cost data)

### Environment Variables

Set the following environment variables in AWS App Runner:

```
RDS_HOST=your-rds-host.region.rds.amazonaws.com
RDS_PORT=3306
RDS_USER=your-username
RDS_PASSWORD=your-password
RDS_DATABASE=your-database-name
DEBUG=False
SECRET_KEY=your-django-secret-key
```

**Note**: AWS credentials for S3 and Cost Explorer are automatically provided via IAM role if configured.

### Deployment Steps

1. **Push code to GitHub**
   ```bash
   git add .
   git commit -m "Initial dashboard deployment"
   git push origin main
   ```

2. **Create App Runner Service**
   - Go to AWS App Runner console
   - Click "Create service"
   - Choose "Source code repository"
   - Connect your GitHub account
   - Select repository: `LuLabsCrisDashboard`
   - Branch: `main`
   - Deployment trigger: Automatic

3. **Configure Build Settings**
   - App Runner will automatically detect `apprunner.yaml`
   - Runtime: Python 3.11
   - Port: 8000

4. **Set Environment Variables**
   - In App Runner service configuration
   - Add all environment variables listed above

5. **Configure IAM Role**
   - Create/attach IAM role with permissions:
     - RDS: `rds-db:connect` for your database
     - S3: Read access to `usc-genomics-cris-data` bucket
     - Cost Explorer: Read access for cost data

6. **Deploy**
   - App Runner will build and deploy automatically
   - Monitor build logs for any issues
   - Service will be available at the provided App Runner URL

### Security Groups

Ensure your RDS security group allows inbound connections from:
- App Runner VPC (if using VPC connector)
- Or configure VPC connector in App Runner for RDS access

### Monitoring

- Check App Runner service logs for application errors
- Monitor RDS connection status
- Verify static files are being served correctly

### Troubleshooting

- **Static files not loading**: Ensure `collectstatic` runs successfully
- **RDS connection issues**: Verify security groups and IAM permissions
- **Cost data not showing**: Check Cost Explorer API permissions
- **S3 data not loading**: Verify bucket permissions in IAM role

