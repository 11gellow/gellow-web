"""Exercise Flask and the real VitePress dev proxy using disposable local data."""
from pathlib import Path
import os
import subprocess
import tempfile
import threading

from werkzeug.serving import make_server

from app import create_app
from app.public_schema import migrate_copy
from app.schema import initialize_local_scores


def main():
    blog = Path(__file__).resolve().parents[1] / "gellow-blogpage"
    with tempfile.TemporaryDirectory() as folder:
        original = Path(folder) / "source.db"
        target = Path(folder) / "public.db"
        with create_app({"DB_ENGINE": "sqlite", "DATABASE": str(original)}).app_context():
            initialize_local_scores()
        migrate_copy(original, target)
        app = create_app({"DB_ENGINE": "sqlite", "DATABASE": str(target)})
        with make_server("127.0.0.1", 0, app) as server:
            thread = threading.Thread(target=server.serve_forever, daemon=True)
            thread.start()
            try:
                subprocess.run(["node", "scripts/check-local-api.mjs"], cwd=blog,
                               env={**os.environ,
                                    "GELLOW_DEV_API_PORT": str(server.server_port)},
                               check=True, timeout=30)
            finally:
                server.shutdown()
                thread.join()


if __name__ == "__main__":
    main()
