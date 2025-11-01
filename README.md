# CRIS Database Admin Dashboard

An interactive dashboard for monitoring the CRIS Genomics Data Portal system.

## Features

- **Download Logs**: Real-time view of recent download activities
- **S3 Statistics**: Storage usage, object count, and estimated costs
- **Credentials Statistics**: Total credentials, active count, and download metrics
- **Monthly Trends**: Visual charts showing download patterns over time

## Setup

1. Install dependencies:
```bash
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

2. Create `.env` file with RDS credentials:
```
RDS_HOST=your-rds-host.rds.amazonaws.com
RDS_PORT=3306
RDS_USER=admin
RDS_PASSWORD=your-password
RDS_DATABASE=cris_database
```

3. Run migrations:
```bash
python manage.py migrate
```

4. Create `.env` file:
```bash
cp .env.example .env
# Edit .env with your actual credentials
```

5. Start server:
```bash
python manage.py runserver 8001
```

6. Access dashboard:
```
http://localhost:8001
```

## Dashboard Sections

### Left Half: Download Logs
- Recent download activity
- User information
- Download sizes and status
- Color-coded success/failure indicators

### Right Half - Top Section: S3 Statistics
- Total data stored (GB)
- Estimated monthly storage costs
- Total object count

### Right Half - Bottom Section: Credentials & Downloads
- Total credentials generated
- Active credentials count
- Total downloads
- Total data downloaded
- **Monthly download count chart** (bar chart)
- **Monthly data downloaded chart** (line chart)

## Environment Variables

### Required:
- `RDS_HOST`: RDS MySQL endpoint
- `RDS_PORT`: RDS port (default: 3306)
- `RDS_USER`: RDS username
- `RDS_PASSWORD`: RDS password
- `RDS_DATABASE`: Database name

### Optional (for S3 stats):
- `AWS_ACCESS_KEY_ID`: AWS access key (uses IAM role if not provided)
- `AWS_SECRET_ACCESS_KEY`: AWS secret key
- `AWS_DEFAULT_REGION`: AWS region (default: us-east-2)

## Notes

- S3 cost estimation is approximate based on standard S3 pricing
- Monthly charts show last 12 months of data
- Dashboard refreshes on page reload

