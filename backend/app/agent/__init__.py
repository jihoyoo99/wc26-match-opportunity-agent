"""LangGraph agent.

Node order: load_prefs -> ingest -> project -> price -> score -> compose ->
persist -> notify. Side effects only in ingest, persist, notify. compose and
notify are skipped on the Preview path. (Filled in at the agent-wiring chunk.)
"""
