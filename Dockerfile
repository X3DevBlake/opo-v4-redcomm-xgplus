FROM python:3.12-slim

WORKDIR /app
COPY . /app

ENV PYTHONUNBUFFERED=1 \
    NO_COLOR=1

RUN python3 -m unittest discover -v -p "test_*.py"

ENTRYPOINT ["python3", "opo_cli.py"]
CMD ["status"]
