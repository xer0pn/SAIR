#!/bin/bash
# Move to the directory where this script is located
cd "$(dirname "$0")"

echo "=========================================="
echo "    🚀 Starting SAIR Smart System"
echo "=========================================="

# Check if Python is installed
if ! command -v python3 &> /dev/null
then
    echo "❌ Python 3 is not installed. Please install it first."
    exit
fi

# Run the launcher
python3 launcher.py
