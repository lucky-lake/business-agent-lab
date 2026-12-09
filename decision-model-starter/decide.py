"""Send one request to a decision model and print the answers.

Usage:
    python3 decide.py examples/1-choice.json
    python3 decide.py examples/1-choice.json --model MODEL
    python3 decide.py --help

The script needs an OpenRouter key. Put the key in a file named .env in this
folder (see .env.example), or set the environment variable OPENROUTER_API_KEY.
The script uses only the Python standard library.
"""
import argparse
import json
import os
import pathlib
import sys
import time
import urllib.error
import urllib.request

URL = "https://openrouter.ai/api/alpha/decisions"
DEFAULT_MODEL = "perplexity/pplx-decider-v1.3:free"
HERE = pathlib.Path(__file__).resolve().parent


def read_key():
    key = os.environ.get("OPENROUTER_API_KEY", "").strip()
    env_file = HERE / ".env"
    if not key and env_file.exists():
        for line in env_file.read_text(encoding="utf-8").splitlines():
            if line.strip().startswith("OPENROUTER_API_KEY="):
                key = line.split("=", 1)[1].strip().strip('"').strip("'")
    if not key or key.startswith("paste"):
        sys.exit(
            "The OpenRouter key is missing.\n"
            "Copy .env.example to .env and paste your key after the equals sign."
        )
    return key


def ask(model, state, questions, key):
    body = json.dumps({"model": model, "state": state, "questions": questions}).encode()
    request = urllib.request.Request(
        URL,
        data=body,
        headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
    )
    start = time.time()
    try:
        with urllib.request.urlopen(request, timeout=60) as response:
            text = response.read().decode()
    except urllib.error.HTTPError as error:
        sys.exit(f"The request failed with status {error.code}.\n{error.read().decode()}")
    except urllib.error.URLError as error:
        sys.exit(f"The request did not reach OpenRouter: {error.reason}")
    return json.loads(text), time.time() - start


def show(name, question, answer):
    kind = answer.get("type", question.get("type"))
    print(f"\n{name}  ({kind})")
    print(f"  Question: {question.get('instructions', '')}")
    if kind == "noul":
        print(f"  Answer:   {answer['noul']:.2f}   (probability that the statement is true)")
    elif kind == "choice":
        print(f"  Answer:   {answer['choice']}   (confidence {answer.get('confidence', 0):.2f})")
        for option, p in answer.get("probabilities", {}).items():
            print(f"    {p:.2f}  {option}")
    elif kind == "score":
        print(f"  Answer:   {answer['score']:.2f}   (0 is the first level)")
        legend = answer.get("legend", {})
        for level, p in answer.get("probabilities", {}).items():
            print(f"    {p:.2f}  level {level}: {legend.get(level, '')}")
    else:
        print(f"  Answer:   {json.dumps(answer)}")


def parse_arguments():
    parser = argparse.ArgumentParser(
        description="Send one request to a decision model and print the answers."
    )
    parser.add_argument(
        "request_file",
        type=pathlib.Path,
        help="a JSON file with a state and questions, for example examples/1-choice.json",
    )
    parser.add_argument(
        "--model",
        default=DEFAULT_MODEL,
        help=f"the decision model on OpenRouter (default: {DEFAULT_MODEL})",
    )
    return parser.parse_args()


def main():
    arguments = parse_arguments()
    request_file = arguments.request_file
    if not request_file.exists():
        sys.exit(f"The file {request_file} does not exist.")
    request = json.loads(request_file.read_text(encoding="utf-8"))
    model = arguments.model
    response, seconds = ask(model, request["state"], request["questions"], read_key())
    if "answers" not in response:
        sys.exit(f"The response has no answers.\n{json.dumps(response, indent=2)}")
    print(f"Model: {response.get('model', model)}")
    for name, question in request["questions"].items():
        show(name, question, response["answers"][name])
    cost = response.get("usage", {}).get("cost")
    print(f"\nTime: {seconds:.2f} seconds   Cost: {cost} USD")


if __name__ == "__main__":
    main()
