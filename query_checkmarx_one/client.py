from asyncio import Queue, sleep, wait_for
from datetime import datetime, timedelta
from inspect import currentframe
from logging import INFO, getLogger
from typing import AsyncGenerator, Optional

from httpx import AsyncClient, HTTPError, HTTPStatusError, Response
from ownjoo_utils import get_value
from ownjoo_utils.logging.decorators import timed_async_generator
from query_checkmarx_one.consts import WAIT_TIME
from query_checkmarx_one.parser import json_out
from retry_async import retry

logger = getLogger(__name__)


class CheckMarxOneClient:
    def __init__(
            self,
            base_url: str,
            tenant: str,
            api_key: str,
            headers: Optional[dict] = None,
            proxies: Optional[dict] = None,
    ):
        self.auth_url: str = base_url.replace('.ast.', '.iam.')
        self.base_url: str = base_url.replace('.iam.', '.ast.')
        self.tenant: str = tenant
        self._refresh_token: str = api_key
        self.session: AsyncClient = AsyncClient(
            follow_redirects=True,
            http2=True,
            verify=False,
            headers=headers,
            proxy=proxies,
        )
        self.is_working: dict = {}
        self._start_time: datetime = datetime.now()
        self.project_ids: Queue = Queue(maxsize=100)
        self.scan_summary_ids: Queue = Queue(maxsize=100)
        self.scan_result_ids: Queue = Queue(maxsize=100)

    @property
    def is_waiting(self) -> bool:
        return datetime.now() < self._start_time + timedelta(seconds=WAIT_TIME)

    @retry(exceptions=Exception, tries=3, delay=1, backoff=2, max_delay=5, logger=logger, is_async=True)
    async def get_response(
            self,
            url: str,
            method: Optional[str] = 'GET',
            headers: Optional[dict] = None,
            params: Optional[dict] = None,
            json: Optional[dict] = None,
            data: Optional[dict] = None,
    ) -> Optional[dict]:
        try:
            r: Response = await self.session.request(
                method=method,
                url=url,
                headers=headers,
                data=data,
                json=json,
                params=params,
                timeout=30,
            )
            r.raise_for_status()
            return r.json()
        except HTTPStatusError as exc_status:
            if exc_status.response.status_code == 404:
                return None
            else:
                logger.exception(
                    f'HTTP Error: {exc_status=}:\n'
                    f'{exc_status.response.status_code=}\n'
                    f'{exc_status.request.url=}\n'
                )
                raise
        except HTTPError as exc_http:
            logger.exception(
                f'HTTP Error: {exc_http=}:\n'
                f'{exc_http.request.url=}\n'
            )
            raise
        except Exception as exc:
            logger.exception(f'UNEXPECTED ERROR: {exc=}')
            raise

    async def refresh_token_coroutine(self):
        refresh_after: datetime = datetime.now()
        while self.is_waiting or self.is_working:
            if datetime.now() > refresh_after:
                r: dict = await self.get_response(
                    method='POST',
                    url=f'{self.auth_url}/auth/realms/{self.tenant}/protocol/openid-connect/token',
                    headers={
                        'Content-Type': 'application/x-www-form-urlencoded',
                    },
                    data={
                        'grant_type': 'refresh_token',
                        'client_id': 'ast-app',
                        'refresh_token': self._refresh_token,
                    },
                )
                if access_token := get_value(src=r, path=['access_token'], exp=str, default=''):
                    token_type = get_value(src=r, path=['token_type'], exp=str, default='')
                    self.session.headers.update(
                        {
                            'Authorization': f'{token_type} {access_token}',
                        }
                    )
                    self._refresh_token = get_value(src=r, path=['refresh_token'], exp=str, default='')
                    expires_in = timedelta(seconds=get_value(src=r, path=['expires_in'], exp=int, default=0) / 2)
                    refresh_after = datetime.now() + expires_in
                else:
                    raise ValueError('Failed to refresh token')
            await sleep(WAIT_TIME)

    @timed_async_generator(log_progress=True, log_progress_interval=1, log_level=INFO, logger=logger)
    async def list_projects(self) -> AsyncGenerator[dict, None]:
        endpoint: str = 'projects'
        page_size: int = 100  # per API doc for this endpoint
        result_size: int = page_size + 1  # try it once
        try:
            self.is_working[currentframe().f_code.co_name] = True
            params: dict = {
                'limit': page_size,
                'offset': 0,
            }
            while result_size >= page_size:
                r: dict = await self.get_response(
                    method='GET',
                    url=f'{self.base_url}/api/{endpoint}',
                    params=params,
                )
                result_size = len(get_value(src=r, path=[endpoint], exp=list, default=[]))
                params['offset'] += result_size
                yield r
        finally:
            del(self.is_working[currentframe().f_code.co_name])

    @timed_async_generator(log_progress=True, log_progress_interval=1, log_level=INFO, logger=logger)
    async def list_scans(self) -> AsyncGenerator[dict, None]:
        endpoint: str = 'scans'
        page_size: int = 10000  # per observations of IRL API behavior. 10K works.  Too much larger and timeouts happen.
        result_size: int = page_size  # try it once
        try:
            self.is_working[currentframe().f_code.co_name] = True
            params: dict = {
                'limit': page_size,
                'offset': 0,
            }
            while result_size >= page_size:
                r: dict = await self.get_response(
                    method='GET',
                    url=f'{self.base_url}/api/{endpoint}',
                    params=params,
                )
                result_size = len(get_value(src=r, path=[endpoint], exp=list, default=[]))
                params['offset'] += result_size
                yield r
        finally:
            del(self.is_working[currentframe().f_code.co_name])

    @timed_async_generator(log_progress=True, log_progress_interval=1, log_level=INFO, logger=logger)
    async def get_scan_summaries(self, scan_ids: list) -> AsyncGenerator[dict, None]:
        endpoint_name: str = 'scan-summary'
        try:
            self.is_working[currentframe().f_code.co_name] = True
            params: dict = {
                'scan-ids': scan_ids,
            }
            r: dict = await self.get_response(
                method='GET',
                url=f'{self.base_url}/api/{endpoint_name}',
                params=params,
            )
            yield r
        finally:
            del(self.is_working[currentframe().f_code.co_name])

    @timed_async_generator(log_progress=True, log_progress_interval=1, log_level=INFO, logger=logger)
    async def list_results(self) -> AsyncGenerator[dict, None]:
        endpoint_name: str = 'scan-summary'
        page_size: int = 10000
        result_size: int = page_size + 1  # try it once
        try:
            self.is_working[currentframe().f_code.co_name] = True
            params: dict = {
                'limit': page_size,
                'offset': 0,
            }
            while result_size >= page_size:
                r: dict = await self.get_response(
                    method='GET',
                    url=f'{self.base_url}/api/{endpoint_name}',
                    params=params,
                )
                result_size = len(get_value(src=r, path=[endpoint_name], exp=list, default=[]))
                params['offset'] += result_size
                yield r
        finally:
            del(self.is_working[currentframe().f_code.co_name])

    async def save_projects(self):
        endpoint: str = 'projects'
        try:
            self.is_working[currentframe().f_code.co_name] = True
            async for r in self.list_projects():
                json_out(file_name=endpoint, data=r)
        finally:
            del(self.is_working[currentframe().f_code.co_name])

    async def save_scans(self):
        endpoint: str = 'scans'
        try:
            async for r in self.list_scans():
                json_out(file_name=endpoint, data=r)
                for scan in get_value(src=r, path=[endpoint], exp=list, default=[]):
                    scan_id = get_value(src=scan, path=['id'], exp=str)
                    await self.scan_summary_ids.put(scan_id)
                    await self.scan_result_ids.put(scan_id)
        finally:
            del(self.is_working[currentframe().f_code.co_name])

    async def save_scan_summaries(self):
        endpoint: str = 'scan-summaries'
        try:
            self.is_working[currentframe().f_code.co_name] = True
            while True:
                result_coroutine = self.scan_summary_ids.get()
                scan_id = await wait_for(result_coroutine, WAIT_TIME)
                async for r in self.get_scan_summaries(scan_id=scan_id):
                    json_out(file_name=f'{endpoint}/{scan_id}', data=r)
        except TimeoutError:
            logger.warning(f'Timed out waiting for next scan summary ID. Stopping Scan Summaries fetch.')
        finally:
            del(self.is_working[currentframe().f_code.co_name])

    async def save_scan_results(self):
        endpoint: str = 'scan-results'
        try:
            self.is_working[currentframe().f_code.co_name] = True
            while True:
                result_coroutine = self.scan_result_ids.get()
                scan_id = await wait_for(result_coroutine, WAIT_TIME)
                async for r in self.list_results(scan_id=scan_id):
                    json_out(file_name=f'{endpoint}/{scan_id}', data=r)
        except TimeoutError:
            logger.warning(f'Timed out waiting for next scan result ID. Stopping Scan Results fetch.')
        finally:
            del(self.is_working[currentframe().f_code.co_name])
