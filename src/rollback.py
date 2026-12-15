"""Swap @champion back to @previous. Restart the API afterwards to load it."""
from mlflow import MlflowClient

MODEL_NAME = "fairquote"
client = MlflowClient()
prev = client.get_model_version_by_alias(MODEL_NAME, "previous").version
bad = client.get_model_version_by_alias(MODEL_NAME, "champion").version
client.set_registered_model_alias(MODEL_NAME, "champion", prev)
client.set_registered_model_alias(MODEL_NAME, "previous", bad)
print(f"rolled back: @champion v{bad} -> v{prev}")
