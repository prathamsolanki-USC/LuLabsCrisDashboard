from django.shortcuts import render
from django.conf import settings
import mysql.connector
from datetime import datetime, timedelta
import boto3
from botocore.config import Config
import json
import calendar

def get_rds_connection():
    """Connect to RDS MySQL database"""
    try:
        connection = mysql.connector.connect(
            host=settings.RDS_CONFIG['host'],
            port=settings.RDS_CONFIG['port'],
            user=settings.RDS_CONFIG['user'],
            password=settings.RDS_CONFIG['password'],
            database=settings.RDS_CONFIG['database']
        )
        return connection
    except Exception as e:
        print(f"Error connecting to RDS: {e}")
        return None

def get_download_logs(limit=100):
    """Get recent download logs from database"""
    connection = get_rds_connection()
    if not connection:
        return []
    
    try:
        cursor = connection.cursor(dictionary=True)
        query = """
        SELECT 
            dl.log_id,
            dl.credential_id,
            dl.download_time,
            dl.download_size,
            dl.download_status,
            dl.error_message,
            c.user_name,
            c.user_access_key
        FROM download_logs dl
        LEFT JOIN credentials c ON dl.credential_id = c.credential_id
        ORDER BY dl.download_time DESC
        LIMIT %s
        """
        cursor.execute(query, (limit,))
        logs = cursor.fetchall()
        
        # Convert datetime objects to strings for JSON serialization
        for log in logs:
            if log['download_time']:
                log['download_time'] = log['download_time'].strftime('%Y-%m-%d %H:%M:%S')
        
        cursor.close()
        return logs
    except Exception as e:
        print(f"Error fetching download logs: {e}")
        return []
    finally:
        connection.close()

def get_statistics():
    """Get statistics from database"""
    connection = get_rds_connection()
    if not connection:
        return {
            'total_credentials': 0,
            'active_credentials': 0,
            'total_downloads': 0,
            'downloads_today': 0,
            'successful_downloads_today': 0,
            'total_data_downloaded': 0,
            'download_cost': 0.0,
            'monthly_downloads': []
        }
    
    try:
        cursor = connection.cursor(dictionary=True)
        
        # Total credentials
        cursor.execute("SELECT COUNT(*) as count FROM credentials")
        total_credentials = cursor.fetchone()['count']
        
        # Active credentials
        cursor.execute("SELECT COUNT(*) as count FROM credentials WHERE status = 'active'")
        active_credentials = cursor.fetchone()['count']
        
        # Total downloads
        cursor.execute("SELECT COUNT(*) as count FROM download_logs WHERE download_status = 'success'")
        total_downloads = cursor.fetchone()['count']
        
        # Downloads attempted today (both success and failed)
        cursor.execute("""
            SELECT COUNT(*) as count 
            FROM download_logs 
            WHERE DATE(download_time) = CURDATE()
        """)
        downloads_today = cursor.fetchone()['count']
        
        # Successful downloads today
        cursor.execute("""
            SELECT COUNT(*) as count 
            FROM download_logs 
            WHERE DATE(download_time) = CURDATE() AND download_status = 'success'
        """)
        successful_downloads_today = cursor.fetchone()['count']
        
        # Total data downloaded from download_logs
        cursor.execute("SELECT SUM(download_size) as total FROM download_logs WHERE download_status = 'success'")
        total_data_result = cursor.fetchone()
        total_data_downloaded = float(total_data_result['total']) if total_data_result['total'] else 0
        
        # Calculate download cost (AWS S3 data transfer out ~ $0.09 per GB)
        download_cost = total_data_downloaded * 0.09
        
        # Monthly download statistics
        cursor.execute("""
            SELECT 
                DATE_FORMAT(download_time, '%Y-%m') as month,
                COUNT(*) as download_count,
                SUM(download_size) as data_gb
            FROM download_logs
            WHERE download_status = 'success' AND download_time >= DATE_SUB(NOW(), INTERVAL 12 MONTH)
            GROUP BY DATE_FORMAT(download_time, '%Y-%m')
            ORDER BY month DESC
        """)
        monthly_data = cursor.fetchall()
        
        # Convert Decimal to float for JSON serialization
        monthly_downloads = []
        for row in monthly_data:
            monthly_downloads.append({
                'month': row['month'],
                'download_count': int(row['download_count']),
                'data_gb': float(row['data_gb']) if row['data_gb'] else 0
            })
        
        cursor.close()
        
        return {
            'total_credentials': total_credentials,
            'active_credentials': active_credentials,
            'total_downloads': total_downloads,
            'downloads_today': downloads_today,
            'successful_downloads_today': successful_downloads_today,
            'total_data_downloaded': round(total_data_downloaded, 4),
            'download_cost': round(download_cost, 6),
            'monthly_downloads': monthly_downloads
        }
    except Exception as e:
        print(f"Error fetching statistics: {e}")
        return {
            'total_credentials': 0,
            'active_credentials': 0,
            'total_downloads': 0,
            'downloads_today': 0,
            'successful_downloads_today': 0,
            'total_data_downloaded': 0,
            'download_cost': 0.0,
            'monthly_downloads': []
        }
    finally:
        connection.close()

