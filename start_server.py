#!/usr/bin/env python3
"""
Simple LangGraph API Server

A minimal script to start the LangGraph API server directly using uvicorn.
pip install --upgrade "langgraph-cli[inmem]"
"""

import os
import sys
import json
from pathlib import Path

# ⚠️ CRITICAL: Set environment variables BEFORE any langgraph imports
# These must be set at module level, not in a function
os.environ.setdefault("DATABASE_URI", ":memory:")
os.environ.setdefault("REDIS_URI", "fake")
os.environ.setdefault("MIGRATIONS_PATH", "__inmem")
os.environ.setdefault("LANGGRAPH_RUNTIME_EDITION", "inmem")
os.environ.setdefault("ALLOW_PRIVATE_NETWORK", "true")
os.environ.setdefault("LANGGRAPH_UI_BUNDLER", "true")
os.environ.setdefault("LANGSMITH_LANGGRAPH_API_VARIANT", "local_dev")
os.environ.setdefault("LANGGRAPH_DISABLE_FILE_PERSISTENCE", "false")
os.environ.setdefault("LANGGRAPH_ALLOW_BLOCKING", "true")
os.environ.setdefault("LANGGRAPH_API_URL", "http://localhost:2025")
os.environ.setdefault("LANGGRAPH_DEFAULT_RECURSION_LIMIT", "200")
os.environ.setdefault("N_JOBS_PER_WORKER", "1")

def setup_environment():
    """Setup required environment variables and load graphs config"""
    # Add src to Python path
    src_path = Path(__file__).parent / "src"
    if src_path.exists():
        sys.path.insert(0, str(src_path))

    # Load graphs from graph.json
    config_path = Path(__file__).parent / "graph.json"
    graphs = {}

    if config_path.exists():
        with open(config_path, 'r', encoding='utf-8') as f:
            config = json.load(f)
            graphs = config.get("graphs", {})

    # Set graphs configuration
    os.environ["LANGSERVE_GRAPHS"] = json.dumps(graphs) if graphs else "{}"

    # Load .env file if exists
    env_file = Path(__file__).parent / ".env"
    if env_file.exists():
        try:
            from dotenv import load_dotenv
            load_dotenv(env_file)
            print(f"✅ Loaded environment from .env")
        except ImportError:
            print("⚠️  python-dotenv not installed, skipping .env file")

def main():
    """Start the server"""
    print("🚀 Starting Simple LangGraph API Server...")

    # Setup environment BEFORE any imports
    setup_environment()

    # Print server information
    print("\n" + "="*60)
    print("📍 Server URL: http://localhost:2025")
    print("📚 API Documentation: http://localhost:2025/docs")
    print("🎨 Studio UI: http://localhost:2025/ui")
    print("💚 Health Check: http://localhost:2025/ok")
    print("="*60 + "\n")

    try:
        # Import uvicorn after environment setup
        import uvicorn

        # Start the server directly
        # Note: reload=False to avoid re-importing before env vars are set
        uvicorn.run(
            "langgraph_api.server:app",
            host="0.0.0.0",
            port=2025,
            reload=False,  # Changed from True to False to avoid import issues
            access_log=False,
            log_config={
                "version": 1,
                "disable_existing_loggers": False,
                "formatters": {
                    "default": {
                        "format": "%(asctime)s - %(name)s - %(levelname)s - %(message)s",
                    }
                },
                "handlers": {
                    "default": {
                        "formatter": "default",
                        "class": "logging.StreamHandler",
                        "stream": "ext://sys.stdout",
                    }
                },
                "root": {
                    "level": "INFO",
                    "handlers": ["default"],
                },
                "loggers": {
                    "uvicorn": {"level": "INFO"},
                    "uvicorn.error": {"level": "INFO"},
                    "uvicorn.access": {"level": "WARNING"},
                }
            }
        )
    except KeyboardInterrupt:
        print("\n🛑 Server stopped by user")
    except Exception as e:
        print(f"❌ Server failed to start: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
