"""
Example: instrument a Gemini agent with Argus in one line.
"""

import asyncio
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "../.."))

from argus_sdk import argus


async def my_gemini_agent(prompt: str) -> str:
    """Your existing Gemini agent function — unchanged."""
    # ... your actual Gemini call here ...
    return f"Response to: {prompt}"


# Wrap it — that's all you need.
monitored_agent = argus.watch(my_gemini_agent, name="my-gemini-agent", version="1.0.0")


async def main():
    result = await monitored_agent(prompt="Summarise this quarter's sales data.")
    print(result)


if __name__ == "__main__":
    asyncio.run(main())
