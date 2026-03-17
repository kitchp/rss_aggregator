#!/usr/bin/env python3
"""
Streamlined RSS Aggregator Pipeline
Runs the complete workflow without manual token updates
"""

import os
import subprocess
import sys
from datetime import datetime

def run_command(command, description):
    """Run a command and handle errors."""
    print(f"\n{'='*60}")
    print(f"🔄 {description}")
    print(f"Command: {command}")
    print(f"{'='*60}")
    
    try:
        result = subprocess.run(command, shell=True, check=True, capture_output=True, text=True)
        print(f"✅ {description} completed successfully")
        if result.stdout:
            print("Output:", result.stdout)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ {description} failed")
        print(f"Error: {e.stderr}")
        return False

def main():
    """Run the complete RSS aggregator pipeline."""
    print("🚀 RSS Aggregator Pipeline")
    print("=" * 60)
    print(f"Started at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    # Check if we're in the right directory
    if not os.path.exists('gmail_auth.py'):
        print("❌ Error: gmail_auth.py not found. Please run this script from the RSS Aggregator directory.")
        sys.exit(1)
    
    # Test authentication first
    print("\n🔐 Testing Gmail authentication...")
    if not run_command("python test_auth.py", "Authentication test"):
        print("❌ Authentication test failed. Please check your Gmail setup.")
        sys.exit(1)
    
    # Define the pipeline steps
    steps = [
        {
            "command": "source ./venv/bin/activate && DATE_RANGE=last-week python a_new_email_connection.py",
            "description": "Step 1: Get last week's emails"
        },
        {
            "command": "source ./venv/bin/activate && python b_new_process_emails.py",
            "description": "Step 2: Process emails and extract sponsors"
        },
        {
            "command": "source ./venv/bin/activate && DATE_RANGE=last-week python c_export_data.py",
            "description": "Step 3: Export data into processing friendly format"
        },
        {
            "command": "source ./venv/bin/activate && python d_brand_summary_builder.py",
            "description": "Step 4: Build summary of brands"
        },
        {
            "command": "source ./venv/bin/activate && python e_summary_refinement.py",
            "description": "Step 5: Refine brands summary in context"
        },
        {
            "command": "source ./venv/bin/activate && python f_summary_consolidation.py",
            "description": "Step 6: Consolidate summaries of brands"
        },
        {
            "command": "source ./venv/bin/activate && python g_final_summary.py",
            "description": "Step 7: Create final summary of brands"
        },
        {
            "command": "source ./venv/bin/activate && python h_pdf_data_prep.py",
            "description": "Step 8: Prepare data for PDF"
        },
        {
            "command": "source ./venv/bin/activate && python j_excel_gen.py",
            "description": "Step 9: Prepare data for Excel"
        },
        {
            "command": "source ./venv/bin/activate && python k_send_email.py",
            "description": "Step 10: Send automated email"
        }
    ]
    
    # Run each step
    failed_steps = []
    for i, step in enumerate(steps, 1):
        print(f"\n📋 Running Step {i}/10: {step['description']}")
        if not run_command(step['command'], step['description']):
            failed_steps.append(i)
            print(f"⚠️  Step {i} failed, but continuing with remaining steps...")
    
    # Summary
    print(f"\n{'='*60}")
    print("📊 Pipeline Summary")
    print(f"{'='*60}")
    print(f"Completed at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    if failed_steps:
        print(f"❌ Failed steps: {', '.join(map(str, failed_steps))}")
        print("   Please check the error messages above and retry failed steps manually.")
        sys.exit(1)
    else:
        print("✅ All steps completed successfully!")
        print("🎉 RSS Aggregator pipeline finished successfully!")
        print("   Check your email for the report.")

if __name__ == "__main__":
    main()

