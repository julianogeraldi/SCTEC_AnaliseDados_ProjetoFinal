FROM python:3.12-slim

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# O código é montado em /app pelo docker-compose (volume), assim os
# arquivos extraídos em dados/ aparecem também no Windows.
CMD ["python", "main.py"]
