FROM python:3.11-slim

WORKDIR /opt/opo-stack
COPY pyproject.toml redcomm_xgplus_failover.py opo_cli.py test_redcomm_xgplus_failover.py test_opo_cli.py README.md ./

RUN pip install --no-cache-dir --no-build-isolation -e . && \
    python3 -m unittest discover -v -p "test_*.py"

ENTRYPOINT ["opo"]
CMD ["status"]
