import os

def resolve_rtsp_url(url: str) -> str:
    """
    Resolve the RTSP URL for the current environment.
    Inside Docker, 'localhost' or '127.0.0.1' in the URL must be replaced 
    with the service name (e.g., 'mediamtx') to allow inter-container communication.
    
    Args:
        url: The original RTSP URL (from database or config)
        
    Returns:
        The resolved URL for the current environment.
    """
    if not url or not isinstance(url, str):
        return url
        
    rtsp_host = os.environ.get("RTSP_HOST", "localhost")
    if rtsp_host == "localhost":
        return url
        
    # Replace localhost/127.0.0.1 with the configured RTSP host (e.g. 'mediamtx')
    resolved = url.replace("localhost", rtsp_host).replace("127.0.0.1", rtsp_host)
    return resolved
