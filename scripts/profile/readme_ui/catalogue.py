"""The catalogue: every component in every variant and motion preset, with realistic, long and missing-field content.

It is for review, not for publishing. ``catalogue_entries()`` returns one entry per state, each with the page it belongs
to and a note on what the state shows, so the gallery can present every state on its own. The tests check that every
component, variant and animation appears at least once.
"""

from __future__ import annotations

from .examples import synthetic_weeks

# A plain diamond, used as a stand-in mark wherever a logo would go. It is not any organisation's logo.
STAND_IN_MARK = "M12 2 L22 12 L12 22 L2 12 Z"

PAGES = (
    ("identity", "Identity and navigation", "profile-hero, section-navigation, link-row, image-row"),
    ("structure", "Structure and text", "section headers, paragraphs, disclosures, tables, separators, footers"),
    ("story", "Experience, projects and achievements", "timeline, experience cards, flows, project cards, awards"),
    ("facts", "Education, statistics, skills and open source", "education, certifications, metrics, charts, skills"),
)

REALISTIC_HERO = {
    "name": "Ada Example",
    "headline": "Software engineer building reliable data tools",
    "summary": "I write data pipelines, small web tools and the tests that keep them honest.",
    "status": "Open to collaboration",
    "chips": ["Python", "SQL", "Testing"],
}
LONG_HERO = {
    "name": "Ada Example Montgomery-Hughes",
    "headline": "Computer vision and data engineering researcher building evaluation tools for applied machine "
                "learning teams",
    "summary": "I design evaluation suites for vision models, write the data pipelines that feed them, and publish "
               "the results with the code so other teams can reproduce every number I report.",
    "status": "Available for research collaborations in 2027",
    "chips": ["Computer vision", "Evaluation", "Python", "PyTorch", "Data pipelines", "Reproducibility"],
}
MISSING_HERO = {
    "name": "Sam Example",
    "headline": "Designer and front-end developer",
    "summary": "I build interfaces that stay readable on every screen.",
}

NAVIGATION = {"items": [
    {"label": "About", "anchor": "about"},
    {"label": "Experience", "anchor": "experience"},
    {"label": "Projects", "anchor": "projects"},
    {"label": "Skills", "anchor": "skills"},
    {"label": "Education", "anchor": "education"},
    {"label": "Contact", "anchor": "contact"},
]}

LINKS = {"items": [{"label": "GitHub", "url": "https://github.com/example"},
                   {"label": "Website", "url": "https://example.com"}]}

IMAGES = {"items": [
    {"alt": "Build status badge", "light": "badges/build.svg",
     "dark": "badges/build-dark.svg", "href": "https://example.com/ci"},
    {"alt": "Coverage badge", "light": "badges/coverage.svg"},
]}

TIMELINE_BASE = [
    {"period": "2023 to present", "role": "Data Engineer", "organisation": "Example Labs"},
    {"period": "2021 to 2023", "role": "Analyst", "organisation": "Sample Works",
     "summary": "Built the first reporting pipeline."},
    {"period": "2020", "role": "Intern", "organisation": "Demo Group"},
]
TIMELINE_LONG = [{"period": "2025 to present", "role": "Principal Evaluation Engineer",
                  "organisation": "Example Research Laboratories",
                  "summary": "Leads the team that scores vision models on every release, and owns the benchmark "
                             "definitions the rest of the company relies on."}]
TIMELINE_LONG += [{"period": "%d to %d" % (2024 - i, 2025 - i), "role": "Engineer %d" % (i + 1),
                   "organisation": "Organisation %d" % (i + 1)} for i in range(7)]

