# enemy-service/Dockerfile
FROM python:3.13-slim

# katalog roboczy w kontenerze
WORKDIR /app

# kopiujemy requirements i instalujemy zależności
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# kopiujemy kod aplikacji
COPY . .

# port na którym działa enemy-service
EXPOSE 8000

# uruchamianie serwisu
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
