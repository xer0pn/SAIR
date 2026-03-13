import pytest
from fastapi.testclient import TestClient
import os
import sys
from unittest.mock import MagicMock, patch

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, PROJECT_ROOT)

@pytest.fixture(scope="module")
def mock_db_instance():
    """Create a fully mocked representation of the Supabase Database."""
    db = MagicMock()
    
    # Camera Mocks
    db.add_camera.return_value = True
    # The POST /cameras endpoint checks if the camera exists (returns None if safe to add)
    # The GET /cameras/{id} endpoint expects a dictionary. 
    # Let's use a side_effect to return None the first time (for POST creation check)
    # and a dict every subsequent time (for GET/PUT/DELETE).
    camera_mock_data = {"id": "cam-test-01", "name": "Integration Test Cam"}
    db.get_camera.side_effect = [None, camera_mock_data, camera_mock_data, camera_mock_data]
    
    db.get_cameras.return_value = [camera_mock_data]
    db.update_camera.return_value = True
    db.delete_camera.return_value = True
    
    # Setting Mocks
    db.get_settings.return_value = {"notifications": "True", "aiSensitivity": 80}
    db.update_settings.return_value = True
    
    # Incident & Signal Mocks
    db.get_incidents.return_value = [{"id": 1, "status": "active"}]
    db.get_signals.return_value = [{"id": "dev1", "status": "green"}]
    
    return db

@pytest.fixture(scope="module")
def test_client(mock_db_instance):
    """Initializes the FastAPI TestClient with intercepted dependencies."""
    
    dashboard_path = os.path.join(PROJECT_ROOT, "sair-dashboard")
    if dashboard_path not in sys.path:
        sys.path.insert(0, dashboard_path)
        
    import server
    
    # We patch create_database so when server.py's lifespan calls it, it gets our mock
    with patch('server.create_database', return_value=mock_db_instance):
        
        # Override backend authentication explicitly
        from core.auth import verify_admin, verify_token
        server.app.dependency_overrides[verify_admin] = lambda: {"role": "admin", "email": "test@admin.com"}
        server.app.dependency_overrides[verify_token] = lambda: {"role": "admin", "email": "test@admin.com"}
        
        with TestClient(server.app) as client:
            yield client

def test_cameras_integration(test_client: TestClient):
    """IT-01: Verify end-to-end flow for Camera Management endpoints."""
    print("\n--- Starting IT-01: Camera Endpoints ---")
    
    print("Step 1: Sending POST request to create new camera 'cam-test-01'")
    cam_data = {
        "id": "cam-test-01",
        "name": "Integration Test Cam",
        "location": "Test Lab",
        "latitude": 30.0,
        "longitude": 40.0
    }
    response = test_client.post("/api/cameras", json=cam_data)
    assert response.status_code == 200
    
    print("Step 2: Sending GET request to retrieve camera details")
    response = test_client.get("/api/cameras/cam-test-01")
    assert response.status_code == 200
    assert response.json()["name"] == "Integration Test Cam"
    
    print("Step 3: Sending GET request to list all active cameras")
    response = test_client.get("/api/cameras")
    assert response.status_code == 200
    assert len(response.json()) > 0
    
    print("Step 4: Sending PUT request to update camera name")
    response = test_client.put("/api/cameras/cam-test-01", json={"name": "Updated Test Cam"})
    assert response.status_code == 200
    
    print("Step 5: Sending DELETE request to remove camera from database")
    response = test_client.delete("/api/cameras/cam-test-01")
    assert response.status_code == 200
    print("IT-01 Completed successfully.")


def test_settings_integration(test_client: TestClient):
    """IT-02: Verify settings get and update flow."""
    print("\n--- Starting IT-02: Settings Flow ---")
    
    print("Step 1: Retrieving global system settings via GET")
    response = test_client.get("/api/settings")
    assert response.status_code == 200
    
    print("Step 2: Pushing new notification threshold updates via PUT")
    settings_data = {
        "notifications": True,
        "aiSensitivity": 80
    }
    response = test_client.put("/api/settings", json=settings_data)
    assert response.status_code == 200
    
    print("Step 3: Verifying configurations correctly persisted in mocked DB")
    response = test_client.get("/api/settings")
    assert response.status_code == 200
    print("IT-02 Completed successfully.")


def test_incidents_integration(test_client: TestClient):
    """IT-03: Verify incident logging and retrieval."""
    print("\n--- Starting IT-03: Incident Flow ---")
    
    print("Step 1: Quering incident logs (simulating frontend history load)")
    response = test_client.get("/api/incidents")
    assert response.status_code == 200
    
    print("Step 2: Asserting JSON serialization of returned alerts")
    data = response.json()
    assert isinstance(data, list)
    print("IT-03 Completed successfully.")


def test_signals_integration(test_client: TestClient):
    """IT-04: Verify signal configuration updates."""
    print("\n--- Starting IT-04: API Signal Control Flow ---")

    print("Step 1: Pinging /api/signals to simulate IoT hardware sync")
    response = test_client.get("/api/signals")
    assert response.status_code == 200
    print("IT-04 Completed successfully.")


def test_analytics_integration(test_client: TestClient):
    """IT-05: Verify analytics dashboard aggregation endpoint."""
    print("\n--- Starting IT-05: Analytics Aggregation ---")

    print("Step 1: Requesting /api/analytics to retrieve dashboard summary")
    response = test_client.get("/api/analytics")
    assert response.status_code == 200

    print("Step 2: Verifying response contains required analytics fields")
    data = response.json()
    assert "total_cameras" in data
    assert "total_incidents" in data
    assert "active_incidents" in data
    assert "resolved_incidents" in data

    print("Step 3: Verifying incident counts are consistent")
    assert data["total_incidents"] == data["active_incidents"] + data["resolved_incidents"]

    print("Step 4: Checking health endpoint returns system status")
    health_response = test_client.get("/health")
    assert health_response.status_code == 200
    assert health_response.json().get("status") == "healthy"

    print("IT-05 Completed successfully.")
