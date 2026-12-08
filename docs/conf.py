"""Sphinx configuration for the aiida-eon Org manual."""

project = "aiida-eon"
author = "Rohit Goswami"
copyright = "2026-present, Rohit Goswami"

extensions = [
    "sphinx_copybutton",
    "sphinx_design",
    "sphinx_sitemap",
]

source_suffix = {".rst": "restructuredtext"}
master_doc = "index"

copybutton_prompt_text = r"\$ |>>> |\.\.\. "
copybutton_prompt_is_regexp = True

html_theme = "shibuya"
html_extra_path = ["robots.txt", "llms.txt"]
html_show_sourcelink = False
sitemap_url_scheme = "{link}"

html_theme_options = {
    "accent_color": "teal",
    "dark_code": True,
    "globaltoc_expand_depth": 1,
    "github_url": "https://github.com/HaoZeke/aiida-eon",
    "nav_links": [
        {"title": "Elja HPC", "url": "elja"},
        {"title": "Registry", "url": "registry"},
        {"title": "eOn", "url": "https://eondocs.org", "external": True},
    ],
}

html_context = {
    "source_type": "github",
    "source_user": "HaoZeke",
    "source_repo": "aiida-eon",
    "source_version": "main",
    "source_docs_path": "/docs/orgmode/",
}


def _edit_org_source(app, pagename, templatename, context, doctree):
    docs_path = context.get("source_docs_path", "/docs/orgmode/")
    if not docs_path.endswith("/"):
        docs_path += "/"
    user = context.get("source_user", "HaoZeke")
    repo = context.get("source_repo", "aiida-eon")
    branch = context.get("source_version", "main")
    context["edit_source_url"] = (
        f"https://github.com/{user}/{repo}/blob/{branch}{docs_path}{pagename}.org"
    )
    context["page_source_suffix"] = ".org"


def setup(app):
    app.connect("html-page-context", _edit_org_source)
