FROM python:3.12-slim
RUN pip install --no-cache-dir pika uproot awkward vector numpy aiohttp requests
COPY ./worker.py /worker.py
CMD ["python", "worker.py"]