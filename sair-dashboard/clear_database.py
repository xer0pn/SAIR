#!/usr/bin/env python3
"""
Database Cleanup Script for SAIR Dashboard
Removes all mock camera data and optionally incidents/traffic stats.
"""

import sqlite3
import os
from pathlib import Path

# Database path (relative to project root)
DB_PATH = Path(__file__).parent.parent / "sair.db"

def clear_database(clear_incidents=True, clear_traffic=True):
    """
    Clear all data from the database.
    
    Args:
        clear_incidents: If True, also clear incidents table
        clear_traffic: If True, also clear traffic_stats table
    """
    if not DB_PATH.exists():
        print(f"❌ Database not found at: {DB_PATH}")
        print("   Creating new database...")
        # Database will be created on next server start
        return
    
    print(f"📁 Database location: {DB_PATH}")
    print(f"   Size: {DB_PATH.stat().st_size / 1024:.2f} KB")
    print()
    
    # Connect to database
    conn = sqlite3.connect(str(DB_PATH))
    cursor = conn.cursor()
    
    # Count records before deletion
    print("📊 Current database state:")
    cursor.execute("SELECT COUNT(*) FROM cameras")
    camera_count = cursor.fetchone()[0]
    print(f"   Cameras: {camera_count}")
    
    cursor.execute("SELECT COUNT(*) FROM incidents")
    incident_count = cursor.fetchone()[0]
    print(f"   Incidents: {incident_count}")
    
    cursor.execute("SELECT COUNT(*) FROM traffic_stats")
    traffic_count = cursor.fetchone()[0]
    print(f"   Traffic Stats: {traffic_count}")
    print()
    
    # Confirm deletion
    response = input("⚠️  Delete all cameras? (yes/no): ").strip().lower()
    if response != 'yes':
        print("❌ Operation cancelled")
        conn.close()
        return
    
    # Delete cameras
    print("\n🗑️  Deleting cameras...")
    cursor.execute("DELETE FROM cameras")
    deleted_cameras = cursor.rowcount
    print(f"   ✓ Deleted {deleted_cameras} cameras")
    
    # Optionally delete incidents
    if clear_incidents:
        print("🗑️  Deleting incidents...")
        cursor.execute("DELETE FROM incidents")
        deleted_incidents = cursor.rowcount
        print(f"   ✓ Deleted {deleted_incidents} incidents")
    
    # Optionally delete traffic stats
    if clear_traffic:
        print("🗑️  Deleting traffic stats...")
        cursor.execute("DELETE FROM traffic_stats")
        deleted_traffic = cursor.rowcount
        print(f"   ✓ Deleted {deleted_traffic} traffic records")
    
    # Commit and close
    conn.commit()
    conn.close()
    
    print("\n✅ Database cleanup complete!")
    print("\n📋 Next steps:")
    print("   1. Start/restart the SAIR dashboard server")
    print("   2. Set up RTSP streaming for your test videos")
    print("   3. Add cameras via the dashboard UI with RTSP URLs")

if __name__ == "__main__":
    print("=" * 60)
    print("SAIR Dashboard - Database Cleanup Utility")
    print("=" * 60)
    print()
    
    clear_database(
        clear_incidents=True,  # Change to False to keep incidents
        clear_traffic=True     # Change to False to keep traffic stats
    )
