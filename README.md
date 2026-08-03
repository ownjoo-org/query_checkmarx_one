# query_checkmarx_one

[![License](https://img.shields.io/github/license/ownjoo/query_checkmarx_one)](LICENSE)
[![Top language](https://img.shields.io/github/languages/top/ownjoo/query_checkmarx_one)](https://github.com/ownjoo/query_checkmarx_one) [![Stars](https://img.shields.io/github/stars/ownjoo/query_checkmarx_one)](https://github.com/ownjoo/query_checkmarx_one/stargazers) [![Forks](https://img.shields.io/github/forks/ownjoo/query_checkmarx_one)](https://github.com/ownjoo/query_checkmarx_one/forks) [![Issues](https://img.shields.io/github/issues/ownjoo/query_checkmarx_one)](https://github.com/ownjoo/query_checkmarx_one/issues) [![Pull requests](https://img.shields.io/github/issues-pr/ownjoo/query_checkmarx_one)](https://github.com/ownjoo/query_checkmarx_one/pulls)
Extracts data from a Checkmarx One tenant via its REST API — projects, scans, scan
summaries, and scan results — running all four concurrently via `asyncio.gather`.

# SECURITY NOTE:
I wrote the .py files.  You have my word that they don't do anything nefarious.  Even so, I recommend that you perform
your own static analysis and supply chain testing before use.  Many libraries are imported that are not in my own control.

# usage
```
$ python main.py --domain iam.checkmarx.net --tenant your-tenant --api-key your-api-key
```

| Flag | Description |
|---|---|
| `--domain` | FQDN for your Checkmarx One IAM API (default `https://iam.checkmarx.net`) |
| `--tenant` | Your Checkmarx One tenant name |
| `--api-key` | Your Checkmarx One API key |
| `--proxies` | JSON structure specifying `http`/`https` proxy URLs |
| `--log-level` | 0 (NOTSET) – 50 (CRITICAL), default INFO |
