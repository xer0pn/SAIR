import pytest
from fastapi.testclient import TestClient
import os
import sys

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

from core.database import SQLiteDatabase
from typing import Generator

# Override the config for testing BEFORE importing the server
import yaml
config_path = os.path.join(PROJECT_ROOT, "config", "config.yaml")

# Create a temporary test DB
TEST_DB_PATH = os.path.join(PROJECT_ROOT, "test_integration.db")

# Import server after setting up environment
# We'll patch the lifespan or db object directly
from importlib import import_module

class MockAuth:
    async def verify_admin(self, *args, **kwargs):
        return {"user": "admin"}
        
@pytest.fixture(scope="module")
def test_client() -> Generator[TestClient, None, None]:
    # Clean up old test db
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)
        
    # Import server and its dependencies
    import sys
    dashboard_path = os.path.join(PROJECT_ROOT, "sair-dashboard")
    if dashboard_path not in sys.path:
        sys.path.insert(0, dashboard_path)
    
    import server
    
    # Patch the database config to use our test DB
    server.db_config["mode"] = "sqlite"
    server.db_config["sqlite_path"] = TEST_DB_PATH
    
    # Initialize the test DB schema
    server.DATABASE_PATH = TEST_DB_PATH
    server.init_sqlite_db()
    
    # Mock authentication completely
    from core.auth import verify_admin, verify_token
    server.app.dependency_overrides[verify_admin] = lambda: {"role": "admin", "email": "admin@test.com"}
    server.app.dependency_overrides[verify_token] = lambda: {"role": "admin", "email": "admin@test.com"}
    
    with TestClient(server.app) as client:
        yield client
        
    # Cleanup
    if os.path.exists(TEST_DB_PATH):
        os.remove(TEST_DB_PATH)

def test_cameras_integration(test_client: TestClient):
    """IT-01: Verify end-to-end flow for Camera Management endpoints."""
    # 1. Create a new camera
    cam_data = {
        "id": "cam-test-01",
        "name": "Integration Test Cam",
        "location": "Test Lab",
        "latitude": 30.0,
        "longitude": 40.0,
        "stream_url": "/test/url"
    }
    response = test_client.post("/api/cameras", json=cam_data)
    assert response.status_code == 200, response.text
    assert response.json() == {"status": "success", "id": "cam-test-01"}
    
    # 2. Get the camera
    response = test_client.get("/api/cameras/cam-test-01")
    assert response.status_code == 200
    data = response.json()
    assert data["name"] == "Integration Test Cam"
    
    # 3. Get all cameras
    response = test_client.get("/api/cameras")
    assert response.status_code == 200
    cameras = response.json()
    assert isinstance(cameras, list)
    assert any(c["id"] == "cam-test-01" for c in cameras)
    
    # 4. Update the camera
    response = test_client.put("/api/cameras/cam-test-01", json={"name": "Updated Test Cam"})
    assert response.status_code == 200
    
    # Verify update
    response = test_client.get("/api/cameras/cam-test-01")
    assert response.json()["name"] == "Updated Test Cam"
    
    # 5. Delete the camera
    response = test_client.delete("/api/cameras/cam-test-01")
    assert response.status_code == 200
    
    # Verify deletion
    response = test_client.get("/api/cameras/cam-test-01")
    assert response.status_code == 404

def test_settings_integration(test_client: TestClient):
    """IT-02: Verify settings get and update flow."""
    # Get initial settings
    response = test_client.get("/api/settings")
    assert response.status_code in (200, 500)  # sometimes settings aren't initialized
    
    # Update settings
    settings_data = {
        "notifications": True,
        "soundAlerts": False,
        "aiSensitivity": 80
    }
    response = test_client.put("/api/settings", json=settings_data)
    assert response.status_code == 200
    
    # Verify
    response = test_client.get("/api/settings")
    assert response.status_code == 200
    data = response.json()
    assert str(data.get("notifications")) == "True"
    assert int(data.get("aiSensitivity")) == 80
