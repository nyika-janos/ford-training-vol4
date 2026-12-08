"""Copy the training SQLX sources into an existing built-in Dataform workspace."""
import base64
import json
import os
from pathlib import Path
import subprocess
from urllib.error import HTTPError
from urllib.request import Request, urlopen

root = Path(__file__).parent
project = os.environ["PROJECT_ID"]
region = os.environ["REGION"]
user = os.environ["TRAINING_USER"]
repo = os.environ["DF_REPO"]
workspace = os.environ["DF_WS"]
url = (f"https://dataform.googleapis.com/v1/projects/{project}/locations/{region}"
       f"/repositories/{repo}/workspaces/{workspace}")
token = subprocess.check_output(["gcloud", "auth", "print-access-token"], text=True).strip()


def post(method, body):
    req = Request(url + ":" + method, data=json.dumps(body).encode(), headers={
        "Authorization": "Bearer " + token, "Content-Type": "application/json",
    })
    try:
        with urlopen(req, timeout=60) as response:
            response.read()
    except HTTPError as exc:
        error = exc.read().decode()
        if method == "makeDirectory" and exc.code == 409:
            return
        raise RuntimeError(f"{method} failed ({exc.code}): {error}") from exc


for directory in ("definitions", "includes"):
    post("makeDirectory", {"path": directory})
files = [root / "workflow_settings.yaml", *sorted((root / "includes").glob("*.js")),
         *sorted((root / "definitions").glob("*.sqlx"))]
for path in files:
    contents = path.read_text()
    if path.name == "workflow_settings.yaml":
        contents = contents.replace("ford-training-430008", project).replace("defaultLocation: europe-west4", f"defaultLocation: {region}")
        contents = contents.replace("janos", user)
    relative = path.relative_to(root).as_posix()
    post("writeFile", {"path": relative, "contents": base64.b64encode(contents.encode()).decode()})
    print(relative)
