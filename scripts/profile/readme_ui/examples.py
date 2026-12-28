"""A fictional profile, built with the same renderer as any other. Every name, company, link and number is invented."""

from __future__ import annotations


def synthetic_weeks(weeks: int = 53, seed: int = 7) -> list:
    """Deterministic daily counts for demonstrations: a fixed linear congruential generator, so the output never changes."""
    state = seed
    out = []
    for _ in range(weeks):
        column = []
        for _ in range(7):
            state = (state * 1103515245 + 12345) & 0x7FFFFFFF
            roll = state % 100
            if roll < 25:
                column.append(0)
            elif roll < 85:
                column.append(roll % 9 + 1)
            else:
                column.append(roll % 17 + 8)
        out.append(column)
    return out


def generic_profile() -> dict:
    weeks = synthetic_weeks()
    totals = [sum(column) for column in weeks]
    blocks = [
        {"component": "profile-hero", "id": "top", "align": "center", "animation": "stagger-reveal",
         "props": {"name": "Ada Example",
                   "headline": "Software engineer building reliable data tools",
                   "summary": "I write data pipelines, small web tools and the tests that keep them honest.",
                   "status": "Open to collaboration",
                   "chips": ["Python", "SQL", "Testing"]}},
        {"component": "section-navigation",
         "props": {"items": [{"label": "About", "anchor": "about"},
                             {"label": "Experience", "anchor": "experience"},
                             {"label": "Projects", "anchor": "projects"},
                             {"label": "Skills", "anchor": "skills"},
                             {"label": "Education", "anchor": "education"},
                             {"label": "Contact", "anchor": "contact"}]}},
        {"component": "separator", "variant": "rule", "props": {}},
        {"component": "section-header", "id": "about", "props": {"title": "About"}},
        {"component": "paragraph", "props": {"text": "I build data tools, and I write the tests that keep them "
                                                     "honest. I care most about clear errors and boring releases."}},
        {"component": "metric-grid", "variant": "two-column",
         "props": {"metrics": [{"value": "12", "label": "Projects shipped"},
                               {"value": "4", "label": "Packages published"},
                               {"value": "1,840", "label": "Tests written"},
                               {"value": "3", "label": "Talks given"}]}},
        {"component": "section-header", "id": "experience", "props": {"title": "Experience"}},
        {"component": "experience-timeline", "animation": "draw-axis",
         "props": {"items": [
             {"period": "2023 to present", "role": "Data Engineer", "organisation": "Example Labs"},
             {"period": "2021 to 2023", "role": "Analyst", "organisation": "Sample Works",
              "summary": "Built the first reporting pipeline."},
             {"period": "2020", "role": "Intern", "organisation": "Demo Group"}]}},
        {"component": "section-header", "id": "projects", "props": {"title": "Projects"}},
        {"component": "project-card", "variant": "outline", "animation": "stagger-reveal",
         "link": "https://example.com/",
         "props": {"name": "example-tool", "summary": "Command-line helper for tidy data files.",
                   "status": "Open source",
                   "facts": ["Released as a Python package", "Tested on three platforms"],
                   "stack": ["Python", "pytest"]}},
        {"component": "architecture-flow", "id": "data-flow", "animation": "pulse-flow",
         "props": {"title": "Data flow",
                   "steps": [{"label": "Ingest", "detail": "Pull raw files nightly"},
                             {"label": "Validate", "detail": "Reject malformed rows"},
                             {"label": "Transform", "detail": "Apply the shared schema"},
                             {"label": "Publish", "detail": "Write the reporting tables"}],
                   "loop": {"from": 4, "to": 2}}},
        {"component": "section-header", "id": "skills", "props": {"title": "Skills"}},
        {"component": "language-distribution", "animation": "stagger-reveal",
         "props": {"languages": [{"name": "Python", "share": 60}, {"name": "SQL", "share": 25},
                                 {"name": "TypeScript", "share": 15}]}},
        {"component": "technology-grid", "animation": "stagger-reveal",
         "props": {"groups": [{"title": "Languages", "items": ["Python", "SQL", "Bash"]},
                              {"title": "Tools", "items": ["Git", "pytest", "Docker"]}]}},
        {"component": "activity-chart", "animation": "draw-axis",
         "props": {"label": "Contributions per week", "series": totals,
                   "caption": "Oldest week on the left; synthetic data for the example."}},
        {"component": "activity-skyline",
         "props": {"caption": "Synthetic activity: one column per week.", "weeks": weeks}},
        {"component": "section-header", "id": "education", "props": {"title": "Education"}},
        {"component": "education-list",
         "props": {"items": [{"institution": "Example University", "degree": "BSc Computer Science",
                              "period": "2017 to 2020", "detail": "Dean's list, two years"}]}},
        {"component": "certification-list",
         "props": {"items": [{"name": "Example Cloud Practitioner", "issuer": "Example Cloud", "year": "2025",
                              "url": "https://example.com/"}]}},
        {"component": "achievement-list",
         "props": {"items": [{"title": "Example Hackathon, first place", "issuer": "Example Community",
                              "year": "2024"}]}},
        {"component": "section-header", "id": "open-source", "props": {"title": "Open source"}},
        {"component": "open-source-list",
         "props": {"items": [{"name": "example-tool", "url": "https://example.com/",
                              "summary": "Command-line helper for tidy data files."}]}},
        {"component": "expandable-section",
         "props": {"summary": "Earlier roles", "children": [
             {"component": "paragraph", "props": {"text": "Two earlier internships, both in data engineering."}},
             {"component": "table", "props": {"headers": ["Year", "Role"],
                                               "rows": [["2019", "Teaching assistant"],
                                                        ["2020", "Intern"]]}}]}},
        {"component": "section-header", "id": "contact", "props": {"title": "Contact"}},
        {"component": "link-row",
         "props": {"items": [{"label": "GitHub", "url": "https://github.com/example"},
                             {"label": "Website", "url": "https://example.com"}]}},
        {"component": "separator", "variant": "rule", "props": {}},
        {"component": "footer-note", "props": {"text": "Example profile built with readme-ui",
                                               "date": "2026-01-15"}},
    ]
    return {
        "schema": "readme-ui/profile@1",
        "theme": "monochrome",
        "asset_dir": "assets/readme-ui",
        "blocks": blocks,
    }
