#!/usr/bin/env python3
"""
Deployment script for FotoShr with IP restriction
Automatically detects current IP and includes it in allowed IPs
"""

import requests
import subprocess
import sys
import json

def get_current_ip():
    """Get current public IP address"""
    try:
        # Try multiple IP detection services
        services = [
            "https://api.ipify.org",
            "https://checkip.amazonaws.com",
            "https://ipinfo.io/ip"
        ]
        
        for service in services:
            try:
                response = requests.get(service, timeout=5)
                if response.status_code == 200:
                    ip = response.text.strip()
                    print(f"✅ Detected current IP: {ip}")
                    return ip
            except:
                continue
                
        print("❌ Could not detect current IP address")
        return None
        
    except Exception as e:
        print(f"❌ Error detecting IP: {e}")
        return None

def deploy_with_ips(environment="dev"):
    """Deploy CDK stack with IP restrictions"""
    
    # Get current IP
    current_ip = get_current_ip()
    if not current_ip:
        print("❌ Cannot deploy without detecting current IP")
        return False
    
    # Define allowed IPs
    allowed_ips = [
        f"{current_ip}/32",  # Current IP with /32 CIDR
        "3.96.41.45/32"      # Specified IP address
    ]
    
    print(f"🔒 Configuring access for IPs:")
    for i, ip in enumerate(allowed_ips, 1):
        print(f"   {i}. {ip}")
    
    # Prepare CDK context
    context_args = []
    # Pass IPs as separate context values
    for i, ip in enumerate(allowed_ips):
        context_args.extend(["-c", f"allowed_ip_{i}={ip}"])
    context_args.extend(["-c", f"allowed_ips_count={len(allowed_ips)}"])
    context_args.extend(["-c", f"environment={environment}"])
    
    # Build CDK deploy command
    deploy_cmd = [
        "cdk", "deploy", 
        f"FotoShr-{environment}",
        "--require-approval", "never",
        "--profile", "handsondev"
    ] + context_args
    
    print(f"🚀 Deploying FotoShr-{environment} stack...")
    print(f"📝 Command: {' '.join(deploy_cmd)}")
    
    try:
        # Run CDK deploy
        result = subprocess.run(deploy_cmd, check=True, capture_output=True, text=True)
        print("✅ Deployment successful!")
        print(result.stdout)
        return True
        
    except subprocess.CalledProcessError as e:
        print(f"❌ Deployment failed!")
        print(f"Error: {e.stderr}")
        return False

def main():
    """Main deployment function"""
    environment = sys.argv[1] if len(sys.argv) > 1 else "dev"
    
    print(f"🎯 FotoShr Deployment Script")
    print(f"📦 Environment: {environment}")
    print(f"🔐 Implementing IP-based access control")
    print("-" * 50)
    
    success = deploy_with_ips(environment)
    if success:
        print("\n🎉 Deployment completed successfully!")
        print("🌐 Your application is now accessible only from authorized IPs")
    else:
        print("\n💥 Deployment failed!")
        sys.exit(1)

if __name__ == "__main__":
    main()