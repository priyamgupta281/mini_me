"""A local agent that drafts chat replies. It never sends anything."""

import os

# Set before Pydantic AI loads: without these it prints a banner and checks for updates online.
os.environ["PYDANTIC_AI_NO_BANNER"] = "1"
os.environ["PYDANTIC_AI_NO_VERSION_CHECK"] = "1"
