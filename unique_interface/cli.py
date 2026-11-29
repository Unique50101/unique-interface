"""Command-line entry points for serving, reloading and deploying apps."""

import argparse
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(prog="unique-interface")
    commands = parser.add_subparsers(dest="action", required=True)
    run = commands.add_parser("serve", help="Serve module:app with optional reload")
    run.add_argument("app")
    run.add_argument("--reload", action="store_true")
    run.add_argument("--port", type=int, default=7860)
    widget = commands.add_parser("widget", help="Scaffold a publishable widget project")
    widget.add_argument("name")
    widget.add_argument("directory", type=Path)
    deploy = commands.add_parser(
        "deploy", help="Upload a prepared Docker Space to Hugging Face"
    )
    deploy.add_argument("repo_id")
    deploy.add_argument("directory", type=Path)
    deploy.add_argument("--private", action="store_true")
    args = parser.parse_args()
    if args.action == "serve":
        import uvicorn

        uvicorn.run(args.app, host="127.0.0.1", port=args.port, reload=args.reload)
    elif args.action == "widget":
        from .studio import scaffold_widget

        scaffold_widget(args.directory, args.name)
    else:
        from huggingface_hub import HfApi

        if not (args.directory / "Dockerfile").is_file():
            parser.error("Supply a prepared Space directory containing a Dockerfile.")
        api = HfApi()
        api.create_repo(
            args.repo_id,
            repo_type="space",
            space_sdk="docker",
            private=args.private,
            exist_ok=True,
        )
        # Only send explicitly selected deployable files from the supplied Space directory.
        api.upload_folder(
            repo_id=args.repo_id,
            repo_type="space",
            folder_path=args.directory,
            allow_patterns=["Dockerfile", "app.py", "README.md", "requirements.txt"],
        )
