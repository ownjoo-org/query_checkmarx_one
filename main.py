import argparse
import json
import logging
from asyncio import gather, run
from sys import stderr
from typing import Coroutine, List, Optional

from ownjoo_utils.logging.consts import LOG_FORMAT
from ownjoo_utils.parsing.consts import TimeFormats
from query_checkmarx_one.client import CheckMarxOneClient


async def main(
        domain: str,
        tenant: str,
        api_key: str,
        proxies: dict = None,
):
    client = CheckMarxOneClient(
        base_url=domain,
        tenant=tenant,
        api_key=api_key,
        headers={
            'Accept': 'application/json; version=1.0',
            'Content-Type': 'application/json',
        },
        proxies=proxies,
    )

    client_coroutines: List[Coroutine] = [
        client.refresh_token_coroutine(),
        client.save_projects(),
        client.save_scans(),
        client.save_scan_summaries(),
        client.save_scan_results(),
    ]

    await gather(*client_coroutines)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument(
        '--domain',
        default='https://iam.checkmarx.net',
        type=str,
        required=True,
        help='The FQDN for your API (not full URL)',
    )
    parser.add_argument(
        '--tenant',
        type=str,
        required=True,
        help='Checkmarx One tenant name',
    )
    parser.add_argument(
        '--api-key',
        type=str,
        required=True,
        help='API Key',
        dest='api_key',
    )
    parser.add_argument(
        '--proxies',
        type=str,
        required=False,
        help="JSON structure specifying 'http' and 'https' proxy URLs",
    )
    parser.add_argument(
        '--log-level',
        type=int,
        required=False,
        help="0 (NOTSET) - 50 (CRITICAL)",
        default=logging.INFO,
        dest='log_level',
    )

    args = parser.parse_args()

    logging.basicConfig(
        format=LOG_FORMAT,
        level=args.log_level,
        datefmt=TimeFormats.date_and_time.value,
        stream=stderr,
    )
    logger = logging.getLogger(__name__)

    proxies: Optional[dict] = None
    if proxies:
        try:
            proxies: dict = json.loads(args.proxies)
        except Exception as exc_json:
            logger.warning(f'failure parsing proxies: {exc_json}: proxies provided: {proxies}')

    run(
        main(
            domain=args.domain,
            tenant=args.tenant,
            api_key=args.api_key,
            proxies=proxies,
        )
    )
