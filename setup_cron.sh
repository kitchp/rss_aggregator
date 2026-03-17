#!/bin/bash
# Setup script for cron-based automation
# This sets up the RSS Aggregator to run every Monday at 9 AM

echo "🕐 Setting up cron job for RSS Aggregator"
echo "========================================"

# Get the current directory
CURRENT_DIR=$(pwd)
SCRIPT_PATH="$CURRENT_DIR/run_pipeline.py"

# Check if we're in the right directory
if [ ! -f "run_pipeline.py" ]; then
    echo "❌ Error: run_pipeline.py not found"
    echo "   Please run this script from the RSS Aggregator directory"
    exit 1
fi

# Create the cron job entry
CRON_ENTRY="0 9 * * 1 cd $CURRENT_DIR && python $SCRIPT_PATH >> $CURRENT_DIR/pipeline.log 2>&1"

# Add to crontab
(crontab -l 2>/dev/null; echo "$CRON_ENTRY") | crontab -

echo "✅ Cron job added successfully!"
echo "   The pipeline will run every Monday at 9:00 AM"
echo "   Logs will be saved to: $CURRENT_DIR/pipeline.log"
echo ""
echo "📋 To view current cron jobs:"
echo "   crontab -l"
echo ""
echo "📋 To remove the cron job:"
echo "   crontab -e"
echo "   (then delete the line with the RSS Aggregator entry)"
echo ""
echo "📋 To test the pipeline manually:"
echo "   python $SCRIPT_PATH"
