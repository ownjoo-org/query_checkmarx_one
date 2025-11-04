from datetime import datetime
from json import dumps
import os


def json_out(file_name: str, data: dict) -> None:
    os.makedirs(os.path.dirname(file_name), exist_ok=True)
    with open(f'results/{file_name}{datetime.now().timestamp()}.json', 'x') as f:
        f.write(dumps(data))
