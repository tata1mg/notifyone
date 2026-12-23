"""Create the queues and the bucket that the configs name, in moto."""
import json
import re

from botocore.session import get_session

session = get_session()
auth = dict(region_name="eu-west-2", endpoint_url="http://moto:5000",
            aws_access_key_id="test", aws_secret_access_key="test")

names = set()
for service in ("gateway", "core", "handler"):
    with open(f"/config/{service}.json") as f:
        names |= set(re.findall(r'"QUEUE_NAME": "([^"]+)"', f.read()))

sqs = session.create_client("sqs", **auth)
for name in sorted(names):
    sqs.create_queue(QueueName=name)

s3 = session.create_client("s3", **auth)
try:
    s3.create_bucket(
        Bucket="notifyone-contentlogs",
        CreateBucketConfiguration={"LocationConstraint": "eu-west-2"},
    )
except s3.exceptions.BucketAlreadyOwnedByYou:
    pass
print(json.dumps(sorted(names)))
