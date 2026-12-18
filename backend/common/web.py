import json


def response(code, body):
    return {
        "statusCode": code,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(body),
    }


#purpose of this script is to return the response in the format of a dictionary with the status code, headers and body