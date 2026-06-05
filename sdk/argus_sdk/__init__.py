"""
Argus SDK — instrument any AI agent in one line.

    from argus_sdk import argus
    monitored_agent = argus.watch(my_agent_function, name="my-agent")
    result = await monitored_agent(prompt="do something")

Works with Gemini agents, LangChain agents, custom Python agents — anything.
"""

from argus_sdk.instrument import ArgusWatcher

argus = ArgusWatcher()

__all__ = ["argus", "ArgusWatcher"]