def get_s3_statistics_total():
    """Get total S3 bucket statistics for s3://usc-genomics-cris-data/"""
    try:
        # Initialize S3 client
        s3_config = Config(
            retries={"max_attempts": 3, "mode": "standard"},
            connect_timeout=10,
            read_timeout=30,
        )
        s3_client = boto3.client("s3", config=s3_config, region_name="us-east-2")
        
        bucket_name = "usc-genomics-cris-data"
        
        # List all objects in root bucket (no prefix filter)
        total_size_bytes = 0
        object_count = 0
        
        paginator = s3_client.get_paginator('list_objects_v2')
        for page in paginator.paginate(Bucket=bucket_name):
            if 'Contents' in page:
                for obj in page['Contents']:
                    total_size_bytes += obj['Size']
                    object_count += 1
        
        # Convert to GB
        total_size_gb = total_size_bytes / (1024 ** 3)
        
        # Approximate cost calculation (S3 standard pricing ~ $0.023 per GB/month as of 2024)
        estimated_monthly_cost = total_size_gb * 0.023
        
        return {
            'total_size_gb': round(total_size_gb, 4),
            'object_count': object_count,
            'estimated_monthly_cost': round(estimated_monthly_cost, 6)
        }
    except Exception as e:
        print(f"Error fetching total S3 statistics: {e}")
        return {
            'total_size_gb': 0,
            'object_count': 0,
            'estimated_monthly_cost': 0
        }

def get_s3_statistics():
    """Get S3 bucket statistics for s3://usc-genomics-cris-data/methods/ only"""
    try:
        # Initialize S3 client
        s3_config = Config(
            retries={"max_attempts": 3, "mode": "standard"},
            connect_timeout=10,
            read_timeout=30,
        )
        s3_client = boto3.client("s3", config=s3_config, region_name="us-east-2")
        
        bucket_name = "usc-genomics-cris-data"
        prefix = "methods/"  # Only calculate for methods/ prefix
        
        # List objects only in methods/ prefix
        total_size_bytes = 0
        object_count = 0
        
        paginator = s3_client.get_paginator('list_objects_v2')
        for page in paginator.paginate(Bucket=bucket_name, Prefix=prefix):
            if 'Contents' in page:
                for obj in page['Contents']:
                    total_size_bytes += obj['Size']
                    object_count += 1
        
        # Convert to GB
        total_size_gb = total_size_bytes / (1024 ** 3)
        
        # Approximate cost calculation (S3 standard pricing ~ $0.023 per GB/month as of 2024)
        estimated_monthly_cost = total_size_gb * 0.023
        
        return {
            'total_size_gb': round(total_size_gb, 4),
            'object_count': object_count,
            'estimated_monthly_cost': round(estimated_monthly_cost, 2)
        }
    except Exception as e:
        print(f"Error fetching S3 statistics for methods/: {e}")
        return {
            'total_size_gb': 0,
            'object_count': 0,
            'estimated_monthly_cost': 0
        }

def get_billing_cycle_dates():
    """Calculate billing cycle dates based on 25th of each month"""
    today = datetime.now()
    
    # If today is on or after the 25th, billing cycle started on 25th of current month
    # If today is before the 25th, billing cycle started on 25th of previous month
    if today.day >= 25:
        # Billing cycle started on 25th of current month
        start_date = today.replace(day=25)
    else:
        # Billing cycle started on 25th of previous month
        if today.month == 1:
            # Previous month is December of last year
            start_date = today.replace(year=today.year - 1, month=12, day=25)
        else:
            start_date = today.replace(month=today.month - 1, day=25)
    
    # End date is tomorrow (for Cost Explorer exclusive end date)
    end_date = today + timedelta(days=1)
    
    return start_date.strftime('%Y-%m-%d'), end_date.strftime('%Y-%m-%d')

