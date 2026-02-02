#!/usr/bin/env python3
"""
SAIR - Smart Accident Identification and Response System
Main entry point for the application.
"""

import argparse
import os
import sys
import threading
import yaml

# Add project root to path
PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, PROJECT_ROOT)

from core.video_source import create_video_source
from core.hardware_output import create_hardware_output
from core.database import create_database
from engine.sair_engine import SAIREngine


def load_config(config_path: str) -> dict:
    """Load configuration from YAML file."""
    with open(config_path, 'r') as f:
        return yaml.safe_load(f)


def run_dashboard(config: dict):
    """Run the dashboard server in a separate thread."""
    from dashboard.app import run_server
    dashboard_config = config.get('dashboard', {})
    run_server(
        host=dashboard_config.get('host', '0.0.0.0'),
        port=dashboard_config.get('port', 8000)
    )


def main():
    parser = argparse.ArgumentParser(
        description='SAIR - Smart Accident Identification and Response System'
    )
    parser.add_argument(
        '--config', '-c',
        default=os.path.join(PROJECT_ROOT, 'config', 'config.yaml'),
        help='Path to configuration file'
    )
    parser.add_argument(
        '--source', '-s',
        choices=['webcam', 'file', 'esp32', 'youtube'],
        help='Video source type (overrides config)'
    )
    parser.add_argument(
        '--file', '-f',
        help='Video file path (for file source)'
    )
    parser.add_argument(
        '--youtube-url', '-y',
        help='YouTube video or live stream URL'
    )
    parser.add_argument(
        '--youtube-quality',
        choices=['best', 'worst', '720p', '480p', '360p'],
        default='best',
        help='YouTube video quality (default: best)'
    )
    parser.add_argument(
        '--no-display',
        action='store_true',
        help='Run without video display window'
    )
    parser.add_argument(
        '--dashboard-only',
        action='store_true',
        help='Run only the dashboard server'
    )
    parser.add_argument(
        '--no-dashboard',
        action='store_true',
        help='Run without the dashboard server'
    )
    parser.add_argument(
        '--threshold', '-t',
        type=float,
        help='Stationary threshold in seconds (overrides config)'
    )

    args = parser.parse_args()

    # Load configuration
    print(f"[SAIR] Loading config from: {args.config}")
    config = load_config(args.config)

    # Apply command-line overrides
    if args.source:
        config['video']['source'] = args.source
    if args.file:
        config['video']['file_path'] = args.file
    if args.youtube_url:
        config['video']['source'] = 'youtube'
        config['video']['youtube_url'] = args.youtube_url
    if args.youtube_quality:
        config['video']['youtube_quality'] = args.youtube_quality
    if args.threshold:
        config['detection']['stationary_threshold_seconds'] = args.threshold

    # Dashboard-only mode
    if args.dashboard_only:
        print("[SAIR] Running dashboard only...")
        run_dashboard(config)
        return

    # Start dashboard in background thread (unless disabled)
    if not args.no_dashboard:
        print("[SAIR] Starting dashboard server...")
        dashboard_thread = threading.Thread(
            target=run_dashboard,
            args=(config,),
            daemon=True
        )
        dashboard_thread.start()
        dashboard_port = config.get('dashboard', {}).get('port', 8000)
        print(f"[SAIR] Dashboard available at: http://localhost:{dashboard_port}")

    # Create components
    print("[SAIR] Initializing components...")

    video_source = create_video_source(config['video'])
    if not video_source.is_opened():
        print("[SAIR] ERROR: Failed to open video source")
        sys.exit(1)

    hardware_output = create_hardware_output(config['hardware'])
    database = create_database(config['database'])

    # Create and run engine
    engine = SAIREngine(
        video_source=video_source,
        hardware_output=hardware_output,
        database=database,
        config=config
    )

    print("\n" + "="*50)
    print("SAIR System Started")
    print("="*50)
    print("Controls:")
    print("  q - Quit")
    print("  r - Reset tracker")
    print("="*50 + "\n")

    engine.run(display=not args.no_display)


if __name__ == '__main__':
    main()
