import os
import sys
import yaml
from supabase import create_client, Client

# Load config
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
CONFIG_PATH = os.path.join(PROJECT_ROOT, "config", "config.yaml")

try:
    with open(CONFIG_PATH, "r") as f:
        config = yaml.safe_load(f)
except FileNotFoundError:
    print("Config not found!")
    sys.exit(1)

db_config = config.get("database", {})
if db_config.get("mode") != "supabase":
    print("Config is not set to Supabase mode.")
    sys.exit(1)

url = db_config.get("supabase_url")
key = db_config.get("supabase_key")

if not url or not key:
    print("Supabase credentials missing in config.")
    sys.exit(1)

print(f"Connecting to Supabase: {url}")
supabase: Client = create_client(url, key)

# Define camera data
camera_data = {
    "id": "CAM-CARS6",
    "name": "Test Cam - Cars6",
    "location": "Virtual Test Site",
    "status": "online",
    "latitude": 24.7136,
    "longitude": 46.6753,
    "stream_url": "rtsp://localhost:8554/camera6"
}

try:
    # Check if exists
    res = supabase.table("cameras").select("*").eq("id", camera_data["id"]).execute()
    if res.data:
        print("Camera already exists. Updating...")
        supabase.table("cameras").update(camera_data).eq("id", camera_data["id"]).execute()
    else:
        print("Inserting new camera...")
        supabase.table("cameras").insert(camera_data).execute()
    
    print("✅ Successfully added/updated camera in Supabase!")

except Exception as e:
    print(f"❌ Error: {e}")
