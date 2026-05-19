import hmac
import os
import re
import shutil
from datetime import datetime
from functools import wraps

import frontmatter
import markdown
from flask import (Flask, abort, flash, redirect, render_template, request,
                   session, url_for)

import config

app = Flask(__name__)
app.secret_key = config.SECRET_KEY

os.makedirs(config.DRAFTS_DIR, exist_ok=True)
os.makedirs(config.PUBLISHED_DIR, exist_ok=True)

MD_EXTENSIONS = ["fenced_code", "tables", "nl2br", "toc", "attr_list"]


# ── Helpers ────────────────────────────────────────────────────────────────────

def slugify(text: str) -> str:
    text = text.lower().strip()
    text = re.sub(r"[^\w\s-]", "", text)
    text = re.sub(r"[\s_-]+", "-", text)
    return text.strip("-")


def unique_slug(base: str) -> str:
    slug = base
    i = 1
    while (os.path.exists(os.path.join(config.DRAFTS_DIR, f"{slug}.md")) or
           os.path.exists(os.path.join(config.PUBLISHED_DIR, f"{slug}.md"))):
        slug = f"{base}-{i}"
        i += 1
    return slug


def load_post(directory: str, slug: str):
    path = os.path.join(directory, f"{slug}.md")
    if not os.path.exists(path):
        return None
    post = frontmatter.load(path)
    post.metadata["slug"] = slug
    post.metadata["content_html"] = markdown.markdown(
        post.content, extensions=MD_EXTENSIONS
    )
    return post


def list_posts(directory: str) -> list:
    posts = []
    if not os.path.isdir(directory):
        return posts
    for filename in sorted(os.listdir(directory), reverse=True):
        if filename.endswith(".md"):
            slug = filename[:-3]
            path = os.path.join(directory, filename)
            post = frontmatter.load(path)
            post.metadata["slug"] = slug
            posts.append(post)
    return posts


def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if not session.get("logged_in"):
            return redirect(url_for("admin_login"))
        return f(*args, **kwargs)
    return decorated


def _locate_post(slug: str):
    """Return (path, status) for a slug across both directories."""
    draft_path = os.path.join(config.DRAFTS_DIR, f"{slug}.md")
    pub_path = os.path.join(config.PUBLISHED_DIR, f"{slug}.md")
    if os.path.exists(draft_path):
        return draft_path, "draft"
    if os.path.exists(pub_path):
        return pub_path, "published"
    return None, None


# ── Public routes ──────────────────────────────────────────────────────────────

@app.route("/")
def index():
    posts = list_posts(config.PUBLISHED_DIR)
    return render_template("index.html", posts=posts, site=config)


@app.route("/post/<slug>")
def view_post(slug: str):
    post = load_post(config.PUBLISHED_DIR, slug)
    if not post:
        abort(404)
    return render_template("post.html", post=post, site=config)


# ── Admin: auth ────────────────────────────────────────────────────────────────

@app.route("/admin/login", methods=["GET", "POST"])
def admin_login():
    if session.get("logged_in"):
        return redirect(url_for("admin_dashboard"))
    error = None
    if request.method == "POST":
        username_ok = hmac.compare_digest(
            request.form.get("username", ""), config.ADMIN_USERNAME
        )
        password_ok = hmac.compare_digest(
            request.form.get("password", ""), config.ADMIN_PASSWORD
        )
        if username_ok and password_ok:
            session["logged_in"] = True
            return redirect(url_for("admin_dashboard"))
        error = "Invalid credentials."
    return render_template("admin/login.html", error=error, site=config)


@app.route("/admin/logout")
def admin_logout():
    session.clear()
    flash("Logged out.")
    return redirect(url_for("index"))


# ── Admin: dashboard ───────────────────────────────────────────────────────────

