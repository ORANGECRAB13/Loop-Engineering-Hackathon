"""src/create_table.py -- idempotent DynamoDB bootstrap for shared memory.

    python src/create_table.py

Creates table `greenlight-memory` (PK "key", S) with PAY_PER_REQUEST
billing if it doesn't already exist; if it does, prints that and exits
cleanly. boto3 only -- this machine is not assumed to have the AWS CLI
installed.
"""
import boto3
from botocore.exceptions import ClientError

REGION = "us-west-2"
TABLE_NAME = "greenlight-memory"


def create_table() -> None:
    ddb = boto3.client("dynamodb", region_name=REGION)
    try:
        ddb.describe_table(TableName=TABLE_NAME)
        print(f"Table {TABLE_NAME!r} already exists in {REGION}.")
        return
    except ClientError as e:
        if e.response["Error"]["Code"] != "ResourceNotFoundException":
            raise

    print(f"Table {TABLE_NAME!r} not found -- creating in {REGION}...")
    ddb.create_table(
        TableName=TABLE_NAME,
        AttributeDefinitions=[{"AttributeName": "key", "AttributeType": "S"}],
        KeySchema=[{"AttributeName": "key", "KeyType": "HASH"}],
        BillingMode="PAY_PER_REQUEST",
    )
    ddb.get_waiter("table_exists").wait(TableName=TABLE_NAME)
    print(f"Table {TABLE_NAME!r} created and ACTIVE.")


if __name__ == "__main__":
    create_table()