EXPERIENCE_REALISTIC = {
    "role": "Data Engineer",
    "organisation": "Example Labs",
    "period": "2023 to present",
    "location": "Remote",
    "summary": "Owns the ingestion pipelines behind the analytics platform, from raw files to reporting tables.",
    "logo": STAND_IN_MARK,
    "highlights": ["Cut the nightly load from four hours to thirty-five minutes",
                   "Wrote the schema contract three teams now share"],
    "skills": ["Python", "SQL", "Airflow", "dbt"],
}
EXPERIENCE_LONG = {
    "role": "Senior Machine Learning Data Engineer and Evaluation Lead",
    "organisation": "Example Research Laboratories, Platform Group",
    "period": "2024 to present",
    "location": "Hybrid, London",
    "summary": "Designs the evaluation harness that every model release passes through, maintains the data contracts "
               "behind it, and mentors three engineers who now run the nightly benchmark jobs on their own.",
    "logo": STAND_IN_MARK,
    "highlights": ["Reduced evaluation time per model from nine hours to under two",
                   "Introduced versioned benchmark definitions adopted by four product teams",
                   "Caught a labelling defect that had inflated accuracy by two points for a quarter",
                   "Published the methodology so partner teams can reproduce every reported figure"],
    "skills": ["Python", "SQL", "Airflow", "dbt", "PyTorch", "Kubernetes", "Terraform", "Grafana"],
}
EXPERIENCE_MISSING = {
    "role": "Analyst",
    "organisation": "Sample Works",
    "period": "2021 to 2023",
    "summary": "Built the first reporting pipeline.",
}

FLOW_REALISTIC = {
    "title": "Data flow",
    "steps": [{"label": "Ingest", "detail": "Pull raw files nightly"},
              {"label": "Validate", "detail": "Reject malformed rows"},
              {"label": "Transform", "detail": "Apply the shared schema"},
              {"label": "Publish", "detail": "Write the reporting tables"}],
    "loop": {"from": 4, "to": 2},
}
FLOW_LONG = {
    "title": "Evaluation pipeline",
    "steps": [{"label": "Collect", "detail": "Pull device logs every hour"},
              {"label": "Clean", "detail": "Drop malformed and duplicate rows"},
              {"label": "Label", "detail": "Attach reviewer decisions from the queue"},
              {"label": "Split", "detail": "Hold out one fifth of each month"},
              {"label": "Evaluate", "detail": "Score each model on every split"},
              {"label": "Publish", "detail": "Write the tables and the methodology note"}],
    "loop": {"from": 5, "to": 3},
}
FLOW_MINIMAL = {"title": "Two steps", "steps": [{"label": "Ask"}, {"label": "Answer"}]}

PROJECT_REALISTIC = {
    "name": "example-tool",
    "summary": "Command-line helper that validates and tidies CSV files before they reach a warehouse.",
    "status": "Open source",
    "logo": STAND_IN_MARK,
    "metrics": [{"value": "3", "label": "Platforms tested"}, {"value": "96%", "label": "Line coverage"},
                {"value": "1.2k", "label": "Weekly runs"}],
    "facts": ["Released as a Python package", "Tested on three platforms"],
    "stack": ["Python", "pytest", "Typer"],
}
PROJECT_LONG = {
    "name": "evaluation-harness-for-long-running-benchmarks",
    "summary": "Runs each benchmark on pinned data snapshots, records every seed and library version, and refuses to "
               "publish a score that cannot be reproduced from the stored run.",
    "status": "Research prototype",
    "logo": STAND_IN_MARK,
    "metrics": [{"value": "12M", "label": "Rows scored per run"}, {"value": "41", "label": "Models compared"},
                {"value": "0", "label": "Unreproducible scores"}],
    "facts": ["Every run stores its seed, data hash and library versions",
              "Nightly jobs retry failed shards without rerunning finished ones",
              "Reports link each figure to the run that produced it",
              "Reviewed by two external groups before the first release"],
    "stack": ["Python", "DuckDB", "Parquet", "Airflow", "pytest", "Docker", "Grafana"],
}
PROJECT_MISSING = {"name": "scratch-notes", "summary": "Private notes tool, not yet released."}

