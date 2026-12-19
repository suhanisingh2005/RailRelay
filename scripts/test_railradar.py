import json #reads and writes json files
import os #manages environment variables
import urllib.request #makes HTTP requests
from pathlib import Path #handles file paths


def load_env(path=".env"):
    p = Path(path)  #creates a Path object for the .env file
    if p.exists(): #checks if the file exists
        for line in p.read_text().splitlines():
            if "=" in line and not line.startswith("#"): #checks if the line contains an = and is not a comment
                k, v = line.split("=", 1) #splits the line into a key and value
                os.environ.setdefault(k.strip(), v.strip()) #sets the environment variable
#setdefault means a variable already set on your computer isn't overwritten

load_env() 
KEY = os.environ["RAILRADAR_API_KEY"]
BASE = "https://api.railradar.in"


def get(path):
    req = urllib.request.Request(
        BASE + path,
        headers={"Authorization": f"Bearer {KEY}", "User-Agent": "railrelay/0.1"}, 
    ) #creates a request object
    with urllib.request.urlopen(req, timeout=20) as r:
        return json.load(r)

        #r was the response object
        #json.load(r) loads the response object's json into a  python dictionary
        #with closes the connection after the block is exe or error


if __name__ == "__main__": 
    data = get("/v1/trains/between/NDLS/CNB")
    out = Path("data/samples")
    out.mkdir(parents=True, exist_ok=True)
    (out / "between_NDLS_CNB.json").write_text(json.dumps(data, indent=2))
    print(json.dumps(data, indent=2)[:1500])

    #json.dumps s stands for string, converts dictionary from get into a json text again
    #text = json.dumps(data, indent=2) is a string with content inside in json format
    #indent=2 means the json is formatted with 2 spaces for each level of nesting