def get_billing_cycle_days():
    """Calculate number of days in current billing cycle and days elapsed"""
    today = datetime.now()
    
    # Calculate billing cycle start date
    if today.day >= 25:
        cycle_start = today.replace(day=25)
        # Next cycle end is 25th of next month
        if today.month == 12:
            cycle_end = today.replace(year=today.year + 1, month=1, day=25)
        else:
            cycle_end = today.replace(month=today.month + 1, day=25)
    else:
        # Cycle started on 25th of previous month
        if today.month == 1:
            cycle_start = today.replace(year=today.year - 1, month=12, day=25)
        else:
            cycle_start = today.replace(month=today.month - 1, day=25)
        cycle_end = today.replace(day=25)
    
    days_elapsed = (today - cycle_start).days + 1  # +1 to include today
    total_days = (cycle_end - cycle_start).days
    
    return days_elapsed, total_days

def get_total_aws_cost():
    """Get total AWS cost for all services (S3, Lambda, App Runner, RDS, etc.) using Cost Explorer"""
    try:
        # Initialize Cost Explorer client
        ce_client = boto3.client('ce', region_name='us-east-1')  # Cost Explorer is only available in us-east-1
        
        # Get billing cycle dates (25th to 25th)
        start_date, end_date = get_billing_cycle_dates()
        
        # Query Cost Explorer for total cost
        response = ce_client.get_cost_and_usage(
            TimePeriod={
                'Start': start_date,
                'End': end_date
            },
            Granularity='MONTHLY',
            Metrics=['UnblendedCost']  # UnblendedCost gives the actual cost
        )
        
        # Extract total cost from response
        total_cost = 0.0
        if 'ResultsByTime' in response and len(response['ResultsByTime']) > 0:
            cost_amount = response['ResultsByTime'][0]['Total']['UnblendedCost']['Amount']
            total_cost = float(cost_amount)
            print(f"Successfully fetched AWS cost from Cost Explorer: ${total_cost}")
        
        return round(total_cost, 6)
    except Exception as e:
        print(f"Error fetching total AWS cost: {e}")
        # Fallback to S3 cost estimate if Cost Explorer fails
        try:
            s3_stats = get_s3_statistics_total()
            print(f"Fallback: Using S3 cost estimate: ${s3_stats['estimated_monthly_cost']}")
            return round(s3_stats['estimated_monthly_cost'], 6)
        except:
            return 0.0

def get_s3_cost_from_explorer():
    """Get actual S3 cost from Cost Explorer for S3 service only"""
    try:
        # Initialize Cost Explorer client
        ce_client = boto3.client('ce', region_name='us-east-1')
        
        # Get billing cycle dates (25th to 25th)
        start_date, end_date = get_billing_cycle_dates()
        
        # Query Cost Explorer for S3 cost only
        response = ce_client.get_cost_and_usage(
            TimePeriod={
                'Start': start_date,
                'End': end_date
            },
            Granularity='MONTHLY',
            Metrics=['UnblendedCost'],
            Filter={
                'Dimensions': {
                    'Key': 'SERVICE',
                    'Values': ['Amazon Simple Storage Service']
                }
            }
        )
        
        # Extract S3 cost from response
        s3_cost = 0.0
        if 'ResultsByTime' in response and len(response['ResultsByTime']) > 0:
            cost_amount = response['ResultsByTime'][0]['Total']['UnblendedCost']['Amount']
            s3_cost = float(cost_amount)
            print(f"Successfully fetched S3 cost from Cost Explorer: ${s3_cost}")
        
        return round(s3_cost, 6)
    except Exception as e:
        print(f"Error fetching S3 cost: {e}")
        # Fallback to S3 cost estimate
        try:
            s3_stats = get_s3_statistics_total()
            print(f"Fallback: Using S3 cost estimate: ${s3_stats['estimated_monthly_cost']}")
            return round(s3_stats['estimated_monthly_cost'], 6)
        except:
            return 0.0

