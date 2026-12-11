import json
import unittest
from unittest.mock import patch

from caoatrevido_os.uscinfo import (
    MAX_RESPONSE_BYTES,
    USCINFO_API_URL,
    USCInfoClient,
    USCInfoError,
    USCInfoStatus,
)


class FakeResponse:
    def __init__(self, body: bytes) -> None:
        self.body = body

    def __enter__(self):
        return self

    def __exit__(self, *_args):
        return None

    def read(self, size: int = -1) -> bytes:
        return self.body[:size]


class USCInfoClientTests(unittest.TestCase):
    @patch("urllib.request.urlopen")
    def test_fetches_and_validates_the_public_server_status(self, urlopen):
        payload = {
            "online": True,
            "playersNow": 3.0,
            "motd": "Uma Simples Casa",
            "phase": None,
            "stateLabel": "Online",
            "lastUpdated": 1796402509,
        }
        urlopen.return_value = FakeResponse(json.dumps(payload).encode("utf-8"))

        status = USCInfoClient.fetch_status()

        self.assertEqual(
            status,
            USCInfoStatus(
                online=True,
                players_now=3,
                motd="Uma Simples Casa",
                phase=None,
                state_label="Online",
                last_updated=1796402509,
            ),
        )
        request = urlopen.call_args.args[0]
        self.assertEqual(request.full_url, USCINFO_API_URL)
        self.assertEqual(urlopen.call_args.kwargs["timeout"], 10)

    @patch("urllib.request.urlopen")
    def test_rejects_malformed_or_oversized_api_responses(self, urlopen):
        urlopen.return_value = FakeResponse(b'{"online":true,"playersNow":-1}')
        with self.assertRaises(USCInfoError):
            USCInfoClient.fetch_status()

        urlopen.return_value = FakeResponse(b"x" * (MAX_RESPONSE_BYTES + 1))
        with self.assertRaises(USCInfoError):
            USCInfoClient.fetch_status()


if __name__ == "__main__":
    unittest.main()
