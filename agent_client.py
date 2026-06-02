import requests

def send_to_agent(action, data):

    url = "http://localhost:8001/execute"

    payload = {
        "action": action,
        "data": data
    }

    response = requests.post(url, json=payload)

    return response.json()
from agent_client import send_to_agent

result = send_to_agent(
    "copy",
    {"text": "hello world"}
)

print(result)