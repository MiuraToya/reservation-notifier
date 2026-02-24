from collections.abc import Generator
from pathlib import Path

import boto3
import pytest
from moto import mock_aws

FIXTURES = Path(__file__).parent / "fixtures"

TEST_ENV = {
    "AWS_REGION": "ap-northeast-1",
    "AWS_ACCESS_KEY_ID": "testing",
    "AWS_SECRET_ACCESS_KEY": "testing",
    "AWS_SECURITY_TOKEN": "testing",
    "AWS_SESSION_TOKEN": "testing",
    "USER_STATUS_TABLE": "UserStatus",
    "GLOBAL_STATUS_CACHE_TABLE": "GlobalStatusCache",
    "EVENTBRIDGE_RULE_NAME": "scraping-batch-rule",
    "LINE_CHANNEL_ACCESS_TOKEN": "test-token",
    "LINE_CHANNEL_SECRET": "test-secret",
    "LINE_USER_ID": "U1234567890",
    "CLINIC_URL": "https://example.com/clinic/",
}


@pytest.fixture(autouse=True)
def _env_setup(monkeypatch: pytest.MonkeyPatch) -> None:
    for key, value in TEST_ENV.items():
        monkeypatch.setenv(key, value)


@pytest.fixture
def aws() -> Generator[None]:
    with mock_aws():
        dynamodb = boto3.resource("dynamodb", region_name="ap-northeast-1")
        dynamodb.create_table(
            TableName="UserStatus",
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )
        dynamodb.create_table(
            TableName="GlobalStatusCache",
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}],
            AttributeDefinitions=[{"AttributeName": "pk", "AttributeType": "S"}],
            BillingMode="PAY_PER_REQUEST",
        )

        events = boto3.client("events", region_name="ap-northeast-1")
        events.put_rule(
            Name="scraping-batch-rule",
            ScheduleExpression="rate(1 minute)",
            State="DISABLED",
        )

        yield


def load_fixture(name: str) -> str:
    return (FIXTURES / name).read_text()
