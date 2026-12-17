#!/usr/bin/env python3
"""Model tracking with MLflow: every training run, with its parameters, metrics and model.

Usage: tracking.py ui      browse the runs in the local store (make mlflow-ui)

In a training script, open a run around the training:

    import mlflow
    from tracking import start_run

    with start_run("random_forest"):
        model.fit(X, y)                        # autolog records params, metrics and the model
        mlflow.log_metric("holdout_f1", f1)    # anything autolog doesn't
        mlflow.sklearn.log_model(model, name="model", input_example=X[:5])
                                               # a model autolog doesn't cover, or log_models: false

The settings are under mlflow: in settings.yaml. With no tracking_uri, runs go to the local
store in data/interim/mlflow/: a SQLite database (mlflow.db) and the artifacts, models included
(artifacts/). It's in KEEP, so make clean spares it; make purge removes it. A tracking server's
password or token are read like any secret (scripts/settings.py), never from settings.yaml.

Each run is tagged with the git commit (git_commit) and whether the tree had uncommitted
changes (git_dirty), and the whole of the settings (secrets masked) as settings.json.
"""

import os
import subprocess
import sys
from contextlib import contextmanager

import mlflow

from repo import BASE_DIR, INTERIM
from settings import settings

STORE = INTERIM / "mlflow"
LOCAL_URI = f"sqlite:///{STORE / 'mlflow.db'}"
ARTIFACTS = STORE / "artifacts"


def tracking_uri():
    return settings.mlflow.tracking_uri or LOCAL_URI


def configure():
    """Point MLflow at the store and experiment from settings.yaml, and turn on autolog."""
    config = settings.mlflow
    # In this process's environment only, which is where MLflow looks for credentials
    for var, value in [
        ("MLFLOW_TRACKING_USERNAME", config.username),
        ("MLFLOW_TRACKING_PASSWORD", settings.mlflow_tracking_password),
        ("MLFLOW_TRACKING_TOKEN", settings.mlflow_tracking_token),
    ]:
        if value is not None:
            os.environ[var] = value if isinstance(value, str) else value.get_secret_value()

    if config.tracking_uri is None:
        STORE.mkdir(parents=True, exist_ok=True)
    mlflow.set_tracking_uri(tracking_uri())
    if config.tracking_uri is None and mlflow.get_experiment_by_name(config.experiment) is None:
        # Otherwise the artifacts would go in ./mlruns, wherever the script was run from
        mlflow.create_experiment(config.experiment, artifact_location=ARTIFACTS.as_uri())
    mlflow.set_experiment(config.experiment)

    if config.autolog:
        mlflow.autolog(
            log_models=config.log_models,
            log_input_examples=config.log_input_examples,
            log_datasets=config.log_datasets,
            silent=True,
        )


def git(*args):
    return subprocess.run(["git", *args], cwd=BASE_DIR, capture_output=True, text=True).stdout.strip()


@contextmanager
def start_run(name, **kwargs):
    """mlflow.start_run, set up from settings.yaml. kwargs go to mlflow.start_run (tags, nested...)."""
    configure()
    with mlflow.start_run(run_name=name, **kwargs) as run:
        mlflow.set_tags(
            {
                "git_commit": git("rev-parse", "HEAD"),
                "git_dirty": "true" if git("status", "--porcelain") else "false",
            }
        )
        mlflow.log_dict(settings.model_dump(mode="json"), "settings.json")
        yield run


def ui():
    if settings.mlflow.tracking_uri is not None:
        sys.exit(f"Runs are tracked on {settings.mlflow.tracking_uri}: browse them there.")
    STORE.mkdir(parents=True, exist_ok=True)
    port = settings.mlflow.ui_port
    print(f"MLflow UI at http://127.0.0.1:{port} (Ctrl-C to stop)")
    os.execv(
        sys.executable,
        [
            sys.executable,
            "-m",
            "mlflow",
            "ui",
            "--backend-store-uri",
            LOCAL_URI,
            "--default-artifact-root",
            ARTIFACTS.as_uri(),
            "--host",
            "127.0.0.1",
            "--port",
            str(port),
        ],
    )


if __name__ == "__main__":
    if sys.argv[1:] != ["ui"]:
        sys.exit(__doc__.split("\n\n")[1])
    ui()
