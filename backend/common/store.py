import json
from decimal import Decimal

from boto3.dynamodb.conditions import Key


def is_valid_train_no(s) -> bool:
    return isinstance(s, str) and len(s) == 5 and s.isdigit()


def to_dynamo(item):
    return json.loads(json.dumps(item), parse_float=Decimal)


def load_train_from_db(table, train_no):
    items = table.query(KeyConditionExpression=Key("trainNo").eq(train_no))["Items"]
    items.sort(key=lambda i: int(i["seq"]))
    return items


def save_train(table, items):
    with table.batch_writer() as batch:
        for item in items:
            batch.put_item(Item=to_dynamo(item))


def get_train(train_no, load, save, fetch_raw, convert):
    items = load(train_no)
    if items:
        return items
    raw = fetch_raw(train_no)
    if raw is None:
        return None
    items = convert(raw)
    save(items)
    return items

#purpose of this script is to store the train data in the database and to load the train data from the database
#isinstance(s, str) checks if s is a string, len(s) == 5 checks if the length of s is 5, s.isdigit() checks if the string s contains only digits
#to_dynamo(item) converts the item to a dictionary that can be stored in the database, parse_float=Decimal converts the float to a Decimal object
#DynamoDB method that expects a keyword argument named Item, Converting dict → JSON string (json.dumps) → dict (json.loads(..., parse_float=Decimal)) is a quick trick to turn standard Python float values into decimal.Decimal
#load, save, fetch_raw, convert are functions passed as arguments to the get_train function
#if items(a list od dictionaries, fisrt one being train info and rest being stop info) is not None, then return items
#else the info is fetched from api and then stored in the database and returned