def get_last_month_data():
    """Get previous billing cycle's S3 cost from Cost Explorer for comparison"""
    try:
        # Initialize Cost Explorer client
        ce_client = boto3.client('ce', region_name='us-east-1')
        
        # Calculate previous billing cycle (previous 25th to 25th period)
        today = datetime.now()
        
        if today.day >= 25:
            # Current cycle started on 25th of current month
            # Previous cycle was 25th of previous month to 25th of current month
            if today.month == 1:
                start_date = today.replace(year=today.year - 1, month=12, day=25)
            else:
                start_date = today.replace(month=today.month - 1, day=25)
            end_date = today.replace(day=25)
        else:
            # Current cycle started on 25th of previous month
            # Previous cycle was 25th of month before that to 25th of previous month
            if today.month == 1:
                start_date = today.replace(year=today.year - 1, month=11, day=25)
                end_date = today.replace(year=today.year - 1, month=12, day=25)
            elif today.month == 2:
                start_date = today.replace(year=today.year - 1, month=12, day=25)
                end_date = today.replace(month=1, day=25)
            else:
                start_date = today.replace(month=today.month - 2, day=25)
                end_date = today.replace(month=today.month - 1, day=25)
        
        start_date_str = start_date.strftime('%Y-%m-%d')
        end_date_str = end_date.strftime('%Y-%m-%d')
        
        # Query Cost Explorer for S3 cost for previous billing cycle
        response = ce_client.get_cost_and_usage(
            TimePeriod={
                'Start': start_date_str,
                'End': end_date_str
            },
            Granularity='MONTHLY',
            Metrics=['UnblendedCost'],
            Filter={
                'Dimensions': {
                    'Key': 'SERVICE',
                    'Values': ['Amazon Simple Storage Service']
                }
            }
        )
        
        # Extract S3 cost from response
        s3_cost = 0.0
        if 'ResultsByTime' in response and len(response['ResultsByTime']) > 0:
            cost_amount = response['ResultsByTime'][0]['Total']['UnblendedCost']['Amount']
            s3_cost = float(cost_amount)
            print(f"Successfully fetched last month S3 cost from Cost Explorer: ${s3_cost}")
        
        return {
            'cost': round(s3_cost, 6)
        }
    except Exception as e:
        print(f"Error fetching last month data: {e}")
        return {
            'cost': 0.0
        }

def get_total_aws_cost_forecast():
    """Get forecasted total AWS cost for all services"""
    try:
        # Get billing cycle days information
        days_elapsed, total_days = get_billing_cycle_days()
        
        # Get current billing cycle-to-date cost
        current_cost = get_total_aws_cost()
        
        # Simple forecast: extrapolate based on days elapsed in billing cycle
        if days_elapsed > 0:
            forecast = current_cost * (total_days / days_elapsed)
        else:
            forecast = 0.0
        
        print(f"Total AWS cost forecast: ${forecast}")
        return round(forecast, 6)
    except Exception as e:
        print(f"Error forecasting total AWS cost: {e}")
        return 0.0

def get_s3_cost_forecast():
    """Get forecasted S3 cost"""
    try:
        # Get billing cycle days information
        days_elapsed, total_days = get_billing_cycle_days()
        
        # Get current billing cycle-to-date S3 cost
        current_cost = get_s3_cost_from_explorer()
        
        # Simple forecast: extrapolate based on days elapsed in billing cycle
        if days_elapsed > 0:
            forecast = current_cost * (total_days / days_elapsed)
        else:
            forecast = 0.0
        
        print(f"S3 cost forecast: ${forecast}")
        return round(forecast, 6)
    except Exception as e:
        print(f"Error forecasting S3 cost: {e}")
        return 0.0

def dashboard_view(request):
    """Main dashboard view"""
    # Get all data
    logs = get_download_logs(limit=100)
    stats = get_statistics()
    s3_stats_total = get_s3_statistics_total()  # Total bucket stats for top metric
    s3_stats = get_s3_statistics()  # methods/ stats for S3 Storage Statistics section
    total_aws_cost = get_total_aws_cost()  # Total AWS cost for all services
    s3_cost_actual = get_s3_cost_from_explorer()  # Actual S3 cost from Cost Explorer
    last_month_data = get_last_month_data()  # Last month's S3 cost for comparison
    
    # Get forecasted costs
    total_aws_cost_forecast = get_total_aws_cost_forecast()  # Forecasted total AWS cost
    s3_cost_forecast = get_s3_cost_forecast()  # Forecasted S3 cost
    
    context = {
        'logs': logs,
        'stats': stats,
        's3_stats_total': s3_stats_total,  # For top metric card
        's3_stats': s3_stats,  # For S3 Storage Statistics section
        'total_aws_cost': total_aws_cost,  # Total AWS cost for all services
        's3_cost_actual': s3_cost_actual,  # Actual S3 cost from Cost Explorer
        'last_month_data': last_month_data,  # Last month's data for comparison
        'total_aws_cost_forecast': total_aws_cost_forecast,  # Forecasted total AWS cost
        's3_cost_forecast': s3_cost_forecast,  # Forecasted S3 cost
        'stats_json': json.dumps(stats),
        's3_stats_json': json.dumps(s3_stats)
    }
    
    return render(request, 'dashboard/index.html', context)
