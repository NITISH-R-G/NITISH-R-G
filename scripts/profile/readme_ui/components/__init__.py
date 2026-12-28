"""The component catalogue. Importing this package registers every component.

Families: A identity, B navigation and actions, C experience, D projects, E achievements, F education and
certifications, G statistics, H skills, I open source, J layout and interaction.
"""

from . import facts, identity, story, structure  # noqa: F401  (each module registers its components on import)