ACHIEVEMENTS = {"items": [
    {"title": "Example Hackathon, first place", "issuer": "Example Community", "year": "2024",
     "detail": "Team of three, two-day build"},
    {"title": "Dean's list", "issuer": "Example University", "year": "2021"},
    {"title": "Speaker, regional data meetup"},
]}

EDUCATION_REALISTIC = {"items": [
    {"institution": "Example University", "degree": "BSc Computer Science", "period": "2017 to 2020",
     "detail": "Dean's list, two years"},
    {"institution": "Sample Institute of Technology", "degree": "Diploma in Electronics", "period": "2014 to 2017"},
]}
EDUCATION_MISSING = {"items": [{"institution": "Demo College", "degree": "Certificate in Data Analysis",
                                "period": "2022"}]}

CERTIFICATIONS = {"items": [
    {"name": "Example Cloud Practitioner", "issuer": "Example Cloud", "year": "2025",
     "url": "https://example.com/credentials/cloud"},
    {"name": "Applied Statistics", "issuer": "Example Academy", "year": "2023",
     "url": "https://example.com/credentials/statistics"},
    {"name": "Secure Coding Fundamentals", "issuer": "Demo Training"},
]}
CERTIFICATIONS_MISSING = {"items": [{"name": "Workshop attendance", "issuer": "Demo Conference"}]}

METRICS_FOUR = {"metrics": [{"value": "12", "label": "Projects shipped"}, {"value": "4", "label": "Packages published"},
                            {"value": "1,840", "label": "Tests written"}, {"value": "3", "label": "Talks given"}]}
METRICS_SIX = {"metrics": [{"value": "12", "label": "Projects shipped"}, {"value": "4", "label": "Packages"},
                           {"value": "1,840", "label": "Tests written"}, {"value": "3", "label": "Talks given"},
                           {"value": "27", "label": "Reviews"}, {"value": "2.1k", "label": "Commits"}]}

CHART_REALISTIC = [3, 5, 4, 7, 9, 6, 8, 10, 12, 9, 7, 11, 14, 13, 10, 8, 6, 9, 12, 15, 11, 9, 7, 10, 13, 8]
CHART_LONG = [(i * 7 + 3) % 17 for i in range(52)]

LANGUAGES_REALISTIC = {"languages": [{"name": "Python", "share": 60}, {"name": "SQL", "share": 25},
                                     {"name": "TypeScript", "share": 15}]}
LANGUAGES_SINGLE = {"languages": [{"name": "Python", "share": 100}]}
LANGUAGES_FIVE = {"languages": [{"name": "Python", "share": 40}, {"name": "SQL", "share": 25},
                                {"name": "TypeScript", "share": 15}, {"name": "Bash", "share": 12},
                                {"name": "Rust", "share": 8}]}

TECHNOLOGY_REALISTIC = {"groups": [{"title": "Languages", "items": ["Python", "SQL", "Bash"]},
                                   {"title": "Tools", "items": ["Git", "pytest", "Docker"]},
                                   {"title": "Platforms", "items": ["Linux", "AWS", "Kubernetes"]}]}
TECHNOLOGY_SINGLE = {"groups": [{"title": "Languages", "items": ["Python"]}]}

OPEN_SOURCE = {"items": [
    {"name": "example-tool", "url": "https://example.com/tool", "summary": "Command-line helper for tidy data files."},
    {"name": "evaluation-harness", "url": "https://example.com/harness",
     "summary": "Reproducible benchmark runs that record every seed, data hash and library version so a score "
                "can always be traced back to the run that produced it."},
]}

SKYLINE_WEEKS = synthetic_weeks(12, seed=3)

PARAGRAPH_LONG = ("I build data tools, and I write the tests that keep them honest. Most of my work sits between "
                  "a messy source of records and a team that needs one trustworthy number, so I spend a lot of time "
                  "on clear errors, boring releases and documents that a stranger can follow without asking me.")

