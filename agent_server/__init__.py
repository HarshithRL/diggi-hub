"""agent_server: the LangGraph agent behind the module chat.

A FastAPI app on 127.0.0.1:8001 inside the same Databricks App as the Flask backend. Flask checks the
module grant and proxies the chat routes here with the user's token. Tools read data through the
backend's page API, so this package never imports `backend/` (and the backend never imports this).
"""
