"""Package only the blog account modules in the Vercel project root."""
from pathlib import Path
import sys

source = Path(__file__).resolve().parent / "app"
target = source.parents[1] / "gellow-blogpage" / "blog_auth"
for name in ("db.py", "turso.py", "responses.py", "routes/auth.py", "services/auth.py", "services/rbac.py",
             "services/editor.py", "templates/editor.html", "services/notes.py", "templates/private_notes.html", "services/oauth.py", "services/admin.py", "templates/blog_admin.html"):
    dest = target / name
    content = (source / name).read_text(encoding="utf8")
    if "--check" in sys.argv:
        if dest.read_text(encoding="utf8") != content:
            raise SystemExit(f"Outdated blog module: {name}")
    else:
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(content, encoding="utf8")
