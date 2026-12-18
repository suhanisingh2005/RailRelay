import sys
sys.path.insert(0, ".") #adds the current working directory (".") to the very beginning of Python's module search path ie tells python to check the current directory first whenever resolving an import statement

from datetime import date

import boto3
from boto3.dynamodb.conditions import Key

from backend.common.logic import (
    origin_date_for, scheduled_arrival, scheduled_departure,
    predict_arrival, connection_status, runs_on, find_stop,
)

table = boto3.resource("dynamodb", region_name="ap-southeast-2").Table("prac-mode-schedule")


def load_train(no):
    items = table.query(KeyConditionExpression=Key("trainNo").eq(no))["Items"] 
    items.sort(key=lambda i: int(i["seq"]))
    return items[0], items[1:]


travel_date = date(2026, 12, 14)  # a Monday
a_sum, a_stops = load_train("12034")
b_sum, b_stops = load_train("12302")

a_origin = origin_date_for(travel_date, find_stop(a_stops, "NDLS"))
b_origin = origin_date_for(travel_date, find_stop(b_stops, "CNB"))

print("12034 runs:", runs_on(a_sum["runDays"], a_origin))
print("12302 runs:", runs_on(b_sum["runDays"], b_origin))

arr = scheduled_arrival(a_stops, "CNB", a_origin)
dep = scheduled_departure(b_stops, "CNB", b_origin)

for delay in (0, 20, 30, 60):
    pred, _ = predict_arrival(arr, delay)
    status, slack = connection_status(pred, dep)
    print(f"delay {delay:>3} min -> arrive {pred:%H:%M}, next leaves {dep:%H:%M}: {status} ({slack:.0f} min spare)")


#table.query(KeyConditionExpression=Key("trainNo").eq(no)) is a dynamoDB query operation that retrieves all items from the "prac-mode-schedule" table where the "trainNo" attribute matches the specified value.
#table.query() returns a dictionary with a key "Items" 
#The value of "Items" is a list of dictionaries, each representing a row in the table.
#items.sort(key=lambda i: int(i["seq"])) sorts the list of dictionaries by the value of the "seq" attribute, which is an integer.
#key=lambda i: int(i["seq"]) is a lambda function that takes a dictionary as input and returns the value of the "seq" attribute as an integer.
#items[0] is the first dictionary in the list, which represents the summary row of the train.
#items[1:] is the rest of the list, which represents the stop rows of the train.
#return items[0], items[1:] returns the first dictionary and the rest of the list.

#a_sum is the summary row of the train 12034, a_stops is the list of stop rows of the train 12034.
#purpose of this script is to try to find a connection between the train 12034 and the train 12302.
#Each i is one dictionary from items