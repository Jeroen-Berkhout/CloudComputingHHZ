FROM python:3.12-slim
RUN pip install --no-cache-dir pika uproot atlasopenmagic aiohttp requests
COPY ./queue_gen.py /queue_gen.py
CMD ["python", "queue_gen.py"]
