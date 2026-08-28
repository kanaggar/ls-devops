FROM public.ecr.aws/docker/library/python:3.11
 
WORKDIR /maia
 
RUN wget -qO- https://packages.microsoft.com/keys/microsoft.asc | gpg --dearmor > microsoft.gpg \
    && install -o root -g root -m 644 microsoft.gpg /etc/apt/trusted.gpg.d/ \
    && sh -c 'echo "deb [arch=amd64,arm64,armhf signed-by=/etc/apt/trusted.gpg.d/microsoft.gpg] https://packages.microsoft.com/debian/12/prod bookworm main" > /etc/apt/sources.list.d/microsoft-prod.list' \
    && apt-get update \
    && apt-get install sudo libgl1 -y \
    && ACCEPT_EULA=Y apt-get install -y msodbcsql18 \
    && rm -rf /var/lib/apt/lists/*
 
COPY requirements.txt .
 
RUN pip3 install --upgrade pip
 
RUN pip3 install -r requirements.txt
 
COPY . .
 
EXPOSE 8501
 
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8501"]