@app.route("/admin")
@login_required
def admin_dashboard():
    drafts = list_posts(config.DRAFTS_DIR)
    published = list_posts(config.PUBLISHED_DIR)
    return render_template(
        "admin/dashboard.html", drafts=drafts, published=published, site=config
    )


# ── Admin: editor ──────────────────────────────────────────────────────────────

@app.route("/admin/new", methods=["GET", "POST"])
@login_required
def admin_new():
    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "")
        if not title:
            flash("Title is required.")
            return render_template(
                "admin/editor.html", post=None, site=config,
                form_title=title, form_content=content
            )
        slug = unique_slug(slugify(title))
        post = frontmatter.Post(
            content,
            title=title,
            date=datetime.now().strftime("%Y-%m-%d"),
        )
        frontmatter.dump(post, os.path.join(config.DRAFTS_DIR, f"{slug}.md"))
        flash(f'Draft "{title}" saved.')
        return redirect(url_for("admin_dashboard"))
    return render_template(
        "admin/editor.html", post=None, site=config, form_title="", form_content=""
    )


@app.route("/admin/edit/<slug>", methods=["GET", "POST"])
@login_required
def admin_edit(slug: str):
    post_path, status = _locate_post(slug)
    if not post_path:
        abort(404)
    post = frontmatter.load(post_path)
    post.metadata["slug"] = slug

    if request.method == "POST":
        title = request.form.get("title", "").strip()
        content = request.form.get("content", "")
        if not title:
            flash("Title is required.")
            return render_template(
                "admin/editor.html", post=post, site=config,
                form_title=title, form_content=content, status=status
            )
        post["title"] = title
        post["updated"] = datetime.now().strftime("%Y-%m-%d")
        post.content = content
        frontmatter.dump(post, post_path)
        flash(f'"{title}" saved.')
        return redirect(url_for("admin_dashboard"))

    return render_template(
        "admin/editor.html", post=post, site=config,
        form_title=post.get("title", ""), form_content=post.content, status=status
    )


@app.route("/admin/preview", methods=["POST"])
@login_required
def admin_preview():
    content = request.form.get("content", "")
    return markdown.markdown(content, extensions=MD_EXTENSIONS)


# ── Admin: publish / unpublish / delete ────────────────────────────────────────

@app.route("/admin/publish/<slug>", methods=["POST"])
@login_required
def admin_publish(slug: str):
    draft_path = os.path.join(config.DRAFTS_DIR, f"{slug}.md")
    if not os.path.exists(draft_path):
        abort(404)
    post = frontmatter.load(draft_path)
    post["published_date"] = datetime.now().strftime("%Y-%m-%d")
    pub_path = os.path.join(config.PUBLISHED_DIR, f"{slug}.md")
    frontmatter.dump(post, pub_path)
    os.remove(draft_path)
    flash(f'"{post.get("title", slug)}" is now live.')
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/unpublish/<slug>", methods=["POST"])
@login_required
def admin_unpublish(slug: str):
    pub_path = os.path.join(config.PUBLISHED_DIR, f"{slug}.md")
    if not os.path.exists(pub_path):
        abort(404)
    post = frontmatter.load(pub_path)
    shutil.move(pub_path, os.path.join(config.DRAFTS_DIR, f"{slug}.md"))
    flash(f'"{post.get("title", slug)}" moved back to drafts.')
    return redirect(url_for("admin_dashboard"))


@app.route("/admin/delete/<slug>", methods=["POST"])
@login_required
def admin_delete(slug: str):
    post_path, _ = _locate_post(slug)
    if not post_path:
        abort(404)
    post = frontmatter.load(post_path)
    os.remove(post_path)
    flash(f'"{post.get("title", slug)}" deleted.')
    return redirect(url_for("admin_dashboard"))


# ── 404 handler ────────────────────────────────────────────────────────────────

@app.errorhandler(404)
def not_found(e):
    return render_template("404.html", site=config), 404


if __name__ == "__main__":
    app.run(debug=True)
