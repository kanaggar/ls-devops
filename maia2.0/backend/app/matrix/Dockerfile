FROM public.ecr.aws/docker/library/python:3.11

WORKDIR /app

COPY requirements.txt /app/requirements.txt

RUN pip3.11 install --no-cache-dir --upgrade -r /app/requirements.txt

COPY . /app

EXPOSE 7016

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "7016"]