TABLE = {"headers": ["Year", "Role", "Organisation"],
         "rows": [["2024", "Data Engineer", "Example Labs"], ["2022", "Analyst", "Sample Works"],
                  ["2020", "Intern", "Demo Group"], ["2019", "Teaching assistant", "Example University"]]}


def _entry(page, note, component, props, **options):
    block = {"component": component, "props": props}
    for key in ("id", "variant", "animation", "link", "align"):
        if options.get(key) is not None:
            block[key] = options[key]
    return {"page": page, "note": note, "block": block}


def _identity():
    e = _entry
    return [
        e("identity", "realistic, framed, no motion", "profile-hero", REALISTIC_HERO, variant="framed",
          animation="none"),
        e("identity", "realistic, plain, staggered reveal", "profile-hero", REALISTIC_HERO, variant="plain",
          animation="stagger-reveal"),
        e("identity", "framed, staggered reveal", "profile-hero", REALISTIC_HERO, variant="framed",
          animation="stagger-reveal"),
        e("identity", "plain, no motion", "profile-hero", REALISTIC_HERO, variant="plain", animation="none"),
        e("identity", "long headline, long summary, six tags", "profile-hero", LONG_HERO, variant="framed",
          animation="none"),
        e("identity", "missing optional fields: no status, no tags", "profile-hero", MISSING_HERO, variant="framed",
          animation="none"),
        e("identity", "six links, each an anchor into this page", "section-navigation", NAVIGATION, animation="none"),
        e("identity", "outline buttons to https links", "link-row", LINKS, variant="outline", animation="none"),
        e("identity", "secondary buttons", "link-row", LINKS, variant="secondary", animation="none"),
        e("identity", "primary button", "link-row", {"items": [LINKS["items"][0]]}, variant="primary",
          animation="none"),
        e("identity", "badge images, with dark variants where supplied", "image-row", IMAGES, variant="row",
          animation="none"),
        e("identity", "badge images, stacked", "image-row", IMAGES, variant="stack", animation="none"),
    ]


def _structure():
    e = _entry
    return [
        e("structure", "section header, with subtitle", "section-header", {"title": "About",
          "subtitle": "Who I am and what I build"}, id="about", variant="h2", animation="none"),
        e("structure", "section header with subtitle, second section", "section-header", {"title": "Experience",
          "subtitle": "Roles, newest first"}, id="experience", variant="h2", animation="none"),
        e("structure", "section header without subtitle", "section-header", {"title": "Projects"}, id="projects",
          variant="h2", animation="none"),
        e("structure", "section header, sub-section", "section-header", {"title": "Reading list",
          "subtitle": "Books and papers I return to"}, variant="h3", animation="none"),
        e("structure", "sub-section header with a long title", "section-header",
          {"title": "Notes on evaluation design and reproducibility for applied vision teams",
           "subtitle": "A long title wraps onto a second line"}, variant="h3", animation="none"),
        e("structure", "section header", "section-header", {"title": "Skills"}, id="skills", variant="h2",
          animation="none"),
        e("structure", "section header", "section-header", {"title": "Education"}, id="education", variant="h2",
          animation="none"),
        e("structure", "section header", "section-header", {"title": "Contact"}, id="contact", variant="h2",
          animation="none"),
        e("structure", "body paragraph, long", "paragraph", {"text": PARAGRAPH_LONG}, variant="body"),
        e("structure", "small print", "paragraph", {"text": "Figures are from my own tooling and are updated when "
          "the source data changes."}, variant="small"),
        e("structure", "collapsed disclosure with text and a table", "expandable-section", {"summary": "Earlier roles",
          "children": [{"component": "paragraph", "props": {"text": "Two earlier internships, both in data "
                                                             "engineering."}},
                       {"component": "table", "props": TABLE}]}, variant="closed"),
        e("structure", "expanded disclosure holding two cards", "expandable-section", {"summary": "Selected work",
          "children": [
              {"component": "project-card", "variant": "outline", "animation": "none",
               "props": PROJECT_REALISTIC},
              {"component": "experience-card", "variant": "outline", "animation": "none",
               "props": EXPERIENCE_REALISTIC}]}, variant="open"),
        e("structure", "rule between sections", "separator", {}, variant="rule"),
        e("structure", "spacer", "separator", {}, variant="space"),
        e("structure", "footer with a date", "footer-note", {"text": "Example profile built with readme-ui",
          "date": "2026-01-15"}),
        e("structure", "footer without a date", "footer-note", {"text": "Built from public data"}),
        e("structure", "table of dated roles", "table", TABLE),
        e("structure", "text with a link inside the sentence", "rich-text", {"items": [[
            {"text": "The pipeline follows the "},
            {"label": "architecture notes", "url": "https://example.com/notes"},
            {"text": " and the schema in the repository."}]]}, variant="paragraph"),
        e("structure", "bullets with and without links", "rich-text", {"items": [
            [{"text": "Reads raw files nightly"}],
            [{"label": "Schema contract", "url": "https://example.com/schema"},
             {"text": ", shared by three teams"}]]}, variant="bullet"),
        e("structure", "small print with a fact", "rich-text", {"items": [[
            {"text": "Counts come from public repositories; private work is not included."}]]}, variant="small"),
    ]


