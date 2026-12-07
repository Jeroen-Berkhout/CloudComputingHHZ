FROM python:3.12-slim
RUN pip install --no-cache-dir pika numpy matplotlib awkward
COPY ./aggregate.py /aggregate.py
CMD ["python", "aggregate.py"]
