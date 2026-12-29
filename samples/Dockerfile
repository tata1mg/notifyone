# The sample data is copied in, so that no folder has to be shared with Docker.
FROM python:3.9-slim-bookworm
COPY . /samples
CMD ["python3", "-u", "/samples/load.py"]
