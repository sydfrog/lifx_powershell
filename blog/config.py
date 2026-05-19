import os

# ── Site identity ──────────────────────────────────────────────────────────────
SITE_TITLE = "My Blog"
SITE_DESCRIPTION = "Thoughts, ideas, and articles."
SITE_AUTHOR = "Your Name"

# ── Security ───────────────────────────────────────────────────────────────────
# Override all three via environment variables before deploying.
SECRET_KEY = os.environ.get("SECRET_KEY", "dev-secret-change-me")
ADMIN_USERNAME = os.environ.get("ADMIN_USERNAME", "admin")
ADMIN_PASSWORD = os.environ.get("ADMIN_PASSWORD", "changeme")

# ── Storage ────────────────────────────────────────────────────────────────────
POSTS_DIR = os.path.join(os.path.dirname(__file__), "posts")
DRAFTS_DIR = os.path.join(POSTS_DIR, "drafts")
PUBLISHED_DIR = os.path.join(POSTS_DIR, "published")

# ── Theme ──────────────────────────────────────────────────────────────────────
# Change any of these to customise the look of the public-facing blog.
THEME = {
    "primary_color": "#2563eb",
    "accent_color": "#1d4ed8",
    "text_color": "#1f2937",
    "muted_color": "#6b7280",
    "background_color": "#ffffff",
    "surface_color": "#f9fafb",
    "border_color": "#e5e7eb",
    "font_body": "'Georgia', 'Times New Roman', serif",
    "font_ui": "'Inter', 'Helvetica Neue', Arial, sans-serif",
    "max_width": "740px",
}
