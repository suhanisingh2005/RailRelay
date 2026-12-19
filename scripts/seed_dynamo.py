import json 
from decimal import Decimal 

import boto3  #boto3 is the AWS SDK for Python

ddb = boto3.resource("dynamodb", region_name="ap-southeast-2") 
table = ddb.Table("railrelay-schedule")

with open("data/schedules.json") as f:
    rows = json.load(f, parse_float=Decimal)

with table.batch_writer() as batch:
    for row in rows:
        batch.put_item(Item=row)

print(f"loaded {len(rows)} items")

#parse_float=Decimal is a function that converts the float to a Decimal object
#as by default, json.load would turn 24.8 into a Python float.
#but DynamoDB, through boto3, does not accept Python float values. It wants Decimal for numbers that are not plain integers.
#parse_float=Decimal changes that rule
#rows was a list of dictionaries
#ultimately the db will have entries of all tarins and every stop on the route