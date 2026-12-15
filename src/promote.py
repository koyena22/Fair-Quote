"""Move registry aliases.

--stage candidate : new version gets @candidate (served by api-green for the canary)
--stage champion  : @candidate becomes @champion, old champion becomes @previous
--stage abort     : canary failed, remove @candidate
"""
import argparse
import json

from mlflow import MlflowClient

MODEL_NAME = "fairquote"
client = MlflowClient()
stage = argparse.ArgumentParser()
stage.add_argument("--stage", choices=["candidate", "champion", "abort"], required=True)
stage = stage.parse_args().stage


def alias_version(alias: str) -> str | None:
    try:
        return client.get_model_version_by_alias(MODEL_NAME, alias).version
    except Exception:
        return None


if stage == "candidate":
    version = str(json.load(open("metrics.json"))["version"])
    client.set_registered_model_alias(MODEL_NAME, "candidate", version)
    print(f"@candidate -> v{version}")
elif stage == "champion":
    new, old = alias_version("candidate"), alias_version("champion")
    if new is None:
        raise SystemExit("no @candidate to promote")
    if old:
        client.set_registered_model_alias(MODEL_NAME, "previous", old)
    client.set_registered_model_alias(MODEL_NAME, "champion", new)
    client.delete_registered_model_alias(MODEL_NAME, "candidate")
    print(f"@champion -> v{new} (previous: v{old})")
else:
    if alias_version("candidate"):
        client.delete_registered_model_alias(MODEL_NAME, "candidate")
    print("canary aborted, @candidate removed")