def _story():
    e = _entry
    return [
        e("story", "three roles, no motion", "experience-timeline", {"items": TIMELINE_BASE}, animation="none"),
        e("story", "three roles, staggered reveal", "experience-timeline", {"items": TIMELINE_BASE},
          animation="stagger-reveal"),
        e("story", "three roles, rail drawn in", "experience-timeline", {"items": TIMELINE_BASE},
          animation="draw-axis"),
        e("story", "eight roles, one with a long summary", "experience-timeline", {"items": TIMELINE_LONG},
          animation="none"),
        e("story", "missing optional fields: no summaries, no marks", "experience-timeline", {"items": [
            {"period": "2024", "role": "Research assistant", "organisation": "Example Lab"},
            {"period": "2022 to 2023", "role": "Tutor", "organisation": "Sample College"}]}, animation="none"),
        e("story", "outline card, realistic", "experience-card", EXPERIENCE_REALISTIC, variant="outline",
          animation="none"),
        e("story", "filled card, staggered reveal", "experience-card", EXPERIENCE_REALISTIC, variant="filled",
          animation="stagger-reveal"),
        e("story", "filled card, no motion", "experience-card", EXPERIENCE_REALISTIC, variant="filled",
          animation="none"),
        e("story", "plain card", "experience-card", EXPERIENCE_REALISTIC, variant="plain", animation="none"),
        e("story", "plain card, staggered reveal", "experience-card", EXPERIENCE_REALISTIC, variant="plain",
          animation="stagger-reveal"),
        e("story", "outline card, long role, four outcomes, eight skills", "experience-card", EXPERIENCE_LONG,
          variant="outline", animation="stagger-reveal"),
        e("story", "missing optional fields: no mark, location, outcomes or skills", "experience-card",
          EXPERIENCE_MISSING, variant="outline", animation="none"),
        e("story", "flow, no motion", "architecture-flow", FLOW_REALISTIC, animation="none"),
        e("story", "flow, packets and lit steps in turn", "architecture-flow", FLOW_REALISTIC,
          animation="pulse-flow"),
        e("story", "six steps with details, return loop", "architecture-flow", FLOW_LONG, animation="none"),
        e("story", "two steps, no details, no loop", "architecture-flow", FLOW_MINIMAL, animation="none"),
        e("story", "outline project card with metrics and facts", "project-card", PROJECT_REALISTIC,
          variant="outline", animation="none"),
        e("story", "filled project card, staggered reveal", "project-card", PROJECT_REALISTIC, variant="filled",
          animation="stagger-reveal"),
        e("story", "filled project card, no motion", "project-card", PROJECT_REALISTIC, variant="filled",
          animation="none"),
        e("story", "plain project card", "project-card", PROJECT_REALISTIC, variant="plain", animation="none"),
        e("story", "plain project card, staggered reveal", "project-card", PROJECT_REALISTIC, variant="plain",
          animation="stagger-reveal"),
        e("story", "long name, long summary, four facts, seven technologies", "project-card", PROJECT_LONG,
          variant="outline", animation="stagger-reveal"),
        e("story", "missing optional fields: no status, metrics, facts or technologies", "project-card",
          PROJECT_MISSING, variant="outline", animation="none"),
        e("story", "awards, with and without details", "achievement-list", ACHIEVEMENTS, animation="none"),
        e("story", "awards, staggered reveal", "achievement-list", ACHIEVEMENTS, animation="stagger-reveal"),
    ]


def _facts():
    e = _entry
    return [
        e("facts", "two degrees, staggered reveal", "education-list", EDUCATION_REALISTIC,
          animation="stagger-reveal"),
        e("facts", "missing optional detail", "education-list", EDUCATION_MISSING, animation="none"),
        e("facts", "certifications, some with links", "certification-list", CERTIFICATIONS),
        e("facts", "certification without a link or year", "certification-list", CERTIFICATIONS_MISSING),
        e("facts", "four figures, two columns", "metric-grid", METRICS_FOUR, variant="two-column",
          animation="none"),
        e("facts", "six figures, three columns", "metric-grid", METRICS_SIX, variant="three-column",
          animation="none"),
        e("facts", "weekly activity skyline (STL, rendered by GitHub)", "activity-skyline",
          {"caption": "Synthetic activity: one column per week.", "weeks": SKYLINE_WEEKS}),
        e("facts", "26 weeks, no motion", "activity-chart", {"label": "Contributions per week",
          "series": CHART_REALISTIC, "caption": "Oldest week on the left."}, animation="none"),
        e("facts", "52 weeks, rule drawn in, no caption", "activity-chart", {"label": "Weekly commits",
          "series": CHART_LONG}, animation="draw-axis"),
        e("facts", "four values, no caption", "activity-chart", {"label": "Releases", "series": [1, 0, 2, 1]},
          animation="none"),
        e("facts", "three languages, staggered reveal", "language-distribution", LANGUAGES_REALISTIC,
          animation="stagger-reveal"),
        e("facts", "one language at 100 percent", "language-distribution", LANGUAGES_SINGLE, animation="none"),
        e("facts", "five languages", "language-distribution", LANGUAGES_FIVE, animation="none"),
        e("facts", "three groups, staggered reveal", "technology-grid", TECHNOLOGY_REALISTIC,
          animation="stagger-reveal"),
        e("facts", "one group", "technology-grid", TECHNOLOGY_SINGLE, animation="none"),
        e("facts", "two projects, one with a long summary", "open-source-list", OPEN_SOURCE),
    ]


def catalogue_entries() -> list:
    """Every state in the catalogue, in page order. Each entry: page, note, and the block itself."""
    return _identity() + _structure() + _story() + _facts()


# Profiles hold at most 60 blocks, so the catalogue builds in two groups. Each group is self-contained: the navigation
# on the first page links only to headers that are in the same group.
CATALOGUE_GROUPS = (("identity", "structure"), ("story", "facts"))


def catalogue_profile(pages=("identity", "structure")) -> dict:
    """One profile holding the catalogue states for the given pages, in order. Its build is for review only."""
    return {
        "schema": "readme-ui/profile@1",
        "theme": "monochrome",
        "asset_dir": "assets/readme-ui",
        "blocks": [entry["block"] for entry in catalogue_entries() if entry["page"] in pages],
    }
